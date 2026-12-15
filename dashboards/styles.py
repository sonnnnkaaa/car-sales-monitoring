import streamlit as st


COLORS = {
    "background": "#F8F5F0",
    "sidebar": "#EFE9DF",
    "card": "#FFFDFA",
    "primary": "#B47758",
    "text": "#403830",
    "muted": "#8C7D70",
    "border": "#E5DCD0",
    "success": "#879780",
    "warning": "#C5A05C",
    "error": "#B85C5C"
}


CHART_COLORS = [
    "#B47758",
    "#879780",
    "#C5A05C",
    "#A493B3",
    "#8299A3",
    "#C8B6A6"
]


def apply_styles():

    st.markdown(
        """
        <style>

        /* Основная область */

        .block-container {
            padding-top: 2rem;
            padding-bottom: 3rem;
            max-width: 1500px;
        }

        /* Заголовки */

        h1, h2, h3 {
            color: #403830;
            letter-spacing: -0.5px;
        }

        h1 {
            font-weight: 700;
        }

        /* Боковая панель */

        [data-testid="stSidebar"] {
            background-color: #EFE9DF;
            border-right: 1px solid #E5DCD0;
        }

        /* Карточки показателей */

        [data-testid="stMetric"] {
            background-color: #FFFDFA;
            border: 1px solid #E5DCD0;
            border-radius: 14px;
            padding: 16px 14px;
            min-height: 115px;
        }

        [data-testid="stMetricLabel"] {
            color: #8C7D70;
        }

        [data-testid="stMetricLabel"] p {
            font-size: 13px !important;
            white-space: normal !important;
        }

        [data-testid="stMetricValue"] {
            color: #403830;
            font-weight: 600;
            font-size: clamp(18px, 1.9vw, 30px) !important;
        }

        [data-testid="stMetricValue"] > div {
            white-space: normal !important;
            overflow: visible !important;
            text-overflow: clip !important;
        }

        /* Контейнеры */

        [data-testid="stVerticalBlockBorderWrapper"] {
            border-radius: 14px;
        }

        /* Кнопки */

        .stButton > button {
            border-radius: 8px;
            font-weight: 500;
        }

        /* Вкладки */

        .stTabs [data-baseweb="tab-list"] {
            gap: 20px;
        }

        .stTabs [data-baseweb="tab"] {
            padding: 10px 6px;
        }

        /* Разделители */

        hr {
            border-color: #E5DCD0;
        }

        </style>
        """,
        unsafe_allow_html=True
    )

def style_chart(fig, height=330):

    fig.update_layout(
        height=height,

        paper_bgcolor=COLORS["card"],
        plot_bgcolor=COLORS["card"],

        font=dict(
            family="Arial, sans-serif",
            size=12,
            color=COLORS["text"]
        ),

        colorway=CHART_COLORS,

        margin=dict(
            l=20,
            r=20,
            t=25,
            b=20
        ),

        legend=dict(
            orientation="h",
            y=-0.2
        ),

        hoverlabel=dict(
            bgcolor=COLORS["card"],
            font_color=COLORS["text"],
            bordercolor=COLORS["border"]
        ),

        separators=", "
    )

    fig.update_xaxes(
        gridcolor=COLORS["border"],
        linecolor=COLORS["border"],
        zeroline=False
    )

    fig.update_yaxes(
        gridcolor=COLORS["border"],
        linecolor=COLORS["border"],
        zeroline=False
    )

    return fig