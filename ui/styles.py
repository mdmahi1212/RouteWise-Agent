"""Shared visual styling for the Streamlit dashboard."""

import streamlit as st


def apply_custom_styles():
    st.markdown(
        """
        <style>
        :root {
            color-scheme: dark;
            --primary-color: #22d3ee;
        }
        .stApp {
            background:
                radial-gradient(circle at 85% 0%, rgba(14, 116, 144, .20), transparent 30%),
                linear-gradient(145deg, #0b1220 0%, #111c2c 60%, #0e1726 100%);
        }
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"],
        [data-testid="stSidebar"],
        [data-testid="stSidebar"] > div,
        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3,
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] label,
        [data-testid="stAppViewContainer"] p,
        [data-testid="stAppViewContainer"] label {
            color: #e2e8f0 !important;
        }
        [data-testid="stHeader"] {
            background: rgba(11, 18, 32, .88);
        }
        [data-testid="stDecoration"] {
            background: linear-gradient(90deg, #06b6d4, #2563eb);
        }
        [data-testid="stWidgetLabel"] p {
            color: #cbd5e1 !important;
        }
        h1, h2, h3, h4 {
            color: #f8fafc !important;
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #111b2b 0%, #0d1522 100%);
            border-right: 1px solid rgba(148, 163, 184, .14);
        }
        .block-container {
            max-width: 1500px;
            padding-top: 1.8rem;
            padding-bottom: 3rem;
        }
        .rw-hero {
            padding: 1.6rem 2rem;
            margin-bottom: 1.1rem;
            border: 1px solid rgba(148, 163, 184, .20);
            border-radius: 20px;
            background: linear-gradient(115deg, rgba(22, 38, 58, .98), rgba(15, 91, 105, .82));
            box-shadow: 0 16px 40px rgba(0, 0, 0, .20);
        }
        .rw-hero .eyebrow {
            color: #80deea;
            font-size: .75rem;
            font-weight: 700;
            letter-spacing: .16em;
            text-transform: uppercase;
        }
        .rw-hero h1 {
            margin: .25rem 0;
            color: #f8fafc;
            font-size: clamp(2rem, 4vw, 3rem);
            letter-spacing: -.04em;
        }
        .rw-hero h1 span { color: #67e8f9; }
        .rw-hero p {
            margin: .25rem 0 0;
            color: #cbd5e1;
            font-size: 1rem;
        }
        [data-testid="stMetric"] {
            padding: 1rem 1.15rem;
            border: 1px solid rgba(148, 163, 184, .18);
            border-radius: 16px;
            background: rgba(20, 32, 49, .88);
            box-shadow: 0 8px 22px rgba(0, 0, 0, .12);
        }
        [data-testid="stMetricLabel"] { color: #a7bacd; }
        [data-testid="stMetricValue"] { color: #f8fafc; }
        div.stButton > button {
            min-height: 2.65rem;
            border-radius: 10px;
            font-weight: 650;
            transition: transform .15s ease, border-color .15s ease;
        }
        div.stButton > button:hover {
            transform: translateY(-1px);
            border-color: #67e8f9;
        }
        [data-testid="stBaseButton-primary"] {
            background: linear-gradient(110deg, #0891b2, #2563eb) !important;
            color: #ffffff !important;
            border: 0 !important;
        }
        [data-testid="stExpander"] {
            border: 1px solid rgba(148, 163, 184, .18);
            border-radius: 12px;
        }
        [data-testid="stTabs"] button {
            font-weight: 650;
            color: #a9bacd !important;
        }
        [data-testid="stTabs"] button[aria-selected="true"] {
            color: #67e8f9 !important;
        }
        [data-baseweb="tab-highlight"] {
            background-color: #22d3ee !important;
        }
        [data-testid="stExpander"] summary p {
            color: #e2e8f0 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
