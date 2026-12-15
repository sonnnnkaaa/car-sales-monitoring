import numpy as np
import pandas as pd
import streamlit as st

from catboost import CatBoostRegressor

from src.utils.config import get_path

from dashboards.queries import (
    get_prediction_model,
    get_vehicle_options,
    get_vehicle_models
)


@st.cache_resource(show_spinner=False)
def load_model(model_path):

    model = CatBoostRegressor()

    model.load_model(str(get_path(model_path)))

    return model


def render_prediction():

    st.subheader("Прогноз срока реализации")

    st.caption(
        "Укажите характеристики автомобиля "
        "для получения индивидуального прогноза."
    )

    model_info = get_prediction_model()

    if model_info.empty:

        st.warning("Нет доступной прогнозной модели")

        return

    info = model_info.iloc[0]

    try:

        model = load_model(info["model_path"])

    except Exception as error:

        st.error(f"Не удалось загрузить модель: {error}")

        return

    features = model.feature_names_

    options = get_vehicle_options()

    with st.container(border=True):

        col1, col2 = st.columns(2)

        with col1:

            country = st.selectbox(
                "Страна",
                options["seller_country"]
            )

            make = st.selectbox(
                "Марка",
                options["make"]
            )

        with col2:

            source_site = st.selectbox(
                "Площадка",
                options["source_site"]
            )

            vehicle_model = st.selectbox(
                "Модель автомобиля",
                get_vehicle_models(make)
            )

        with st.form("vehicle_prediction_form"):

            col1, col2 = st.columns(2)

            with col1:

                fuel = st.selectbox(
                    "Тип топлива",
                    options["fuel"]
                )

                body_type = st.selectbox(
                    "Тип кузова",
                    options["body_type"]
                )

                vehicle_age = st.number_input(
                    "Возраст автомобиля, лет",
                    min_value=0,
                    max_value=100,
                    value=4
                )

            with col2:

                transmission = st.selectbox(
                    "Коробка передач",
                    options["transmission"]
                )

                color = st.selectbox(
                    "Цвет",
                    options["color"]
                )

                power_hp = st.number_input(
                    "Мощность, л. с.",
                    min_value=1,
                    max_value=2000,
                    value=150
                )

            values = {
                "seller_country": country,
                "source_site": source_site,
                "make": make,
                "model": vehicle_model,
                "fuel": fuel,
                "transmission": transmission,
                "body_type": body_type,
                "color": color,
                "vehicle_age": vehicle_age,
                "power_hp": power_hp
            }

            if "mileage_km" in features:

                values["mileage_km"] = st.number_input(
                    "Пробег, км",
                    min_value=0,
                    max_value=1000000,
                    value=50000,
                    step=1000
                )

            submitted = st.form_submit_button(
                "Рассчитать прогноз",
                type="primary",
                use_container_width=True
            )

    if submitted:

        missing = [
            feature for feature in features
            if feature not in values
        ]

        if missing:

            st.error(
                f"Отсутствуют признаки модели: {missing}"
            )

            return

        input_data = pd.DataFrame(
            [values],
            columns=features
        )

        prediction = float(
            np.maximum(
                model.predict(input_data)[0],
                0.0
            )
        )

        st.metric(
            "Прогнозируемый срок, дней",
            f"{prediction:.2f}".replace(".", ",")
        )

        st.caption(
            f"Модель: {info['model_name']} "
            f"· MAE: {info['MAE']:.2f} дня"
        )

        st.caption(
            "Прогноз является ориентировочной оценкой "
            "срока нахождения объявления на площадке "
            "и не гарантирует продажу автомобиля "
            "за указанный период."
        )