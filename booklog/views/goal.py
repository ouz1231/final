"""연간 독서 목표와 완독 페이스를 보여줍니다."""

from __future__ import annotations

import html
from datetime import date

import plotly.graph_objects as go
import streamlit as st

import data_store
from components import kpi_card, page_header, ring, section_title
from goal_metrics import DEFAULT_YEARLY_GOAL, calculate_yearly_goal_metrics
from theme import GENRES, GENRE_COLORS, PLOTLY_TEMPLATE

GOAL_INPUT_KEY = "yearly_goal_books_input"
REFERENCE_DATE_KEY = "yearly_goal_reference_date"
BALLOONS_KEY = "yearly_goal_balloons_shown"
RING_CONTAINER_KEY = "yearly_goal_ring"

# 링 위젯을 열(column) 한가운데에 놓기 위한 CSS.
# 링 컨테이너(key=RING_CONTAINER_KEY) 안의 마크다운만 대상으로 한다.
RING_CENTER_CSS = (
    "<style>"
    f".st-key-{RING_CONTAINER_KEY} [data-testid='stMarkdownContainer']"
    "{display:flex;justify-content:center;}"
    f".st-key-{RING_CONTAINER_KEY} [data-testid='stMarkdownContainer'] > *"
    "{margin-left:auto;margin-right:auto;}"
    f".st-key-{RING_CONTAINER_KEY} svg{{display:block;margin:0 auto;}}"
    "</style>"
)


def _integer(value: object, default: int = 0) -> int:
    """CSV 설정값과 숫자 입력을 안전하게 정수로 변환합니다."""
    try:
        return max(0, int(float(value)))
    except (TypeError, ValueError, OverflowError):
        return default


def _save_yearly_goal() -> None:
    """연간 목표 권수를 설정 테이블에 저장합니다."""
    goal = _integer(st.session_state[GOAL_INPUT_KEY], DEFAULT_YEARLY_GOAL)
    data_store.set_setting("yearly_goal_books", str(goal))
    st.toast("연간 독서 목표를 저장했어요.")


def _render_goal_card(
    completed_count: int,
    goal: int,
    percent: float,
    remaining: int,
    status_text: str,
    achieved: bool,
) -> None:
    """달성률 링과 목표 상태를 큰 카드로 표시합니다."""
    with st.container(border=True):
        columns = st.columns([1, 0.7, 1])
        with columns[1]:
            with st.container(key=RING_CONTAINER_KEY):
                ring(
                    percent,
                    f"{completed_count} / {goal}권",
                    size=200,
                    center_font_size=19,
                )
            st.markdown(
                f'{RING_CENTER_CSS}<div class="booklog-goal-percent">{percent:.0f}% 달성</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="booklog-goal-remaining">{remaining}권 남았어요</div>',
                unsafe_allow_html=True,
            )
        if achieved:
            st.markdown(
                '<div class="booklog-goal-achievement">'
                '<span class="booklog-achievement">목표 달성</span></div>',
                unsafe_allow_html=True,
            )
        st.markdown(
            f'<div class="booklog-goal-status">'
            f"{html.escape(status_text)}</div>",
            unsafe_allow_html=True,
        )


def _render_pace_cards(
    remaining: int,
    weeks_remaining: int,
    weekly_needed: float,
    pace_status: str,
    projected_count: int,
) -> None:
    """남은 권수·주수와 현재 페이스 요약 카드를 표시합니다."""
    metrics = (
        ("남은 권수", f"{remaining}권"),
        ("남은 주 수", f"{weeks_remaining}주"),
        ("주당 필요 권수", f"{weekly_needed:.1f}권"),
        ("현재 페이스", pace_status),
        ("연말 예상 완독", f"{projected_count}권"),
    )
    columns = st.columns(len(metrics))
    for column, (label, value) in zip(columns, metrics, strict=True):
        with column:
            kpi_card(label, value)


def _render_milestones(goal: int, completed_count: int) -> None:
    """10권 단위와 목표 권수 이정표를 칩으로 표시합니다."""
    section_title("마일스톤")
    if goal <= 0:
        st.caption("목표 권수를 설정하면 이정표가 표시돼요.")
        return

    milestones = list(range(10, goal + 1, 10))
    if not milestones or milestones[-1] != goal:
        milestones.append(goal)
    chips = []
    for milestone in milestones:
        reached = completed_count >= milestone
        chips.append(
            f'<span class="booklog-milestone '
            f'{"is-reached" if reached else "is-pending"}">'
            f"{html.escape(str(milestone))}권</span>"
        )
    st.markdown(
        '<div class="booklog-milestones">'
        + "".join(chips)
        + "</div>",
        unsafe_allow_html=True,
    )
    next_milestone = next(
        (milestone for milestone in milestones if milestone > completed_count), None
    )
    if next_milestone is None:
        st.caption("모든 이정표를 달성했어요!")
    else:
        st.caption(f"다음 이정표까지 {next_milestone - completed_count}권")


def _render_genre_chart(completed_books: list[dict[str, str]]) -> None:
    """장르별 완독 권수와 비율을 막대차트와 요약 카드로 표시합니다."""
    counts = {
        genre: sum(book.get("genre", "") == genre for book in completed_books)
        for genre in GENRES
    }
    total = sum(counts.values())
    colors = [GENRE_COLORS[genre] for genre in GENRES]

    figure = go.Figure(
        go.Bar(
            x=list(GENRES),
            y=[counts[genre] for genre in GENRES],
            marker_color=colors,
            text=[f"{counts[genre]}권" for genre in GENRES],
            textposition="outside",
            hovertemplate="%{x} · %{y}권<extra></extra>",
        )
    )
    figure.update_layout(
        template=PLOTLY_TEMPLATE,
        height=330,
        showlegend=False,
        margin={"l": 12, "r": 12, "t": 24, "b": 12},
        xaxis={"title": None, "fixedrange": True},
        yaxis={
            "title": "완독 권수",
            "rangemode": "tozero",
            "dtick": 1,
            "fixedrange": True,
        },
    )
    st.plotly_chart(
        figure,
        width="stretch",
        config={"displayModeBar": False},
        key="yearly_goal_genre_chart",
    )

    columns = st.columns(len(GENRES))
    for column, genre in zip(columns, GENRES, strict=True):
        count = counts[genre]
        percentage = count / total * 100 if total else 0
        with column:
            kpi_card(f"{genre} 비율", f"{percentage:.0f}%", f"{count}권")


def render() -> None:
    """연간 목표, 페이스, 이정표와 장르 분포를 렌더링합니다."""
    page_header("목표", "나만의 독서 목표를 세워보세요")

    if GOAL_INPUT_KEY not in st.session_state:
        stored_goal = data_store.get_setting(
            "yearly_goal_books", str(DEFAULT_YEARLY_GOAL)
        )
        st.session_state[GOAL_INPUT_KEY] = _integer(
            stored_goal, DEFAULT_YEARLY_GOAL
        )
    if REFERENCE_DATE_KEY not in st.session_state:
        st.session_state[REFERENCE_DATE_KEY] = date.today()

    goal_column, save_column = st.columns([0.72, 0.28], vertical_alignment="bottom")
    with goal_column:
        st.number_input(
            "연간 목표 권수",
            min_value=0,
            step=1,
            key=GOAL_INPUT_KEY,
        )
    with save_column:
        st.button(
            "목표 저장",
            key="yearly_goal_save",
            on_click=_save_yearly_goal,
            use_container_width=True,
        )

    with st.expander("기준 날짜"):
        reference_date = st.date_input(
            "페이스 계산 기준일",
            key=REFERENCE_DATE_KEY,
        )

    goal = _integer(st.session_state[GOAL_INPUT_KEY], DEFAULT_YEARLY_GOAL)
    metrics = calculate_yearly_goal_metrics(
        data_store.read_table("books"),
        goal,
        reference_date,
    )
    if metrics.achieved and not st.session_state.get(BALLOONS_KEY, False):
        st.balloons()
        st.session_state[BALLOONS_KEY] = True

    _render_goal_card(
        metrics.completed_count,
        metrics.goal,
        metrics.percent,
        metrics.remaining_books,
        metrics.pace_status,
        metrics.achieved,
    )

    section_title("연간 페이스")
    _render_pace_cards(
        metrics.remaining_books,
        metrics.remaining_weeks,
        metrics.weekly_needed,
        metrics.pace_status,
        metrics.projected_books,
    )
    st.caption(
        f"기준일 {reference_date.strftime('%Y-%m-%d')} · "
        f"기대 완독 {metrics.expected_books:.1f}권 · "
        f"실제 완독 {metrics.completed_count}권"
    )

    _render_milestones(metrics.goal, metrics.completed_count)
    section_title("장르별 완독")
    _render_genre_chart(list(metrics.completed_books))