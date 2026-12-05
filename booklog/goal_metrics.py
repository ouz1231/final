"""홈과 목표 화면에서 공유하는 연간 목표 계산을 제공합니다."""

from __future__ import annotations

import calendar
import math
from dataclasses import dataclass
from datetime import date

import pandas as pd

DEFAULT_YEARLY_GOAL = 30


@dataclass(frozen=True)
class YearlyGoalMetrics:
    """기준일 시점의 연간 목표 및 완독 페이스 계산 결과입니다."""

    reference_date: date
    goal: int
    completed_books: tuple[dict[str, str], ...]
    completed_count: int
    percent: float
    remaining_books: int
    elapsed_days: int
    expected_books: float
    remaining_weeks: int
    weekly_needed: float
    projected_books: int
    pace_status: str
    achieved: bool


def _parse_finish_date(value: object) -> date | None:
    """표준 날짜 문자열을 날짜 객체로 변환합니다."""
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def _pace_status(
    completed_count: int,
    goal: int,
) -> str:
    """목표 달성률 구간에 따른 현재 페이스 상태를 반환합니다."""
    if goal == 0:
        return "-"
    if completed_count > goal:
        return "앞서가는 중"
    if completed_count == goal:
        return "올해의 책장 완성!"

    if completed_count * 5 < goal:
        return "기분 좋은 시작"
    if completed_count * 5 < goal * 2:
        return "책장이 채워지는 중"
    if completed_count * 5 < goal * 3:
        return "순조롭게 진행 중"
    if completed_count * 5 < goal * 4:
        return "목표에 가까워지는 중"
    return "마지막 한 걸음"


def calculate_yearly_goal_metrics(
    books: pd.DataFrame,
    goal: int,
    reference_date: date,
) -> YearlyGoalMetrics:
    """기준 연도의 완독 책과 연간 목표 페이스 지표를 계산합니다."""
    goal = max(0, int(goal))
    completed_books = []
    for _, book in books.iterrows():
        finish_date = _parse_finish_date(book["finish_date"])
        if (
            finish_date is not None
            and finish_date.year == reference_date.year
            and finish_date <= reference_date
        ):
            completed_books.append(
                {str(column): str(value) for column, value in book.items()}
            )

    completed_count = len(completed_books)
    remaining_books = max(0, goal - completed_count)
    percent = completed_count / goal * 100 if goal else 0
    elapsed_days = max(
        0,
        (reference_date - date(reference_date.year, 1, 1)).days,
    )
    expected_books = goal * elapsed_days / 365 if goal else 0
    days_in_year = 366 if calendar.isleap(reference_date.year) else 365
    remaining_days = max(0, days_in_year - elapsed_days)
    remaining_weeks = math.ceil(remaining_days / 7)
    weekly_needed = remaining_books / remaining_weeks if remaining_weeks else 0
    projected_books = (
        round(completed_count / elapsed_days * 365) if elapsed_days else 0
    )
    pace_status = _pace_status(
        completed_count,
        goal,
    )
    achieved = goal > 0 and completed_count >= goal

    return YearlyGoalMetrics(
        reference_date=reference_date,
        goal=goal,
        completed_books=tuple(completed_books),
        completed_count=completed_count,
        percent=percent,
        remaining_books=remaining_books,
        elapsed_days=elapsed_days,
        expected_books=expected_books,
        remaining_weeks=remaining_weeks,
        weekly_needed=weekly_needed,
        projected_books=projected_books,
        pace_status=pace_status,
        achieved=achieved,
    )
