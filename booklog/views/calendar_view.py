"""날짜별 독서 기록 캘린더를 제공합니다."""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta

import plotly.graph_objects as go
import streamlit as st

import data_store
from components import book_card, empty_state, kpi_card, page_header, section_title
from theme import GOLD, HEATMAP_COLORS, INK, PLOTLY_TEMPLATE

MONTH_KEY = "calendar_display_month"
DETAIL_DATE_KEY = "calendar_detail_date"
METRIC_KEY = "calendar_metric"
WEEKDAYS = ("월", "화", "수", "목", "금", "토", "일")
TIME_METRIC = "독서 시간(분)"
PAGE_METRIC = "읽은 페이지"


def _shift_month(value: date, offset: int) -> date:
    """날짜의 연·월을 이동하고 해당 월의 첫째 날을 반환합니다."""
    month_index = value.year * 12 + value.month - 1 + offset
    year, month_zero_based = divmod(month_index, 12)
    return date(year, month_zero_based + 1, 1)


def _integer(value: object) -> int:
    """CSV 숫자 값을 0 이상의 정수로 변환합니다."""
    try:
        return max(0, int(float(value)))
    except (TypeError, ValueError, OverflowError):
        return 0


def _month_sessions(sessions, month: date):
    """시작일이 지정한 연·월에 속하는 세션만 반환합니다."""
    month_prefix = month.strftime("%Y-%m")
    return sessions.loc[sessions["start_dt"].str[:7] == month_prefix].copy()


def _include_completion_pages(sessions, books):
    """완독 책 추가 시 만든 기존 빈 세션에 책의 총 페이지를 보충합니다."""
    completed = books.loc[
        (books["status"] == "완독") & (books["finish_date"] != "")
    ]
    result = sessions.copy()
    for _, book in completed.iterrows():
        book_id = str(book["book_id"])
        finish_date = str(book["finish_date"])
        total_pages = _integer(book["total_pages"])
        if total_pages <= 0:
            continue
        try:
            finish_day = date.fromisoformat(finish_date)
        except ValueError:
            continue

        pages_are_missing = result["pages_read"].astype(str).str.strip().map(
            lambda pages: not pages or _integer(pages) == 0
        )
        is_matching_manual_session = (
            (result["book_id"] == book_id)
            & (result["source"] == "manual")
            & (
                (result["start_dt"].astype(str).str[:10] == finish_date)
                | (result["end_dt"].astype(str).str[:10] == finish_date)
            )
            & pages_are_missing
        )
        matches = result.index[is_matching_manual_session]
        if len(matches) == 0:
            continue

        session_index = matches[-1]
        minutes = _integer(result.at[session_index, "minutes"])
        start_dt = datetime.combine(finish_day, datetime.min.time())
        end_dt = start_dt + timedelta(minutes=minutes)
        result.at[session_index, "start_dt"] = start_dt.strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        result.at[session_index, "end_dt"] = end_dt.strftime("%Y-%m-%d %H:%M:%S")
        result.at[session_index, "pages_read"] = str(total_pages)
    return result


def _session_totals(month_sessions) -> tuple[dict[str, dict[str, int]], int, int, bool]:
    """월 세션을 날짜별 시간·페이지로 집계합니다."""
    totals: dict[str, dict[str, int]] = {}
    total_minutes = 0
    total_pages = 0
    has_page_records = False

    for _, session in month_sessions.iterrows():
        session_date = str(session["start_dt"])[:10]
        try:
            date.fromisoformat(session_date)
        except ValueError:
            continue
        minutes = _integer(session["minutes"])
        pages_raw = str(session["pages_read"]).strip()
        pages = _integer(pages_raw) if pages_raw else 0
        has_page_records = has_page_records or bool(pages_raw)
        total_minutes += minutes
        total_pages += pages

        day_total = totals.setdefault(session_date, {"minutes": 0, "pages": 0})
        day_total["minutes"] += minutes
        day_total["pages"] += pages

    return totals, total_minutes, total_pages, has_page_records


def _level(value: int, metric: str) -> int:
    """독서량을 히트맵의 0~4 색상 단계로 변환합니다."""
    if value <= 0:
        return 0
    if metric == TIME_METRIC:
        return 1 if value <= 20 else 2 if value <= 40 else 3 if value <= 60 else 4
    return 1 if value <= 10 else 2 if value <= 30 else 3 if value <= 60 else 4


def _legend_labels(metric: str) -> tuple[str, ...]:
    """현재 지표의 히트맵 범례를 반환합니다."""
    if metric == TIME_METRIC:
        return ("0분", "1–20분", "21–40분", "41–60분", "61분 이상")
    return ("0쪽", "1–10쪽", "11–30쪽", "31–60쪽", "61쪽 이상")


def _completed_days(books, month: date) -> set[str]:
    """지정한 월에 완독한 책의 완독일을 반환합니다."""
    completed = books.loc[books["status"] == "완독"]
    prefix = month.strftime("%Y-%m")
    return {
        str(finish_date)
        for finish_date in completed["finish_date"]
        if str(finish_date).startswith(prefix)
    }


def _calendar_figure(month: date, metric: str, totals, completed_days: set[str]):
    """월간 독서량을 날짜별 색상과 날짜 숫자로 표시하는 히트맵을 만듭니다."""
    first_weekday, day_count = calendar.monthrange(month.year, month.month)
    week_count = (first_weekday + day_count + 6) // 7
    z_values: list[list[int | None]] = [
        [None for _ in range(7)] for _ in range(week_count)
    ]
    labels = [["" for _ in range(7)] for _ in range(week_count)]
    hover_text = [["" for _ in range(7)] for _ in range(week_count)]
    star_x: list[float] = []
    star_y: list[float] = []

    for day in range(1, day_count + 1):
        cell_index = first_weekday + day - 1
        row, column = divmod(cell_index, 7)
        date_text = f"{month.year:04d}-{month.month:02d}-{day:02d}"
        day_totals = totals.get(date_text, {"minutes": 0, "pages": 0})
        metric_value = day_totals["minutes"] if metric == TIME_METRIC else day_totals["pages"]
        z_values[row][column] = _level(metric_value, metric)
        labels[row][column] = str(day)
        hover_text[row][column] = (
            f"{date_text} · {day_totals['minutes']}분 · {day_totals['pages']}페이지"
        )
        if date_text in completed_days:
            star_x.append(column + 0.28)
            star_y.append(row - 0.25)

    figure = go.Figure()
    figure.add_trace(
        go.Heatmap(
            z=z_values,
            x=list(range(7)),
            y=list(range(week_count)),
            text=labels,
            customdata=hover_text,
            texttemplate="%{text}",
            textfont={"size": 16, "color": INK},
            colorscale=[[index / 4, color] for index, color in enumerate(HEATMAP_COLORS)],
            zmin=0,
            zmax=4,
            xgap=5,
            ygap=5,
            showscale=False,
            hoverongaps=False,
            hovertemplate="%{customdata}<extra></extra>",
        )
    )
    if star_x:
        figure.add_trace(
            go.Scatter(
                x=star_x,
                y=star_y,
                mode="text",
                text=["★"] * len(star_x),
                textfont={"size": 15, "color": GOLD},
                hoverinfo="skip",
                showlegend=False,
            )
        )

    figure.update_layout(
        template=PLOTLY_TEMPLATE,
        height=max(300, week_count * 78 + 90),
        margin={"l": 8, "r": 8, "t": 28, "b": 8},
        showlegend=False,
        xaxis={
            "tickmode": "array",
            "tickvals": list(range(7)),
            "ticktext": list(WEEKDAYS),
            "side": "top",
            "ticks": "",
            "fixedrange": True,
            "showgrid": False,
            "zeroline": False,
        },
        yaxis={
            "tickmode": "array",
            "tickvals": list(range(week_count)),
            "ticktext": [""] * week_count,
            "autorange": "reversed",
            "ticks": "",
            "fixedrange": True,
            "showgrid": False,
            "zeroline": False,
            "scaleanchor": "x",
            "scaleratio": 1,
        },
    )
    return figure


def _render_legend(metric: str) -> None:
    """현재 지표의 저량·고량 색상 범례를 표시합니다."""
    st.caption("적음  →  많음")
    for column, color, label in zip(
        st.columns(5),
        HEATMAP_COLORS,
        _legend_labels(metric),
        strict=True,
    ):
        with column:
            st.markdown(
                f'<div class="booklog-heatmap-swatch" '
                f'style="--booklog-swatch-color:{color};"></div>',
                unsafe_allow_html=True,
            )
            st.caption(label)
    st.caption("★ 완독한 날")


def _render_month_kpis(
    month: date,
    month_sessions,
    totals: dict[str, dict[str, int]],
    total_minutes: int,
    total_pages: int,
    has_page_records: bool,
) -> None:
    """선택 월의 독서일·시간·페이지 요약 카드를 표시합니다."""
    period = f"{month.year}년 {month.month}월"
    columns = st.columns(3 if has_page_records else 2)
    metrics: list[tuple[str, str, str]] = [
        ("이번 달 독서일", f"{len(totals)}일", period),
        (
            "총 독서 시간",
            f"{total_minutes // 60}시간 {total_minutes % 60}분",
            period,
        ),
    ]
    if has_page_records:
        metrics.append(("읽은 페이지", f"{total_pages}쪽", period))
    for column, (label, value, caption) in zip(columns, metrics, strict=True):
        with column:
            kpi_card(label, value, caption)
    if month_sessions.empty:
        st.info("이 달에는 독서 기록이 없어요.")


def _render_day_detail(selected_day: date, sessions, books) -> None:
    """선택 날짜의 독서 세션과 완독 도서를 표시합니다."""
    day_text = selected_day.strftime("%Y-%m-%d")
    section_title(f"{selected_day.month}월 {selected_day.day}일 상세")

    day_sessions = sessions.loc[sessions["start_dt"].str[:10] == day_text]
    if day_sessions.empty:
        empty_state("이 날짜의 독서 기록이 없어요.")
    else:
        titles = dict(zip(books["book_id"], books["title"], strict=True))
        rows = []
        for _, session in day_sessions.iterrows():
            pages = str(session["pages_read"]).strip()
            rows.append(
                {
                    "책 제목": titles.get(session["book_id"], "알 수 없는 책"),
                    "분": f"{_integer(session['minutes'])}분",
                    "페이지": f"{_integer(pages)}쪽" if pages else "—",
                    "입력 방식": "타이머" if session["source"] == "timer" else "수동",
                }
            )
        st.dataframe(rows, hide_index=True, width="stretch")

    finished_books = books.loc[
        (books["status"] == "완독") & (books["finish_date"] == day_text)
    ]
    section_title("이날 완독한 책")
    if finished_books.empty:
        st.caption("이날 완독한 책이 없어요.")
        return
    columns = st.columns(min(4, len(finished_books)))
    for index, (_, book) in enumerate(finished_books.iterrows()):
        with columns[index % len(columns)]:
            book_card(book.to_dict())


def render() -> None:
    """월간 독서 히트맵과 날짜별 세션 기록을 렌더링합니다."""
    page_header("캘린더", "날짜별 독서 기록을 살펴보세요")

    today = date.today()
    if MONTH_KEY not in st.session_state:
        st.session_state[MONTH_KEY] = today.replace(day=1)
    if DETAIL_DATE_KEY not in st.session_state:
        st.session_state[DETAIL_DATE_KEY] = today

    previous, month_label, following = st.columns([1, 3, 1])
    with previous:
        if st.button("← 이전 달", key="calendar_previous_month"):
            st.session_state[MONTH_KEY] = _shift_month(
                st.session_state[MONTH_KEY], -1
            )
            st.session_state[DETAIL_DATE_KEY] = st.session_state[MONTH_KEY]
            st.rerun()
    with month_label:
        month = st.session_state[MONTH_KEY]
        st.markdown(
            f'<h3 class="booklog-calendar-month">'
            f"{month.year}년 {month.month}월</h3>",
            unsafe_allow_html=True,
        )
    with following:
        if st.button("다음 달 →", key="calendar_next_month"):
            st.session_state[MONTH_KEY] = _shift_month(
                st.session_state[MONTH_KEY], 1
            )
            st.session_state[DETAIL_DATE_KEY] = st.session_state[MONTH_KEY]
            st.rerun()

    metric = st.radio(
        "히트맵 지표",
        (TIME_METRIC, PAGE_METRIC),
        horizontal=True,
        key=METRIC_KEY,
    )
    sessions = data_store.read_table("sessions")
    books = data_store.read_table("books")
    sessions = _include_completion_pages(sessions, books)
    month_sessions = _month_sessions(sessions, month)
    totals, total_minutes, total_pages, has_page_records = _session_totals(
        month_sessions
    )
    completed_days = _completed_days(books, month)

    section_title("월별 독서 히트맵")
    figure = _calendar_figure(month, metric, totals, completed_days)
    st.plotly_chart(
        figure,
        width="stretch",
        config={"displayModeBar": False},
        key="calendar_heatmap",
    )
    _render_legend(metric)
    _render_month_kpis(
        month,
        month_sessions,
        totals,
        total_minutes,
        total_pages,
        has_page_records,
    )

    section_title("날짜 상세")
    selected_day = st.date_input("날짜 선택", key=DETAIL_DATE_KEY)
    _render_day_detail(selected_day, sessions, books)
