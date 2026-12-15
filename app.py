import streamlit as st

from dashboards import analytics, operations
from dashboards.styles import apply_styles

from src.utils.config import load_config, get_path


st.set_page_config(
    page_title="Car Sales Monitoring",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded"
)

apply_styles()

config = load_config()


with st.sidebar:

    st.markdown(
        """
<div style="padding: 8px 0 20px 0;">
    <div style="font-size: 26px; font-weight: 700; color: #403830; letter-spacing: -1px;">
        Car Sales
    </div>
    <div style="font-size: 11px; letter-spacing: 3px; color: #8C7D70;">
        MONITORING
    </div>
</div>
        """,
        unsafe_allow_html=True
    )

    st.caption("РАБОЧАЯ ОБЛАСТЬ")

    page = st.radio(
        "Навигация",
        [
            "Обзор рынка",
            "Мониторинг системы"
        ],
        label_visibility="collapsed"
    )

    st.divider()

    st.caption(
        "Прогнозно-аналитическая система"
    )

    st.caption(
        f"Версия {config['project']['version']}"
    )


database_path = get_path(
    config["paths"]["database"]
)

if not database_path.exists():

    st.error(
        "База данных не найдена. "
        "Выполните python pipeline.py"
    )

    st.stop()


if page == "Обзор рынка":

    analytics.render()

else:

    operations.render()