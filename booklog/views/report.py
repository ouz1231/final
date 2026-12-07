"""연간 독서 기록을 편집적인 결산 리포트로 보여줍니다."""

from __future__ import annotations

import calendar
import html
import io
import math
from datetime import date

import plotly.graph_objects as go
import pandas as pd
import streamlit as st

import data_store
from components import (
    book_card,
    empty_state,
    kpi_card,
    page_header,
    quote_card,
    section_title,
    star_display,
)
from goal_metrics import DEFAULT_YEARLY_GOAL, calculate_yearly_goal_metrics
from theme import (
    BURGUNDY,
    GENRES,
    GENRE_COLORS,
    GOLD,
    HEATMAP_COLORS,
    PLOTLY_TEMPLATE,
)

REPORT_YEAR_KEY = "report_selected_year"
RATING_LABELS = ("1점", "2점", "3점", "4점", "5점")
WEEKDAYS = ("월", "화", "수", "목", "금", "토", "일")


def _integer(value: object) -> int:
    """CSV 숫자 값을 안전하게 0 이상의 정수로 변환합니다."""
    try:
        return max(0, int(float(value)))
    except (TypeError, ValueError, OverflowError):
        return 0


def _parse_finish_date(value: object) -> date | None:
    """표준 날짜 문자열을 날짜 객체로 변환합니다."""
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def _rating_map(ratings: pd.DataFrame, book_ids: set[str]) -> dict[str, int]:
    """지정한 책들의 유효한 별점을 책 ID로 매핑합니다."""
    result: dict[str, int] = {}
    for _, rating in ratings.iterrows():
        book_id = str(rating["book_id"])
        value = _integer(rating["rating"])
        if book_id in book_ids and 1 <= value <= 5:
            result[book_id] = value
    return result


def _yearly_sessions(sessions: pd.DataFrame, year: int):
    """세션 시작일 연도를 기준으로 월별 독서 시간을 집계합니다."""
    monthly_minutes = [0] * 12
    yearly = []
    for _, session in sessions.iterrows():
        session_date = _parse_finish_date(str(session["start_dt"])[:10])
        if session_date is None or session_date.year != year:
            continue
        minutes = _integer(session["minutes"])
        monthly_minutes[session_date.month - 1] += minutes
        yearly.append(session)
    return yearly, monthly_minutes


def _rating_average(ratings: dict[str, int]) -> str:
    """별점 매핑의 평균을 소수 첫째 자리 문자열로 반환합니다."""
    if not ratings:
        return "—"
    return f"{sum(ratings.values()) / len(ratings):.1f}점"


def _render_hero(year: int, achieved: bool) -> None:
    """연도 표기와 독립 리포트 제목을 표시합니다."""
    with st.container(border=True):
        st.markdown(
            f'<div class="booklog-report-kicker">'
            f'{year} · MY READING YEAR</div>'
            '<div class="booklog-report-title">A year in books.</div>'
            '<div class="booklog-report-subtitle">'
            '올 한 해 책과 함께 쌓아온 시간을 돌아봅니다.</div>',
            unsafe_allow_html=True,
        )
        if achieved:
            st.markdown(
                '<div class="booklog-report-achievement">'
                '<span class="booklog-achievement">목표 달성</span></div>',
                unsafe_allow_html=True,
            )


def _render_book_of_year(
    best_book: dict[str, str] | None,
    best_rating: int | None,
    reviews: pd.DataFrame,
) -> None:
    """최고 별점 도서와 선택 이유인 한줄평을 표시합니다."""
    section_title("BOOK OF THE YEAR")
    if best_book is None or best_rating is None:
        empty_state("이 해에 별점을 남긴 완독 책이 아직 없어요.")
        return

    book_id = best_book["book_id"]
    matching_reviews = reviews.loc[reviews["book_id"] == book_id]
    one_line = (
        str(matching_reviews.iloc[-1]["one_line"]).strip()
        if not matching_reviews.empty
        else ""
    )
    with st.container(border=True):
        cover_column, detail_column = st.columns([0.38, 0.62])
        with cover_column:
            book_card(best_book, rating=best_rating)
        with detail_column:
            st.caption("올해 가장 높은 별점을 받은 책")
            star_display(best_rating)
            if one_line:
                st.markdown(
                    '<div class="booklog-report-review">'
                    f"{html.escape(one_line)}</div>",
                    unsafe_allow_html=True,
                )
            else:
                st.caption("선택 이유가 될 한줄평이 아직 없어요.")


def _render_charts(
    completed_books: list[dict[str, str]],
    monthly_minutes: list[int],
    rating_map: dict[str, int],
) -> None:
    """월별 완독·독서 시간과 장르·별점 분포 차트를 표시합니다."""
    monthly_books = [0] * 12
    genre_counts = {genre: 0 for genre in GENRES}
    for book in completed_books:
        finish_date = _parse_finish_date(book.get("finish_date", ""))
        if finish_date is not None:
            monthly_books[finish_date.month - 1] += 1
        if book.get("genre", "") in genre_counts:
            genre_counts[book["genre"]] += 1

    monthly_hours = [minutes / 60 for minutes in monthly_minutes]
    rating_counts = {
        rating: sum(value == rating for value in rating_map.values())
        for rating in range(1, 6)
    }
    months = [f"{month}월" for month in range(1, 13)]

    completion_figure = go.Figure(
        go.Bar(
            x=months,
            y=monthly_books,
            marker_color=BURGUNDY,
            hovertemplate="%{x} · %{y}권<extra></extra>",
        )
    )
    completion_figure.update_layout(
        template=PLOTLY_TEMPLATE,
        title="월별 완독 권수",
        height=330,
        showlegend=False,
        margin={"l": 12, "r": 12, "t": 48, "b": 12},
        xaxis={"fixedrange": True},
        yaxis={"title": "권", "rangemode": "tozero", "dtick": 1, "fixedrange": True},
    )

    genre_figure = go.Figure(
        go.Pie(
            labels=list(GENRES),
            values=[genre_counts[genre] for genre in GENRES],
            hole=0.58,
            sort=False,
            marker={"colors": [GENRE_COLORS[genre] for genre in GENRES]},
            textinfo="label+percent",
            hovertemplate="%{label} · %{value}권 (%{percent})<extra></extra>",
        )
    )
    genre_figure.update_layout(
        template=PLOTLY_TEMPLATE,
        title="장르 비율",
        height=330,
        showlegend=False,
        margin={"l": 12, "r": 12, "t": 48, "b": 12},
    )

    time_figure = go.Figure(
        go.Scatter(
            x=months,
            y=monthly_hours,
            mode="lines+markers",
            line={"color": BURGUNDY, "width": 3},
            marker={"color": GOLD, "size": 8},
            hovertemplate="%{x} · %{y:.1f}시간<extra></extra>",
        )
    )
    time_figure.update_layout(
        template=PLOTLY_TEMPLATE,
        title="월별 독서 시간",
        height=330,
        showlegend=False,
        margin={"l": 12, "r": 12, "t": 48, "b": 12},
        xaxis={"fixedrange": True},
        yaxis={"title": "시간", "rangemode": "tozero", "fixedrange": True},
    )

    rating_figure = go.Figure(
        go.Bar(
            x=list(RATING_LABELS),
            y=[rating_counts[rating] for rating in range(1, 6)],
            marker_color=GOLD,
            hovertemplate="%{x} · %{y}권<extra></extra>",
        )
    )
    rating_figure.update_layout(
        template=PLOTLY_TEMPLATE,
        title="별점 분포",
        height=330,
        showlegend=False,
        margin={"l": 12, "r": 12, "t": 48, "b": 12},
        xaxis={"fixedrange": True},
        yaxis={"title": "권", "rangemode": "tozero", "dtick": 1, "fixedrange": True},
    )

    charts = (
        ("report_monthly_books", completion_figure),
        ("report_genre_share", genre_figure),
        ("report_monthly_time", time_figure),
        ("report_rating_distribution", rating_figure),
    )
    for index in range(0, len(charts), 2):
        columns = st.columns(2)
        for column, (key, figure) in zip(
            columns,
            charts[index : index + 2],
            strict=True,
        ):
            with column:
                st.plotly_chart(
                    figure,
                    width="stretch",
                    config={"displayModeBar": False},
                    key=key,
                )


def _render_activity_heatmap(year: int, yearly_sessions) -> None:
    """연간 일별 독서 시간을 주×요일 5단계 히트맵으로 표시합니다."""
    year_start = date(year, 1, 1)
    day_count = 366 if calendar.isleap(year) else 365
    first_weekday = year_start.weekday()
    week_count = (first_weekday + day_count + 6) // 7
    daily_minutes: dict[str, int] = {}
    for session in yearly_sessions:
        day_text = str(session["start_dt"])[:10]
        daily_minutes[day_text] = daily_minutes.get(day_text, 0) + _integer(
            session["minutes"]
        )

    z_values: list[list[int | None]] = [
        [None for _ in range(week_count)] for _ in range(7)
    ]
    hover_text = [["" for _ in range(week_count)] for _ in range(7)]
    for day_offset in range(day_count):
        current_day = date.fromordinal(year_start.toordinal() + day_offset)
        week_index = (first_weekday + day_offset) // 7
        weekday = current_day.weekday()
        minutes = daily_minutes.get(current_day.strftime("%Y-%m-%d"), 0)
        if minutes <= 0:
            level = 0
        elif minutes <= 20:
            level = 1
        elif minutes <= 40:
            level = 2
        elif minutes <= 60:
            level = 3
        else:
            level = 4
        z_values[weekday][week_index] = level
        hover_text[weekday][week_index] = (
            f"{current_day:%Y-%m-%d} · {minutes}분"
        )

    month_ticks: list[int] = []
    month_labels: list[str] = []
    seen_weeks: set[int] = set()
    for month in range(1, 13):
        month_start = date(year, month, 1)
        week_index = (first_weekday + month_start.timetuple().tm_yday - 1) // 7
        if week_index not in seen_weeks:
            month_ticks.append(week_index)
            month_labels.append(f"{month}월")
            seen_weeks.add(week_index)

    figure = go.Figure(
        go.Heatmap(
            z=z_values,
            x=list(range(week_count)),
            y=list(range(7)),
            customdata=hover_text,
            colorscale=[
                [index / 4, color]
                for index, color in enumerate(HEATMAP_COLORS)
            ],
            zmin=0,
            zmax=4,
            xgap=2,
            ygap=2,
            showscale=False,
            hoverongaps=False,
            hovertemplate="%{customdata}<extra></extra>",
        )
    )
    figure.update_layout(
        template=PLOTLY_TEMPLATE,
        height=240,
        margin={"l": 8, "r": 8, "t": 24, "b": 8},
        xaxis={
            "tickmode": "array",
            "tickvals": month_ticks,
            "ticktext": month_labels,
            "side": "top",
            "ticks": "",
            "fixedrange": True,
            "showgrid": False,
            "zeroline": False,
        },
        yaxis={
            "tickmode": "array",
            "tickvals": list(range(7)),
            "ticktext": list(WEEKDAYS),
            "autorange": "reversed",
            "ticks": "",
            "fixedrange": True,
            "showgrid": False,
            "zeroline": False,
        },
    )
    section_title("연간 독서 활동 히트맵")
    st.plotly_chart(
        figure,
        width="stretch",
        config={"displayModeBar": False},
        key="report_activity_heatmap",
    )


def _render_highlights(
    completed_books: list[dict[str, str]],
    best_book: dict[str, str] | None,
    quotes: pd.DataFrame,
) -> None:
    """최다 장르·가장 두꺼운 책·대표 인용을 하이라이트로 표시합니다."""
    section_title("올해의 하이라이트")
    genre_counts = {
        genre: sum(book.get("genre", "") == genre for book in completed_books)
        for genre in GENRES
    }
    top_genre = max(GENRES, key=lambda genre: genre_counts[genre])
    thickest_book = max(
        completed_books,
        key=lambda book: _integer(book.get("total_pages", 0)),
        default=None,
    )
    columns = st.columns(3)
    with columns[0]:
        if completed_books and genre_counts[top_genre]:
            kpi_card("최다 장르", top_genre, f"{genre_counts[top_genre]}권")
        else:
            kpi_card("최다 장르", "—", "완독 기록 없음")
    with columns[1]:
        if thickest_book is not None:
            kpi_card(
                "가장 두꺼운 책",
                thickest_book.get("title", "제목 없음"),
                f"{_integer(thickest_book.get('total_pages', 0))}쪽",
            )
        else:
            kpi_card("가장 두꺼운 책", "—", "완독 기록 없음")
    with columns[2]:
        if best_book is None:
            empty_state("대표 인용을 고를 책이 없어요.")
            return
        best_quotes = quotes.loc[quotes["book_id"] == best_book["book_id"]]
        if best_quotes.empty:
            empty_state("이 책의 인용을 아직 저장하지 않았어요.")
            return
        best_quotes = best_quotes.sort_values(
            "created_at",
            ascending=False,
            kind="stable",
        )
        quote = best_quotes.iloc[0]
        quote_card(
            quote["text"],
            best_book.get("title", ""),
            quote["page"] or None,
        )


def _render_next_year_recommendations(
    year: int,
    completed_books: list[dict[str, str]],
    yearly_goal: int,
    total_pages: int,
    total_minutes: int,
    reviews: pd.DataFrame,
) -> None:
    """올해 목표와 기록을 바탕으로 다음 해 독서 목표 후보를 제안합니다."""
    completed_count = len(completed_books)
    if completed_count >= yearly_goal:
        book_goal = math.ceil(max(completed_count, yearly_goal) * 1.1)
    else:
        book_goal = max(completed_count, yearly_goal)

    recommendations = [
        (
            "완독 권수",
            f"{book_goal}권",
            f"올해 목표 {yearly_goal}권 · 완독 {completed_count}권",
        )
    ]
    if total_pages > 0:
        page_goal = math.ceil(total_pages * 1.1 / 100) * 100
        recommendations.append(
            ("총 페이지", f"{page_goal:,}쪽", f"올해 {total_pages:,}쪽")
        )
    if total_minutes > 0:
        reading_hours = total_minutes / 60
        hour_goal = math.ceil(reading_hours * 1.1)
        recommendations.append(
            (
                "독서 시간",
                f"연 {hour_goal}시간",
                f"올해 {reading_hours:.1f}시간",
            )
        )

    genres_read = {
        book.get("genre", "").strip()
        for book in completed_books
        if book.get("genre", "").strip() in GENRES
    }
    if genres_read:
        genre_goal = min(len(GENRES), len(genres_read) + 1)
        recommendations.append(
            (
                "장르 다양성",
                f"{genre_goal}종",
                f"올해 {len(genres_read)}종의 장르를 읽었어요",
            )
        )

    completed_ids = {book["book_id"] for book in completed_books}
    reviewed_ids = {
        str(review["book_id"])
        for _, review in reviews.iterrows()
        if str(review["book_id"]) in completed_ids
        and str(review["one_line"]).strip()
    }
    if completed_count > 0:
        review_goal = math.ceil(book_goal * 0.8)
        recommendations.append(
            (
                "한줄평 기록",
                f"{review_goal}권",
                f"올해 {len(reviewed_ids)}/{completed_count}권 · 내년 목표의 80%",
            )
        )

    section_title(f"{year + 1}년 목표 추천")
    st.caption(
        "달성한 완독 목표와 쪽수·시간은 약 10% 높이고, 장르는 1종 추가, "
        "한줄평은 내년 완독 목표의 80%를 제안해요."
    )
    for start in range(0, len(recommendations), 3):
        columns = st.columns(3)
        for column, (label, value, basis) in zip(
            columns,
            recommendations[start : start + 3],
            strict=False,
        ):
            with column:
                kpi_card(label, value, basis)


def _render_csv_download(
    year: int,
    completed_books: list[dict[str, str]],
    rating_map: dict[str, int],
    reviews: pd.DataFrame,
) -> None:
    """선택 연도의 완독 책 목록을 UTF-8-SIG CSV로 내려받게 합니다."""
    review_map: dict[str, str] = {}
    for _, review in reviews.iterrows():
        review_map[str(review["book_id"])] = str(review["one_line"])
    rows = [
        {
            "제목": book.get("title", ""),
            "저자": book.get("author", ""),
            "장르": book.get("genre", ""),
            "태그": book.get("tags", ""),
            "별점": rating_map.get(book["book_id"], ""),
            "한줄평": review_map.get(book["book_id"], ""),
            "완독일": book.get("finish_date", ""),
        }
        for book in completed_books
    ]
    csv_buffer = io.BytesIO()
    pd.DataFrame(
        rows,
        columns=("제목", "저자", "장르", "태그", "별점", "한줄평", "완독일"),
    ).to_csv(csv_buffer, index=False, encoding="utf-8-sig")
    st.download_button(
        "결산 CSV 다운로드",
        data=csv_buffer.getvalue(),
        file_name=f"booklog_reading_report_{year}.csv",
        mime="text/csv",
        use_container_width=True,
        key="report_csv_download",
    )


def render() -> None:
    """연도를 선택해 완독과 독서 활동을 연말 결산으로 보여줍니다."""
    page_header("연말 결산", "한 해의 독서 기록을 감성적인 리포트로 정리해요")

    today = date.today()
    books = data_store.read_table("books")
    finish_years = {
        finish_date.year
        for value in books["finish_date"]
        if (finish_date := _parse_finish_date(value)) is not None
    }
    years = sorted(finish_years | {today.year}, reverse=True)
    if st.session_state.get(REPORT_YEAR_KEY) not in years:
        st.session_state[REPORT_YEAR_KEY] = today.year
    selected_year = st.selectbox(
        "결산 연도",
        years,
        format_func=lambda year: f"{year}년",
        key=REPORT_YEAR_KEY,
    )

    as_of = (
        min(today, date(selected_year, 12, 31))
        if selected_year == today.year
        else date(selected_year, 12, 31)
    )
    goal_value = data_store.get_setting(
        "yearly_goal_books", str(DEFAULT_YEARLY_GOAL)
    )
    try:
        yearly_goal = max(0, int(float(goal_value)))
    except (TypeError, ValueError, OverflowError):
        yearly_goal = DEFAULT_YEARLY_GOAL
    goal_metrics = calculate_yearly_goal_metrics(books, yearly_goal, as_of)
    completed_books = list(goal_metrics.completed_books)
    book_ids = {book["book_id"] for book in completed_books}

    sessions = data_store.read_table("sessions")
    yearly_sessions, monthly_minutes = _yearly_sessions(sessions, selected_year)
    total_minutes = sum(_integer(session["minutes"]) for session in yearly_sessions)
    total_pages = sum(_integer(book.get("total_pages", 0)) for book in completed_books)

    ratings = data_store.read_table("ratings")
    yearly_ratings = _rating_map(ratings, book_ids)
    average_rating = _rating_average(yearly_ratings)

    _render_hero(selected_year, goal_metrics.achieved)
    metrics = (
        ("읽은 책", f"{len(completed_books)}권"),
        ("총 페이지", f"{total_pages:,}쪽"),
        ("독서 시간", f"{total_minutes / 60:.1f}시간"),
        ("평균 별점", average_rating),
    )
    columns = st.columns(4)
    for column, (label, value) in zip(columns, metrics, strict=True):
        with column:
            kpi_card(label, value)

    reviews = data_store.read_table("reviews")
    rated_books = [
        (book, yearly_ratings[book["book_id"]])
        for book in completed_books
        if book["book_id"] in yearly_ratings
    ]
    best_book, best_rating = max(
        rated_books,
        key=lambda item: (item[1], item[0].get("finish_date", "")),
        default=(None, None),
    )
    _render_book_of_year(best_book, best_rating, reviews)

    _render_charts(completed_books, monthly_minutes, yearly_ratings)
    _render_activity_heatmap(selected_year, yearly_sessions)

    quotes = data_store.read_table("quotes")
    _render_highlights(completed_books, best_book, quotes)
    _render_next_year_recommendations(
        selected_year,
        completed_books,
        yearly_goal,
        total_pages,
        total_minutes,
        reviews,
    )
    section_title("완독 목록 내려받기")
    _render_csv_download(
        selected_year,
        completed_books,
        yearly_ratings,
        reviews,
    )
