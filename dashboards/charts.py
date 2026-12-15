import streamlit as st
import plotly.express as px

from dashboards.queries import (
    get_model_comparison,
    get_model_predictions
)
from dashboards.styles import (
    COLORS,
    CHART_COLORS,
    style_chart
)

from dashboards.queries import (
    get_market_dynamics,
    get_country_distribution,
    get_make_distribution,
    get_duration_distribution,
    get_fuel_distribution,
    get_exchange_dynamics
)

def show_chart(fig, height=330):

    fig = style_chart(fig, height)

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={
            "displaylogo": False,
            "displayModeBar": False
        }
    )

def render_market_dynamics(filters):

    df = get_market_dynamics(*filters)

    st.subheader("Динамика рынка")

    col1, col2 = st.columns(2)

    with col1:

        with st.container(border=True):

            st.markdown("**Количество объявлений**")

            fig = px.bar(
                df,
                x="observation_date",
                y="listing_count",
                labels={
                    "observation_date": "Дата",
                    "listing_count": "Объявления"
                },
                color_discrete_sequence=[
                    COLORS["primary"]
                ]
            )

            fig.update_xaxes(type="date")

            show_chart(fig)

    with col2:

        with st.container(border=True):

            st.markdown("**Средний срок наблюдения**")

            fig = px.line(
                df,
                x="observation_date",
                y="avg_days",
                markers=True,
                labels={
                    "observation_date": "Дата",
                    "avg_days": "Дни"
                },
                color_discrete_sequence=[
                    COLORS["primary"]
                ]
            )

            fig.update_xaxes(type="date")

            fig.update_traces(
                connectgaps=False,
                line_width=2
            )

            show_chart(fig)

    st.caption(
        "Дата соответствует первому обнаружению объявления. "
        "Средний срок рассчитан по записям, "
        "пригодным для прогнозирования."
    )

def render_market_structure(filters):

    countries = get_country_distribution(*filters)

    makes = get_make_distribution(*filters)

    st.subheader("Структура рынка")

    col1, col2 = st.columns(2)

    with col1:

        with st.container(border=True):

            st.markdown("**Топ-10 стран**")

            fig = px.bar(
                countries,
                x="listing_count",
                y="seller_country",
                orientation="h",
                labels={
                    "listing_count": "Объявления",
                    "seller_country": "Страна"
                },
                color_discrete_sequence=[
                    COLORS["primary"]
                ]
            )

            fig.update_yaxes(
                autorange="reversed",
                title=None
            )

            show_chart(fig, height=360)

    with col2:

        with st.container(border=True):

            st.markdown("**Топ-10 марок**")

            fig = px.bar(
                makes,
                x="listing_count",
                y="make",
                orientation="h",
                labels={
                    "listing_count": "Объявления",
                    "make": "Марка"
                },
                color_discrete_sequence=[
                    COLORS["success"]
                ]
            )

            fig.update_yaxes(
                autorange="reversed",
                title=None
            )

            show_chart(fig, height=360)

def render_vehicle_distributions(filters):

    duration = get_duration_distribution(*filters)

    fuel = get_fuel_distribution(*filters)

    col1, col2 = st.columns(2)

    with col1:

        with st.container(border=True):

            st.markdown("**Распределение сроков наблюдения**")

            fig = px.bar(
                duration,
                x="days",
                y="listing_count",
                labels={
                    "days": "Срок, дней",
                    "listing_count": "Объявления"
                },
                color_discrete_sequence=[
                    COLORS["primary"]
                ]
            )

            fig.update_layout(bargap=0.05)

            show_chart(fig)

    with col2:

        with st.container(border=True):

            st.markdown("**Распределение по типу топлива**")

            if len(fuel) > 6:

                top = fuel.head(6).copy()

                other_count = fuel.iloc[6:][
                    "listing_count"
                ].sum()

                top.loc[len(top)] = [
                    "other",
                    other_count
                ]

                fuel = top

            fig = px.pie(
                fuel,
                names="fuel",
                values="listing_count",
                hole=0.65,
                color_discrete_sequence=CHART_COLORS
            )

            fig.update_traces(
                textinfo="percent"
            )

            show_chart(fig)

def render_exchange_rates(filters):

    start_date, end_date, _, _ = filters

    df = get_exchange_dynamics(
        start_date,
        end_date
    )

    st.subheader("Внешние экономические показатели")

    if df.empty:

        st.info("Нет валютных данных за выбранный период")

        return

    currencies = st.multiselect(
        "Валюты",
        options=sorted(
            df["quote_currency"].unique()
        ),
        default=[
            currency
            for currency in ["USD", "GBP", "CHF"]
            if currency in df["quote_currency"].unique()
        ],
        key="exchange_currencies"
    )

    if not currencies:

        st.info("Выберите хотя бы одну валюту")

        return

    df = df[
        df["quote_currency"].isin(currencies)
    ].copy()

    df = df.sort_values("calendar_date")

    df["normalized_rate"] = (
        df["rate"]
        / df.groupby("quote_currency")["rate"]
            .transform("first")
        * 100
    )

    with st.container(border=True):

        st.markdown("**Относительная динамика валютных курсов**")

        fig = px.line(
            df,
            x="calendar_date",
            y="normalized_rate",
            color="quote_currency",
            color_discrete_sequence=CHART_COLORS,
            labels={
                "calendar_date": "Дата",
                "normalized_rate": "Индекс, %",
                "quote_currency": "Валюта"
            }
        )

        fig.update_xaxes(type="date")

        fig.add_hline(
            y=100,
            line_dash="dash",
            line_color=COLORS["muted"]
        )

        show_chart(fig, height=380)

    st.caption(
        "100% — значение курса на начало выбранного периода. "
        "Источник: Frankfurter API."
    )

def render_model_comparison():

    df = get_model_comparison()

    if df.empty:

        st.warning("Нет результатов обучения моделей")

        return

    df["label"] = (
        df["model_name"]
        + " · "
        + df["feature_set"]
    )

    best = df.iloc[0]

    st.subheader("Результаты прогнозирования")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Лучшая модель по MAE",
        best["model_name"]
    )

    col2.metric(
        "Минимальная MAE, дн.",
        f"{best['MAE']:.2f}"
    )

    col3.metric(
        "Тестовая выборка",
        f"{int(best['test_rows']):,}".replace(",", " ")
    )

    st.caption(
        f"Набор признаков лучшей модели: "
        f"{best['feature_set']}"
    )

    st.subheader("Сравнение моделей")

    table = df[[
        "model_name",
        "feature_set",
        "MAE",
        "RMSE",
        "MedAE",
        "R2"
    ]].copy()

    table = table.rename(columns={
        "model_name": "Модель",
        "feature_set": "Набор признаков"
    })

    st.dataframe(
        table.round(4),
        hide_index=True,
        use_container_width=True
    )

    col1, col2 = st.columns(2)

    with col1:

        with st.container(border=True):

            st.markdown("**Средняя абсолютная ошибка**")

            fig = px.bar(
                df,
                x="label",
                y="MAE",
                color_discrete_sequence=[
                    COLORS["primary"]
                ],
                labels={
                    "label": "Модель",
                    "MAE": "Ошибка, дней"
                }
            )

            show_chart(fig)

    with col2:

        with st.container(border=True):

            st.markdown("**Среднеквадратичная ошибка**")

            fig = px.bar(
                df,
                x="label",
                y="RMSE",
                color_discrete_sequence=[
                    COLORS["success"]
                ],
                labels={
                    "label": "Модель",
                    "RMSE": "Ошибка, дней"
                }
            )

            show_chart(fig)

    st.subheader("Анализ прогнозных значений")

    selected_model = st.selectbox(
        "Прогнозная модель",
        options=df["model_run_id"].tolist(),
        format_func=lambda model_id: df.loc[
            df["model_run_id"] == model_id,
            "label"
        ].iloc[0]
    )

    predictions = get_model_predictions(
        selected_model
    )

    if predictions.empty:

        st.info("Нет сохранённых прогнозов")

        return

    with st.container(border=True):

        fig = px.scatter(
            predictions,
            x="actual_days",
            y="predicted_days",
            opacity=0.35,
            color_discrete_sequence=[
                COLORS["primary"]
            ],
            labels={
                "actual_days": "Фактический срок, дней",
                "predicted_days": "Прогнозный срок, дней"
            }
        )

        max_value = max(
            predictions["actual_days"].max(),
            predictions["predicted_days"].max()
        )

        fig.add_shape(
            type="line",
            x0=0,
            y0=0,
            x1=max_value,
            y1=max_value,
            line=dict(
                color=COLORS["muted"],
                dash="dash"
            )
        )

        fig.update_xaxes(range=[0, max_value * 1.05])
        fig.update_yaxes(range=[0, max_value * 1.05])

        show_chart(fig, height=420)

    st.caption(
        "На графике представлено до 3000 прогнозов. "
        "Пунктирная линия соответствует идеальному прогнозу."
    )

    st.caption(
        "Оценка выполнена на тестовой выборке "
        "с временным разделением данных. "
        "Изменение структуры данных между периодами "
        "ограничивает точность прогнозирования."
    )