from collections import deque

import pandas as pd
import streamlit as st
import plotly.express as px

from dashboards.queries import (
    get_etl_history,
    get_load_history,
    get_quality_results,
    get_storage_statistics,
    get_model_history,
    get_lineage
)

from dashboards.styles import COLORS
from dashboards.charts import show_chart

from src.utils.config import load_config, get_path


STATUS_LABELS = {
    "success": "Успешно",
    "failed": "Ошибка",
    "partial": "Частично",
    "running": "Выполняется",
    "skipped": "Пропущено",
    "passed": "Пройдено",
    "warning": "Предупреждение"
}


STATUS_COLORS = {
    "success": COLORS["success"],
    "passed": COLORS["success"],
    "failed": COLORS["error"],
    "partial": COLORS["warning"],
    "warning": COLORS["warning"],
    "running": COLORS["primary"],
    "skipped": COLORS["muted"]
}


def format_number(value):

    return f"{int(value):,}".replace(",", " ")

def render_etl(history):

    latest = history.iloc[0]

    st.subheader("Состояние системы")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Последний запуск",
        f"#{latest['run_id']}"
    )

    col2.metric(
        "Статус",
        STATUS_LABELS.get(
            latest["status"],
            latest["status"]
        )
    )

    duration = latest["duration_minutes"]

    col3.metric(
        "Длительность, мин.",
        f"{duration:.2f}" if pd.notna(duration) else "—"
    )

    st.caption(
        f"Начало последнего запуска: "
        f"{latest['started_at']}"
    )

    st.subheader("Загрузка источников")

    selected_run = st.selectbox(
        "Запуск ETL",
        history["run_id"].tolist(),
        key="etl_selected_run"
    )

    loads = get_load_history(selected_run)

    if loads.empty:

        st.info("Для этого запуска нет загрузок источников")

    else:

        st.dataframe(
            loads,
            hide_index=True,
            use_container_width=True
        )

        totals = loads[[
            "rows_received",
            "rows_inserted",
            "rows_updated",
            "rows_skipped"
        ]].sum()

        columns = st.columns(4)

        labels = [
            "Получено",
            "Добавлено",
            "Обновлено",
            "Пропущено"
        ]

        for column, label, value in zip(
            columns, labels, totals
        ):

            column.metric(
                label,
                format_number(value)
            )

    st.subheader("История выполнения ETL")

    completed = history.dropna(
        subset=["duration_minutes"]
    ).sort_values("run_id")

    if not completed.empty:

        fig = px.bar(
            completed,
            x="run_id",
            y="duration_minutes",
            color="status",
            color_discrete_map=STATUS_COLORS,
            labels={
                "run_id": "Запуск",
                "duration_minutes": "Минуты",
                "status": "Статус"
            }
        )

        fig.update_xaxes(type="category")

        show_chart(fig)

    st.dataframe(
        history,
        hide_index=True,
        use_container_width=True
    )

def render_quality(history):

    st.subheader("Контроль качества данных")

    selected_run = st.selectbox(
        "Запуск ETL",
        history["run_id"].tolist(),
        key="quality_selected_run"
    )

    df = get_quality_results(selected_run)

    if df.empty:

        st.info("Для этого запуска нет проверок качества")

        return

    counts = df["status"].value_counts()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Всего проверок", len(df))
    col2.metric("Пройдено", int(counts.get("passed", 0)))
    col3.metric("Предупреждения", int(counts.get("warning", 0)))
    col4.metric("Ошибки", int(counts.get("failed", 0)))

    summary = counts.rename_axis(
        "status"
    ).reset_index(name="count")

    fig = px.pie(
        summary,
        names="status",
        values="count",
        color="status",
        color_discrete_map=STATUS_COLORS,
        hole=0.65
    )

    fig.update_traces(textinfo="percent+label")

    show_chart(fig)

    st.subheader("Результаты проверок")

    selected_status = st.multiselect(
        "Статус проверки",
        options=df["status"].unique().tolist(),
        format_func=lambda status: STATUS_LABELS.get(
            status, status
        ),
        placeholder="Все статусы"
    )

    if selected_status:

        df = df[
            df["status"].isin(selected_status)
        ]

    st.dataframe(
        df,
        hide_index=True,
        use_container_width=True
    )

def render_storage():

    st.subheader("Слои хранилища")

    df = get_storage_statistics()

    columns = st.columns(3)

    for column, layer in zip(
        columns,
        ["Bronze", "Silver", "Gold"]
    ):

        count = df.loc[
            df["layer"] == layer,
            "row_count"
        ].sum()

        column.metric(
            layer,
            format_number(count)
        )

    st.caption(
        "Количество записей во всех таблицах "
        "соответствующего слоя."
    )

    fig = px.bar(
        df,
        x="row_count",
        y="table_name",
        color="layer",
        orientation="h",
        color_discrete_map={
            "Bronze": COLORS["primary"],
            "Silver": COLORS["muted"],
            "Gold": COLORS["warning"]
        },
        labels={
            "row_count": "Количество записей",
            "table_name": "Таблица",
            "layer": "Слой"
        }
    )

    fig.update_yaxes(
        autorange="reversed",
        title=None
    )

    show_chart(fig, height=430)

    st.dataframe(
        df,
        hide_index=True,
        use_container_width=True
    )

    st.subheader("История обучения моделей")

    models = get_model_history()

    if models.empty:

        st.info("Нет сохранённых результатов обучения")

        return

    st.metric(
        "Всего обученных моделей",
        len(models)
    )

    fig = px.line(
        models.sort_values("run_id"),
        x="run_id",
        y="MAE",
        color="model_name",
        markers=True,
        labels={
            "run_id": "Запуск ETL",
            "MAE": "MAE, дней",
            "model_name": "Модель"
        }
    )

    fig.update_xaxes(type="category")

    show_chart(fig)

    st.caption(
        "Метрики разных запусков могут быть рассчитаны "
        "на разных тестовых выборках."
    )

    st.dataframe(
        models.round(4),
        hide_index=True,
        use_container_width=True
    )

def render_metadata():

    st.subheader("Data Lineage")

    df = get_lineage()

    col1, col2 = st.columns(2)

    col1.metric(
        "Правил происхождения данных",
        len(df)
    )

    col2.metric(
        "Целевых таблиц",
        df["target_table"].nunique()
    )

    selected_tables = st.multiselect(
        "Целевая таблица",
        options=sorted(
            df["target_table"].unique()
        ),
        placeholder="Все таблицы"
    )

    if selected_tables:

        df = df[
            df["target_table"].isin(selected_tables)
        ]

    st.dataframe(
        df,
        hide_index=True,
        use_container_width=True
    )

    st.divider()

    st.subheader("Журнал приложения")

    config = load_config()

    log_path = (
        get_path(config["paths"]["logs"])
        / config["logging"]["filename"]
    )

    if not log_path.exists():

        st.info("Файл журнала не найден")

        return

    with log_path.open(
        "r",
        encoding="utf-8",
        errors="replace"
    ) as file:

        lines = deque(file, maxlen=100)

    st.caption("Последние 100 строк журнала")

    st.code(
        "".join(lines),
        language="text"
    )

def render():

    st.title("Мониторинг системы")

    st.caption(
        "Контроль выполнения ETL и качества данных"
    )

    if st.button("Обновить данные"):

        st.cache_data.clear()

        st.rerun()

    history = get_etl_history()

    if history.empty:

        st.warning("Нет зарегистрированных запусков ETL")

        return

    etl, quality, storage, metadata = st.tabs([
        "ETL и источники",
        "Качество данных",
        "Хранилище",
        "Метаданные"
    ])

    with etl:

        render_etl(history)

    with quality:

        render_quality(history)

    with storage:

        render_storage()

    with metadata:

        render_metadata()