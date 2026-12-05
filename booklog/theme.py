"""BookLog의 디자인 토큰과 전역 테마를 정의합니다."""

import streamlit as st

IVORY = "#F7F4ED"
BEIGE = "#EAE4D8"
WHITE = "#FFFFFF"
BURGUNDY = "#713C37"
SAGE = "#849078"
GOLD = "#D5B77A"
INK = "#282925"
COMPLETED_BG = "#DDE3D6"
COMPLETED_INK = "#3F4A37"
MUTED = "#6B6C66"
MUTED_LIGHT = "#77786F"
SIDEBAR_MUTED = "#55564F"
BORDER = "rgba(40,41,37,0.08)"
DIVIDER = "rgba(40,41,37,0.12)"
CARD_SHADOW = "0 2px 12px rgba(40,41,37,0.06)"
COVER_SHADOW = "0 5px 14px rgba(40,41,37,0.14)"
CARD_RADIUS = "16px"
COVER_RADIUS = "8px"
PILL_RADIUS = "999px"
COVER_RULE = "rgba(255,255,255,0.55)"
SERIF_FONT = "'Noto Serif KR', 'Batang', serif"
SPINE_DEFAULT_WIDTH = 44
SPINE_DEFAULT_HEIGHT = 210
SPINE_MAX_WIDTH = 108
SPINE_MAX_HEIGHT = 210

GENRES = ("소설", "시&에세이", "자기계발")
GENRE_COLORS = {
    "소설": BURGUNDY,
    "시&에세이": SAGE,
    "자기계발": INK,
}
GENRE_TAGS = {
    "소설": (
        "로맨스", "미스터리·스릴러", "SF·판타지", "성장", "가족",
        "사회비판", "역사", "잔잔함", "반전", "먹먹함",
    ),
    "시&에세이": (
        "위로", "공감", "사색", "일상", "여행",
        "사랑·이별", "서정", "유머", "관계", "감성",
    ),
    "자기계발": (
        "습관", "동기부여", "시간관리", "재테크·경제", "마인드셋",
        "인간관계", "커리어", "건강·운동", "글쓰기·독서법", "심리",
    ),
}
HEATMAP_COLORS = ("#EFEAE0", "#DDBFB9", "#C28F87", "#9A5B54", BURGUNDY)

PLOTLY_TEMPLATE = {
    "layout": {
        "font": {
            "family": SERIF_FONT,
            "color": INK,
        },
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "colorway": [BURGUNDY, SAGE, INK, GOLD],
        "margin": {"l": 16, "r": 16, "t": 32, "b": 16},
        "xaxis": {"gridcolor": BEIGE, "zerolinecolor": BEIGE},
        "yaxis": {"gridcolor": BEIGE, "zerolinecolor": BEIGE},
    }
}


def apply_theme() -> None:
    """앱 전체에 BookLog의 글꼴과 공통 CSS를 적용합니다."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Noto+Serif+KR:wght@300;400;500;600;700&display=swap');

        :root {
            --booklog-ivory: #F7F4ED;
            --booklog-beige: #EAE4D8;
            --booklog-white: #FFFFFF;
            --booklog-burgundy: #713C37;
            --booklog-sage: #849078;
            --booklog-gold: #D5B77A;
            --booklog-ink: #282925;
            --booklog-muted: #6B6C66;
            --booklog-muted-light: #77786F;
            --booklog-sidebar-muted: #55564F;
            --booklog-border: rgba(40,41,37,0.08);
            --booklog-divider: rgba(40,41,37,0.12);
            --booklog-card-shadow: 0 2px 12px rgba(40,41,37,0.06);
            --booklog-cover-shadow: 0 5px 14px rgba(40,41,37,0.14);
            --booklog-card-radius: 16px;
            --booklog-cover-radius: 8px;
            --booklog-pill-radius: 999px;
            --booklog-cover-rule: rgba(255,255,255,0.55);
            --booklog-serif: 'Noto Serif KR', 'Batang', serif;
        }
        html, body, [class*="css"], button, input, textarea, select,
        body *:not(svg):not(svg *):not([class*="material-symbols"]):not([data-testid*="Icon"]) {
            font-family: var(--booklog-serif);
            font-variant-numeric: tabular-nums;
        }
        html, body, button, input, textarea, select {
            color: var(--booklog-ink);
        }
        h1, h2, h3, blockquote, .booklog-serif {
            font-family: var(--booklog-serif);
        }
        .stApp { background: var(--booklog-ivory); }
        [data-testid="stSidebar"] { background: var(--booklog-beige); }
        .booklog-logo {
            font-family: var(--booklog-serif);
            font-size: 28px;
            font-weight: 700;
            color: var(--booklog-burgundy);
            padding: 8px 0 0;
        }
        .booklog-logo-subtitle {
            font-size: 13px;
            color: var(--booklog-sidebar-muted);
            margin: 0 0 20px;
        }
        .booklog-hero-greeting {
            font-family: var(--booklog-serif);
            font-size: 30px;
            font-weight: 600;
            line-height: 1.5;
        }
        .booklog-hero-label {
            font-size: 13px;
            font-weight: 600;
            color: var(--booklog-burgundy);
            margin-top: 14px;
        }
        .booklog-hero-message {
            font-family: var(--booklog-serif);
            font-size: 18px;
            line-height: 1.8;
            margin-top: 5px;
        }
        .booklog-goal-percent {
            text-align: center;
            font-size: 19px;
            font-weight: 700;
            color: var(--booklog-burgundy);
            margin-top: 8px;
        }
        .booklog-goal-remaining {
            text-align: center;
            font-size: 17px;
            font-weight: 600;
            color: var(--booklog-ink);
            margin-top: 4px;
        }
        .booklog-goal-status {
            text-align: center;
            color: var(--booklog-muted);
            margin-top: 8px;
        }
        .booklog-goal-achievement {
            text-align: center;
            margin-top: 8px;
        }
        .booklog-achievement {
            display: inline-block;
            background: var(--booklog-gold);
            color: var(--booklog-ink);
            border-radius: 999px;
            padding: 6px 14px;
            font-weight: 700;
        }
        .booklog-milestones {
            display: flex;
            flex-wrap: wrap;
            gap: 4px;
        }
        .booklog-milestone {
            display: inline-block;
            border: 1px solid var(--booklog-burgundy);
            border-radius: 999px;
            padding: 6px 12px;
            margin: 3px;
            font-size: 13px;
        }
        .booklog-milestone.is-reached {
            background: var(--booklog-burgundy);
            color: var(--booklog-ivory) !important;
        }
        .booklog-milestone.is-pending {
            background: transparent;
            color: var(--booklog-ink);
        }
        .booklog-heatmap-swatch {
            height: 14px;
            background: var(--booklog-swatch-color);
            border-radius: 4px;
            border: 1px solid var(--booklog-border);
        }
        .booklog-calendar-month {
            text-align: center;
            margin: 0.35rem 0;
        }
        .booklog-spine-shelf {
            height: 8px;
            margin-bottom: 12px;
            border-bottom: 8px solid var(--booklog-beige);
            padding: 12px 0 0;
        }
        .st-key-book_spine_shelf [data-testid="stButton"] button {
            width: 76px;
            height: 210px;
            overflow: hidden;
            margin: 0 auto;
            padding: 10px 8px;
            border-radius: 7px 7px 0 0;
            box-shadow: 0 4px 12px rgba(40,41,37,0.18);
            background-position: center;
            background-repeat: no-repeat;
            background-size: cover;
            color: var(--booklog-ivory) !important;
            font-family: var(--booklog-serif);
            font-size: 15px;
            line-height: 1.4;
            writing-mode: vertical-rl;
            overflow-wrap: anywhere;
            white-space: normal;
            transition: transform 160ms ease, box-shadow 160ms ease;
        }
        .st-key-book_spine_shelf [data-testid="stHorizontalBlock"] {
            gap: 2px !important;
            flex-wrap: wrap;
            row-gap: 10px !important;
        }
        .st-key-book_spine_shelf [data-testid="column"] {
            flex: 0 0 auto !important;
            width: auto !important;
            min-width: 0 !important;
        }
        .st-key-book_spine_shelf [data-testid="stButton"] button {
            margin: 0;
        }
        .st-key-book_spine_shelf [data-testid="stButton"] button:hover {
            transform: translateY(-6px);
            box-shadow: 0 8px 16px rgba(40,41,37,0.24);
        }
        .booklog-report-kicker {
            font-size: 12px;
            letter-spacing: 2px;
            color: var(--booklog-burgundy);
            font-weight: 700;
        }
        .booklog-report-title {
            font-family: var(--booklog-serif);
            font-size: 46px;
            font-weight: 600;
            line-height: 1.3;
            margin-top: 8px;
        }
        .booklog-report-subtitle {
            font-size: 16px;
            color: var(--booklog-muted);
            margin-top: 8px;
        }
        .booklog-report-achievement {
            margin-top: 16px;
        }
        .booklog-report-review {
            border-left: 3px solid var(--booklog-burgundy);
            padding: 10px 0 10px 16px;
            margin-top: 16px;
            font-family: var(--booklog-serif);
            font-size: 18px;
            line-height: 1.8;
            color: var(--booklog-ink);
        }
        .booklog-status-badge-reading,
        .booklog-status-badge-reading > span {
            color: var(--booklog-ivory) !important;
            -webkit-text-fill-color: var(--booklog-ivory) !important;
        }
        .booklog-status-badge-reading {
            background: var(--booklog-burgundy) !important;
        }
        .stButton > button, .stDownloadButton > button {
            border-radius: 10px;
            border-color: var(--booklog-burgundy);
        }
        .stButton > button[kind="primary"],
        .stButton > button[data-testid="stBaseButton-primary"],
        button[data-testid="stBaseButton-primary"] {
            background: var(--booklog-burgundy) !important;
            border-color: var(--booklog-burgundy) !important;
            color: var(--booklog-ivory) !important;
        }
        .stButton > button[kind="primary"] *,
        .stButton > button[data-testid="stBaseButton-primary"] *,
        button[data-testid="stBaseButton-primary"] * {
            color: var(--booklog-ivory) !important;
            fill: var(--booklog-ivory) !important;
        }
        .st-key-global_add_book button,
        .st-key-home_start_add_book button {
            background: var(--booklog-burgundy) !important;
            border-color: var(--booklog-burgundy) !important;
            color: var(--booklog-ivory) !important;
        }
        .st-key-global_add_book button *,
        .st-key-home_start_add_book button * {
            color: var(--booklog-ivory) !important;
            fill: var(--booklog-ivory) !important;
        }
        [data-baseweb="tag"] {
            background: var(--booklog-burgundy) !important;
            color: var(--booklog-ivory) !important;
        }
        [data-baseweb="tag"] *,
        [data-baseweb="tag"] svg {
            color: var(--booklog-ivory) !important;
            fill: var(--booklog-ivory) !important;
        }
        [data-testid="stSegmentedControl"] button[aria-pressed="true"],
        [data-testid="stSegmentedControl"] button[aria-pressed="true"] * {
            color: var(--booklog-ivory) !important;
        }
        [data-testid="stMetric"] {
            background: var(--booklog-white);
            border: 1px solid var(--booklog-border);
            border-radius: var(--booklog-card-radius);
            padding: 18px;
            box-shadow: var(--booklog-card-shadow);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
