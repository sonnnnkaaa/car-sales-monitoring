import streamlit as st
import pandas as pd
import streamlit as st
from dashboards.prediction import render_prediction
from dashboards.queries import (
    get_market_period,
    get_countries,
    get_makes,
    get_market_kpis,
    get_median_duration
)
from dashboards.charts import (
    render_market_dynamics,
    render_market_structure,
    render_vehicle_distributions,
    render_exchange_rates
)
from dashboards.charts import render_model_comparison


def format_number(value):

    if pd.isna(value):
        return "—"

    return f"{int(value):,}".replace(",", " ")


def format_days(value):

    if pd.isna(value):
        return "—"

    return f"{value:.2f}".replace(".", ",")


def format_price(value):

    if pd.isna(value):
        return "—"

    return format_number(round(value))

def render_filters():

    period = get_market_period()

    if (
        period.empty
        or pd.isna(period.iloc[0]["min_date"])
        or pd.isna(period.iloc[0]["max_date"])
    ):

        st.warning("Нет данных для анализа")

        return None

    min_date = pd.to_datetime(
        period.iloc[0]["min_date"]
    ).date()

    max_date = pd.to_datetime(
        period.iloc[0]["max_date"]
    ).date()

    col1, col2, col3 = st.columns(3)

    with col1:

        selected_period = st.date_input(
            "Период наблюдения",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
            format="DD.MM.YYYY"
        )

    if len(selected_period) != 2:

        st.info("Выберите начало и конец периода")

        return None

    start_date, end_date = selected_period

    with col2:

        countries = st.multiselect(
            "Страна",
            options=get_countries(),
            placeholder="Все страны"
        )

    with col3:

        available_makes = get_makes(
            start_date,
            end_date,
            tuple(countries)
        )

        makes = st.multiselect(
            "Марка",
            options=available_makes,
            placeholder="Все марки"
        )

    return (
        start_date,
        end_date,
        tuple(countries),
        tuple(makes)
    )

def render_kpis(filters):

    kpis = get_market_kpis(*filters)

    if kpis["listing_count"] == 0:

        st.warning(
            "По выбранным фильтрам данные отсутствуют"
        )

        return False

    median_days = get_median_duration(*filters)

    st.subheader("Основные показатели")

    col1, col2, col3, col4 = st.columns(4)

    with col1:

        st.metric(
            "Объявления",
            format_number(kpis["listing_count"])
        )

    with col2:

        st.metric(
            "Средний срок, дн.",
            format_days(kpis["avg_days"]),
            help="По записям, пригодным для обучения"
        )

    with col3:

        st.metric(
            "Медианный срок, дн.",
            format_days(median_days),
            help="По записям, пригодным для обучения"
        )

    with col4:

        st.metric(
            "Средняя цена, €",
            format_price(kpis["avg_price"]),
            help="Без аномальных значений цены"
        )

    st.caption(
        f"Стран: {format_number(kpis['country_count'])}"
        f" · Марок: {format_number(kpis['make_count'])}"
        f" · Записей для прогнозирования: "
        f"{format_number(kpis['valid_listing_count'])}"
    )

    return True

def render():

    st.title("Обзор рынка")

    st.caption(
        "Европейский рынок подержанных автомобилей"
    )

    overview, models, prediction = st.tabs([
        "Обзор рынка",
        "Прогнозные модели",
        "Индивидуальный прогноз"
    ])

    with overview:

        filters = render_filters()

        if filters is not None:

            has_data = render_kpis(filters)

            if has_data:

                st.divider()

                render_market_dynamics(filters)

                st.divider()

                render_market_structure(filters)

                render_vehicle_distributions(filters)

                st.divider()

                render_exchange_rates(filters)

        with models:

            render_model_comparison()

        with prediction:

            render_prediction()