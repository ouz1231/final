"""독서 타이머와 수동 세션 기록을 제공합니다."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

import streamlit as st

import data_store
from components import empty_state, kpi_card, page_header, ring, section_title

ACTIVE_TIMER_KEYS = (
    "active_timer_book_id",
    "active_timer_start",
    "active_timer_start_page",
)
DAILY_GOAL_KEY = "timer_daily_goal_input"
PENDING_TOAST_KEY = "timer_pending_toast"
STOP_PENDING_KEY = "timer_stop_pending"
STOP_END_KEY = "timer_stop_end"
STOP_MINUTES_KEY = "timer_stop_minutes"


def _integer(value: object, default: int = 0) -> int:
    """CSV 숫자 값을 안전하게 정수로 변환합니다."""
    try:
        return int(float(value))
    except (TypeError, ValueError, OverflowError):
        return default


def _parse_datetime(value: object) -> datetime | None:
    """표준 일시 문자열을 datetime으로 변환합니다."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _format_elapsed(seconds: int) -> str:
    """경과 초를 HH:MM:SS 형식으로 반환합니다."""
    hours, remainder = divmod(max(0, int(seconds)), 3600)
    minutes, remaining_seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{remaining_seconds:02d}"


def _settings_map() -> dict[str, str]:
    """설정 테이블을 키와 값의 매핑으로 반환합니다."""
    settings = data_store.read_table("settings")
    return dict(zip(settings["key"], settings["value"], strict=True))


def _active_timer(settings: dict[str, str]) -> dict[str, Any] | None:
    """저장된 타이머 상태를 검증해 반환합니다."""
    book_id = settings.get(ACTIVE_TIMER_KEYS[0], "")
    if not book_id:
        return None
    started_at = _parse_datetime(settings.get(ACTIVE_TIMER_KEYS[1], ""))
    if started_at is None:
        return {"book_id": book_id, "invalid": True}
    return {
        "book_id": book_id,
        "started_at": started_at,
        "start_page": max(0, _integer(settings.get(ACTIVE_TIMER_KEYS[2]))),
        "invalid": False,
    }


def _clear_active_timer() -> None:
    """진행 중 타이머 설정을 비우고 종료 대기 상태를 초기화합니다."""
    for key in ACTIVE_TIMER_KEYS:
        data_store.set_setting(key, "")
    for key in (STOP_PENDING_KEY, STOP_END_KEY, STOP_MINUTES_KEY):
        st.session_state.pop(key, None)


def _queue_toast(message: str) -> None:
    """다음 렌더링에서 보여 줄 알림을 세션 상태에 저장합니다."""
    st.session_state[PENDING_TOAST_KEY] = message


def _show_pending_toast() -> None:
    """대기 중인 타이머 알림을 표시합니다."""
    message = st.session_state.pop(PENDING_TOAST_KEY, None)
    if message:
        st.toast(message)


def _daily_goal_from_settings(settings: dict[str, str]) -> int:
    """하루 목표를 설정 테이블에서 읽고 기본값 30을 적용합니다."""
    goal = _integer(settings.get("daily_goal_minutes", "30"), 30)
    return goal if goal >= 1 else 30


def _save_daily_goal() -> None:
    """하루 독서 목표 위젯 값을 설정 테이블에 저장합니다."""
    data_store.set_setting(
        "daily_goal_minutes", str(max(1, _integer(st.session_state[DAILY_GOAL_KEY], 30)))
    )


def _today_session_seconds(sessions, today: date) -> int:
    """세션 시작일을 기준으로 오늘의 저장된 독서 시간을 초 단위로 합산합니다."""
    today_text = today.strftime("%Y-%m-%d")
    today_sessions = sessions.loc[sessions["start_dt"].str[:10] == today_text]
    return sum(max(0, _integer(value)) * 60 for value in today_sessions["minutes"])


def _render_clock(
    started_at: datetime,
    saved_today_seconds: int,
    daily_goal_minutes: int,
    stop_at: datetime | None = None,
) -> None:
    """큰 HH:MM:SS 표시와 목표 달성 링을 렌더링합니다."""
    now = stop_at or datetime.now()
    elapsed_seconds = max(0, int((now - started_at).total_seconds()))
    today_seconds = saved_today_seconds
    if started_at.date() == date.today():
        today_seconds += elapsed_seconds
    percent = today_seconds / 60 / daily_goal_minutes * 100
    with st.container(horizontal=True, horizontal_alignment="center"):
        ring(
            percent,
            _format_elapsed(elapsed_seconds),
            size=176,
            center_font_size=26,
        )
    with st.container(horizontal=True, horizontal_alignment="center"):
        st.caption(
            f"오늘 {today_seconds / 60:.0f}분 · 하루 목표 {daily_goal_minutes}분"
        )


_fragment = getattr(st, "fragment", None)
if callable(_fragment):
    _clock_fragment = _fragment(run_every=1)(_render_clock)
else:
    _clock_fragment = None


def _render_timer_clock(
    started_at: datetime,
    saved_today_seconds: int,
    daily_goal_minutes: int,
    stop_at: datetime | None = None,
) -> None:
    """가능하면 1초 fragment로 시계를 갱신하고 아니면 직접 렌더링합니다."""
    if _clock_fragment is not None and stop_at is None:
        _clock_fragment(
            started_at,
            saved_today_seconds,
            daily_goal_minutes,
        )
    else:
        _render_clock(
            started_at,
            saved_today_seconds,
            daily_goal_minutes,
            stop_at,
        )
        if _clock_fragment is None and stop_at is None:
            st.button("경과 시간 새로고침", key="timer_manual_refresh")


def _begin_timer(book: dict[str, str]) -> bool:
    """다른 타이머가 없는지 확인하고 선택한 책의 시작 상태를 저장합니다."""
    settings = _settings_map()
    if settings.get(ACTIVE_TIMER_KEYS[0], ""):
        return False
    started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    current_page = max(0, _integer(book.get("current_page")))
    for key, value in zip(
        ACTIVE_TIMER_KEYS,
        (book["book_id"], started_at, str(current_page)),
        strict=True,
    ):
        data_store.set_setting(key, value)
    return True


def _stop_timer(book: dict[str, str], started_at: datetime) -> None:
    """경과 시간을 고정하고 현재 페이지 입력 단계로 전환합니다."""
    stop_at = datetime.now()
    elapsed = max(0, int((stop_at - started_at).total_seconds()))
    st.session_state[STOP_PENDING_KEY] = True
    st.session_state[STOP_END_KEY] = stop_at.strftime("%Y-%m-%d %H:%M:%S")
    st.session_state[STOP_MINUTES_KEY] = max(1, round(elapsed / 60))
    page_key = f"timer_end_page_{book['book_id']}"
    st.session_state[page_key] = max(0, _integer(book.get("current_page")))
    st.session_state[f"timer_complete_{book['book_id']}"] = False


def _save_timer_session(
    book: dict[str, str],
    started_at: datetime,
    start_page: int,
) -> None:
    """종료 입력을 sessions에 기록하고 책의 진행 상태를 갱신합니다."""
    book_id = book["book_id"]
    total_pages = max(0, _integer(book.get("total_pages")))
    page_key = f"timer_end_page_{book_id}"
    current_page = max(
        0,
        _integer(st.session_state.get(page_key, start_page), start_page),
    )
    current_page = min(current_page, total_pages) if total_pages else current_page
    stop_at = _parse_datetime(st.session_state.get(STOP_END_KEY))
    if stop_at is None:
        st.error("타이머 종료 시각을 읽을 수 없어요. 타이머를 취소하고 다시 시작해 주세요.")
        return
    minutes = max(1, _integer(st.session_state.get(STOP_MINUTES_KEY), 1))
    data_store.add_row(
        "sessions",
        {
            "session_id": data_store.new_id(),
            "book_id": book_id,
            "start_dt": started_at.strftime("%Y-%m-%d %H:%M:%S"),
            "end_dt": stop_at.strftime("%Y-%m-%d %H:%M:%S"),
            "minutes": minutes,
            "pages_read": max(0, current_page - start_page),
            "source": "timer",
        },
    )
    updates: dict[str, object] = {"current_page": current_page}
    complete_key = f"timer_complete_{book_id}"
    if (
        total_pages > 0
        and current_page >= total_pages
        and st.session_state.get(complete_key, False)
    ):
        updates.update(
            {
                "status": "완독",
                "finish_date": date.today().strftime("%Y-%m-%d"),
            }
        )
    data_store.update_row("books", "book_id", book_id, updates)
    _clear_active_timer()
    _queue_toast("독서 세션을 저장했어요.")
    st.rerun()


def _cancel_timer() -> None:
    """진행 중 세션을 저장하지 않고 타이머 상태를 취소합니다."""
    _clear_active_timer()
    _queue_toast("타이머를 저장하지 않고 취소했어요.")
    st.rerun()


def _delete_session(session_id: str) -> None:
    """독서 세션 하나를 삭제하고 알림을 예약합니다."""
    data_store.delete_rows("sessions", "session_id", session_id)
    _queue_toast("독서 세션을 삭제했어요.")


def _save_manual_session(
    book_key: str,
    date_key: str,
    minutes_key: str,
    pages_key: str,
) -> None:
    """수동 세션을 날짜 자정 기준으로 저장하고 입력값을 초기화합니다."""
    book_id = st.session_state[book_key]
    session_date = st.session_state[date_key]
    minutes = max(1, _integer(st.session_state[minutes_key], 1))
    pages_value = st.session_state[pages_key]
    start_dt = datetime.combine(session_date, time.min)
    end_dt = start_dt + timedelta(minutes=minutes)
    data_store.add_row(
        "sessions",
        {
            "session_id": data_store.new_id(),
            "book_id": book_id,
            "start_dt": start_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "end_dt": end_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "minutes": minutes,
            "pages_read": max(0, _integer(pages_value)) if pages_value is not None else "",
            "source": "manual",
        },
    )
    st.session_state[date_key] = date.today()
    st.session_state[minutes_key] = 30
    st.session_state[pages_key] = None
    _queue_toast("수동 독서 기록을 저장했어요.")


def _render_manual_entry(books) -> None:
    """읽는 중 또는 완독한 책에 대한 수동 세션 입력을 표시합니다."""
    eligible = books.loc[books["status"].isin(("읽는 중", "완독"))]
    with st.expander("수동 기록 추가"):
        if eligible.empty:
            empty_state("수동으로 기록할 읽는 중·완독 책이 없어요.")
            return

        book_by_id = {row["book_id"]: row.to_dict() for _, row in eligible.iterrows()}

        def format_book(book_id: str) -> str:
            """책 선택 목록에 제목과 저자를 표시합니다."""
            book = book_by_id[book_id]
            return f"{book['title']} · {book['author']}"

        book_key = "timer_manual_book"
        date_key = "timer_manual_date"
        minutes_key = "timer_manual_minutes"
        pages_key = "timer_manual_pages"
        if st.session_state.get(book_key) not in book_by_id:
            st.session_state[book_key] = next(iter(book_by_id))
        if date_key not in st.session_state:
            st.session_state[date_key] = date.today()
        if minutes_key not in st.session_state:
            st.session_state[minutes_key] = 30
        if pages_key not in st.session_state:
            st.session_state[pages_key] = None
        st.selectbox(
            "책",
            list(book_by_id),
            format_func=format_book,
            key=book_key,
        )
        st.date_input("날짜", key=date_key)
        st.number_input("독서 시간 (분)", min_value=1, step=1, key=minutes_key)
        st.number_input(
            "읽은 페이지 (선택)",
            min_value=0,
            value=None,
            step=1,
            key=pages_key,
        )
        st.button(
            "수동 기록 저장",
            key="timer_save_manual",
            on_click=_save_manual_session,
            args=(book_key, date_key, minutes_key, pages_key),
            use_container_width=True,
        )


def _render_recent_sessions(sessions, books) -> None:
    """최근 세션 10개와 세션별 삭제 버튼을 표시합니다."""
    section_title("최근 세션")
    if sessions.empty:
        empty_state("아직 저장된 독서 세션이 없어요.")
        return

    book_titles = dict(zip(books["book_id"], books["title"], strict=True))
    recent = sessions.sort_values("start_dt", ascending=False, kind="stable").head(10)
    heading = st.columns([0.17, 0.31, 0.12, 0.13, 0.17, 0.1])
    for column, label in zip(
        heading,
        ("날짜", "책 제목", "분", "페이지", "입력 방식", ""),
        strict=True,
    ):
        with column:
            st.caption(label)
    for _, session in recent.iterrows():
        session_id = session["session_id"]
        row = st.columns([0.17, 0.31, 0.12, 0.13, 0.17, 0.1])
        values = (
            session["start_dt"][:10],
            book_titles.get(session["book_id"], "알 수 없는 책"),
            f'{_integer(session["minutes"])}분',
            session["pages_read"] or "-",
            "타이머" if session["source"] == "timer" else "수동",
        )
        for column, value in zip(row, values, strict=False):
            with column:
                st.write(value)
        with row[5]:
            st.button(
                "삭제",
                key=f"timer_delete_session_{session_id}",
                on_click=_delete_session,
                args=(session_id,),
                use_container_width=True,
            )


def _render_active_controls(
    book: dict[str, str],
    active_timer: dict[str, Any],
    saved_today_seconds: int,
    daily_goal_minutes: int,
) -> None:
    """활성 타이머의 종료 입력과 저장·취소 동작을 표시합니다."""
    book_id = book["book_id"]
    started_at = active_timer["started_at"]
    start_page = active_timer["start_page"]
    stop_pending = st.session_state.get(STOP_PENDING_KEY, False)
    stop_at = (
        _parse_datetime(st.session_state.get(STOP_END_KEY, ""))
        if stop_pending
        else None
    )
    _render_timer_clock(
        started_at,
        saved_today_seconds,
        daily_goal_minutes,
        stop_at,
    )

    if not stop_pending:
        stop_column, cancel_column = st.columns(2)
        with stop_column:
            if st.button(
                "종료",
                key="timer_stop_button",
                type="primary",
                use_container_width=True,
            ):
                _stop_timer(book, started_at)
                st.rerun()
        with cancel_column:
            if st.button(
                "취소 (저장 없이 폐기)",
                key="timer_cancel_button",
                use_container_width=True,
            ):
                _cancel_timer()
        return

    st.caption(f"기록할 시간: {st.session_state[STOP_MINUTES_KEY]}분")
    total_pages = max(0, _integer(book.get("total_pages")))
    page_key = f"timer_end_page_{book_id}"
    current_page = st.number_input(
        "지금 읽은 곳까지의 현재 페이지",
        min_value=0,
        max_value=total_pages if total_pages else None,
        step=1,
        key=page_key,
    )
    complete_key = f"timer_complete_{book_id}"
    if total_pages > 0 and current_page >= total_pages:
        st.checkbox("완독 처리", key=complete_key)

    save_column, cancel_column = st.columns(2)
    with save_column:
        if st.button(
            "세션 저장",
            key="timer_save_session",
            type="primary",
            use_container_width=True,
        ):
            _save_timer_session(book, started_at, start_page)
    with cancel_column:
        if st.button(
            "취소 (저장 없이 폐기)",
            key="timer_cancel_pending",
            use_container_width=True,
        ):
            _cancel_timer()


def _render_timer_panel(
    books,
    active_timer: dict[str, Any] | None,
    saved_today_seconds: int,
    daily_goal_minutes: int,
) -> None:
    """중앙 정렬 타이머 카드와 시작/종료 동작을 표시합니다."""
    reading_books = books.loc[books["status"] == "읽는 중"]
    book_by_id = {row["book_id"]: row.to_dict() for _, row in books.iterrows()}
    reading_ids = reading_books["book_id"].tolist()

    with st.container(border=True):
        st.subheader("독서 타이머")
        if active_timer and active_timer.get("invalid"):
            st.error("진행 중 타이머 설정을 읽을 수 없어요.")
            if st.button("타이머 취소", key="timer_cancel_invalid"):
                _cancel_timer()
            return

        if active_timer:
            active_book = book_by_id.get(active_timer["book_id"])
            if active_book is None:
                st.error("타이머에 연결된 책을 찾을 수 없어요.")
                if st.button("타이머 취소", key="timer_cancel_missing_book"):
                    _cancel_timer()
                return
            if active_timer["book_id"] in reading_ids:
                labels = {
                    row["book_id"]: f'{row["title"]} · {row["author"]}'
                    for _, row in reading_books.iterrows()
                }
                select_key = "timer_selected_book"
                st.session_state[select_key] = active_timer["book_id"]
                st.selectbox(
                    "읽는 중인 책",
                    reading_ids,
                    format_func=lambda book_id: labels[book_id],
                    key=select_key,
                    disabled=True,
                )
            else:
                st.write(f'현재 타이머 책: {active_book["title"]}')
                st.caption("다른 책을 시작하기 전에 진행 중인 타이머를 종료하거나 취소해 주세요.")
            _render_active_controls(
                active_book,
                active_timer,
                saved_today_seconds,
                daily_goal_minutes,
            )
            return

        if reading_books.empty:
            empty_state("읽는 중인 책이 없어요.")
            now = datetime.now()
            _render_clock(now, saved_today_seconds, daily_goal_minutes, now)
            return

        labels = {
            row["book_id"]: f'{row["title"]} · {row["author"]}'
            for _, row in reading_books.iterrows()
        }
        select_key = "timer_selected_book"
        if st.session_state.get(select_key) not in labels:
            st.session_state[select_key] = reading_ids[0]
        selected_book_id = st.selectbox(
            "읽는 중인 책",
            reading_ids,
            format_func=lambda book_id: labels[book_id],
            key=select_key,
        )
        now = datetime.now()
        _render_clock(now, saved_today_seconds, daily_goal_minutes, now)
        if st.button(
            "시작",
            key="timer_start_button",
            type="primary",
            use_container_width=True,
        ):
            selected_book = book_by_id[selected_book_id]
            if _begin_timer(selected_book):
                _queue_toast("독서 타이머를 시작했어요.")
                st.rerun()
            st.error("이미 다른 책의 타이머가 진행 중이에요.")


def _render_today_and_history(books, sessions, active_timer, daily_goal_minutes) -> None:
    """오늘 누적 시간을 KPI로 표시하고 최근 세션을 렌더링합니다."""
    today = date.today()
    saved_today_seconds = _today_session_seconds(sessions, today)
    if active_timer and not active_timer.get("invalid"):
        if active_timer["started_at"].date() == today:
            saved_today_seconds += max(
                0, int((datetime.now() - active_timer["started_at"]).total_seconds())
            )
    minutes = max(0, round(saved_today_seconds / 60))
    hours, remainder = divmod(minutes, 60)
    total_label = f"{hours}시간 {remainder}분" if hours else f"{remainder}분"
    kpi_card(
        "오늘 누적 독서 시간",
        total_label,
        f"하루 목표 {daily_goal_minutes}분",
    )
    _render_recent_sessions(sessions, books)


def render() -> None:
    """진행 타이머, 수동 기록, 오늘 누적과 최근 세션을 표시합니다."""
    page_header("타이머", "독서 시간을 기록해요")
    _show_pending_toast()

    settings = _settings_map()
    daily_goal = _daily_goal_from_settings(settings)
    if DAILY_GOAL_KEY not in st.session_state:
        st.session_state[DAILY_GOAL_KEY] = daily_goal
    st.number_input(
        "하루 독서 목표 (분)",
        min_value=1,
        step=5,
        key=DAILY_GOAL_KEY,
        on_change=_save_daily_goal,
    )
    daily_goal = max(1, _integer(st.session_state[DAILY_GOAL_KEY], 30))

    active_timer = _active_timer(settings)
    books = data_store.read_table("books")
    sessions = data_store.read_table("sessions")
    saved_today_seconds = _today_session_seconds(sessions, date.today())

    _render_timer_panel(
        books,
        active_timer,
        saved_today_seconds,
        daily_goal,
    )
    _render_manual_entry(books)
    _render_today_and_history(
        books,
        sessions,
        active_timer,
        daily_goal,
    )
