"""책장 화면과 책별 상태 동작을 제공합니다."""

from datetime import date

import streamlit as st

import data_store
from book_dialogs import open_edit_book_dialog
from components import book_card, book_spine, empty_state, page_header, section_title
from theme import GENRES, GENRE_TAGS

STATUS_OPTIONS = ("위시", "읽는 중", "완독")
ALL_TAGS = tuple(tag for genre in GENRES for tag in GENRE_TAGS[genre])


def _integer(value: object, default: int = 0) -> int:
    """CSV의 숫자 값을 안전하게 정수로 변환합니다."""
    try:
        return int(float(value))
    except (TypeError, ValueError, OverflowError):
        return default


def _sync_selected_status(reverse_options: dict[str, str]) -> None:
    """상태 선택 위젯의 라벨을 현재 선택 상태로 동기화합니다."""
    selected = st.session_state.get("shelf_status_control")
    if selected in reverse_options:
        st.session_state["shelf_selected_status"] = reverse_options[selected]


def _filter_books(books):
    """제목·장르·태그·상태 검색 조건에 맞는 책만 반환합니다."""
    title_query = st.text_input("책 제목 검색", key="shelf_title_search").strip()
    genre_filter, tag_filter, status_filter = st.columns(3)
    with genre_filter:
        selected_genre = st.selectbox(
            "장르",
            ("전체", *GENRES),
            key="shelf_genre_filter",
        )
    with tag_filter:
        selected_tag = st.selectbox(
            "태그",
            ("전체", *ALL_TAGS),
            key="shelf_tag_filter",
        )
    with status_filter:
        selected_status = st.selectbox(
            "상태",
            ("전체", *STATUS_OPTIONS),
            key="shelf_status_filter",
        )

    filtered = books.copy()
    if title_query:
        filtered = filtered.loc[
            filtered["title"].astype(str).str.contains(
                title_query, case=False, regex=False, na=False
            )
        ]
    if selected_genre != "전체":
        filtered = filtered.loc[filtered["genre"] == selected_genre]
    if selected_tag != "전체":
        filtered = filtered.loc[
            filtered["tags"]
            .astype(str)
            .map(lambda tags: selected_tag in (tag.strip() for tag in tags.split(";")))
        ]
    if selected_status != "전체":
        filtered = filtered.loc[filtered["status"] == selected_status]
    return filtered


def _start_reading(book: dict[str, str]) -> None:
    """위시 책을 읽는 중으로 바꾸고 시작일을 오늘로 기록합니다."""
    if _integer(book.get("total_pages")) < 1:
        st.warning("읽기를 시작하려면 책 수정에서 총 페이지를 1 이상 입력해 주세요.")
        return
    data_store.update_row(
        "books",
        "book_id",
        book["book_id"],
        {
            "status": "읽는 중",
            "start_date": date.today().strftime("%Y-%m-%d"),
            "finish_date": "",
        },
    )
    st.toast("읽기를 시작했어요.")
    st.rerun()


def _save_current_page(book_id: str, current_page: int) -> None:
    """책의 현재 페이지를 저장하고 완료 알림을 표시합니다."""
    data_store.update_row(
        "books", "book_id", book_id, {"current_page": int(current_page)}
    )
    st.toast("현재 페이지를 저장했어요.")
    st.rerun()


def _finish_reading(book_id: str, total_pages: int, finish_date: date) -> None:
    """책을 완독 상태로 바꾸고 완독일과 마지막 페이지를 기록합니다."""
    data_store.update_row(
        "books",
        "book_id",
        book_id,
        {
            "status": "완독",
            "current_page": total_pages,
            "finish_date": finish_date.strftime("%Y-%m-%d"),
        },
    )
    st.toast("완독을 축하해요! 한 권의 기록이 더해졌어요.")
    st.rerun()


@st.dialog("책 상세", width="large")
def _show_book_detail(book: dict[str, str], rating: str | None) -> None:
    """선택한 책의 표지와 기록 정보를 팝업으로 표시합니다."""
    detail_column, info_column = st.columns([0.65, 0.35])
    with detail_column:
        book_card(book, rating)
    with info_column:
        st.subheader(book["title"])
        st.caption(f"저자 · {book['author'] or '미등록'}")
        st.caption(f"장르 · {book['genre'] or '미등록'}")
        st.caption(f"태그 · {book['tags'].replace(';', ', ') or '없음'}")
        st.caption(f"상태 · {book['status'] or '미등록'}")
        if book["start_date"]:
            st.caption(f"시작일 · {book['start_date']}")
        if book["finish_date"]:
            st.caption(f"완독일 · {book['finish_date']}")
    if st.button("닫기", key=f"shelf_detail_close_{book['book_id']}"):
        st.rerun()


def _render_all_bookshelf(books, ratings: dict[str, str]) -> None:
    """모든 상태의 책등을 공간이 찰 때만 줄바꿈하여 표시하고 상세 팝업을 엽니다."""
    section_title("전체 책장")

    st.markdown(
        """
        <style>
        div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .shelf-flow-anchor) {
            display: flex !important;
            flex-direction: row !important;
            flex-wrap: wrap !important;
            align-items: flex-end !important;
            align-content: flex-start !important;
            justify-content: flex-start !important;
            column-gap: 4px !important;
            row-gap: 28px !important;
            width: 100% !important;
        }
        div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .shelf-flow-anchor)
            > div[data-testid="stElementContainer"] {
            width: auto !important;
            min-width: 0 !important;
            flex: 0 0 auto !important;
            margin: 0 !important;
        }
        div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .shelf-flow-anchor)
            > div[data-testid="stElementContainer"]:has(.shelf-flow-anchor) {
            display: none !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    rows = [row.to_dict() for _, row in books.iterrows()]
    selected_book = None
    with st.container(key="book_spine_shelf"):
        with st.container(key="shelf_flow_container"):
            st.markdown('<span class="shelf-flow-anchor"></span>', unsafe_allow_html=True)
            for index, book in enumerate(rows):
                if book_spine(book, key=f"shelf_spine_{index}"):
                    selected_book = book
        st.markdown('<div class="booklog-spine-shelf"></div>', unsafe_allow_html=True)

    if selected_book is not None:
        _show_book_detail(
            selected_book,
            ratings.get(selected_book["book_id"]),
        )


def _render_book_actions(book: dict[str, str]) -> None:
    """상태별 조작과 공통 수정/삭제 메뉴를 책 카드 아래에 표시합니다."""
    book_id = book["book_id"]
    status = book.get("status", "")
    total_pages = max(0, _integer(book.get("total_pages")))

    if status == "위시":
        if st.button(
            "읽기 시작",
            key=f"book_start_{book_id}",
            use_container_width=True,
        ):
            _start_reading(book)
    elif status == "읽는 중":
        current_key = f"book_current_page_{book_id}"
        current_page = min(max(0, _integer(book.get("current_page"))), total_pages)
        if st.session_state.get(current_key, current_page) > total_pages:
            st.session_state[current_key] = total_pages
        if st.session_state.get(current_key) is None:
            st.session_state[current_key] = current_page
        page_column, save_column = st.columns([0.62, 0.38])
        with page_column:
            page_value = st.number_input(
                "현재 페이지",
                min_value=0,
                max_value=total_pages,
                step=1,
                key=current_key,
                label_visibility="collapsed",
            )
        with save_column:
            if st.button(
                "페이지 저장",
                key=f"book_save_page_{book_id}",
                use_container_width=True,
            ):
                _save_current_page(book_id, page_value)

        prompt_key = f"book_finish_prompt_{book_id}"
        finish_date_key = f"book_finish_date_{book_id}"
        try:
            start_date = date.fromisoformat(book.get("start_date", ""))
        except ValueError:
            start_date = None
        earliest_finish = (
            start_date if start_date is not None and start_date <= date.today() else None
        )
        if st.button(
            "완독 처리",
            key=f"book_finish_{book_id}",
            use_container_width=True,
        ):
            st.session_state[prompt_key] = True
            st.session_state[finish_date_key] = date.today()
        if st.session_state.get(prompt_key, False):
            finish_date = st.date_input(
                "완독일 확인",
                max_value=date.today(),
                min_value=earliest_finish,
                key=finish_date_key,
            )
            confirm_column, cancel_column = st.columns(2)
            with confirm_column:
                if st.button(
                    "완독 저장",
                    key=f"book_confirm_finish_{book_id}",
                    type="primary",
                    use_container_width=True,
                ):
                    if finish_date <= date.today() and (
                        start_date is None or finish_date >= start_date
                    ):
                        _finish_reading(book_id, total_pages, finish_date)
                    else:
                        st.error("완독일은 시작일 이상, 오늘 이하로 입력해 주세요.")
            with cancel_column:
                if st.button(
                    "취소",
                    key=f"book_cancel_finish_{book_id}",
                    use_container_width=True,
                ):
                    st.session_state[prompt_key] = False
                    st.rerun()

    popover = getattr(st, "popover", None)
    if popover is not None:
        actions = popover("⋯", key=f"book_actions_{book_id}")
    else:
        actions = st.expander("⋯", key=f"book_actions_{book_id}")
    with actions:
        if st.button("수정", key=f"book_edit_{book_id}", use_container_width=True):
            open_edit_book_dialog(book_id)
        confirmed = st.checkbox(
            "삭제 확인", key=f"book_delete_confirm_{book_id}"
        )
        if st.button(
            "삭제",
            key=f"book_delete_{book_id}",
            disabled=not confirmed,
            use_container_width=True,
        ):
            data_store.delete_book_cascade(book_id)
            st.toast("책과 관련 기록을 삭제했어요.")
            st.rerun()


def render() -> None:
    """상태별 책 목록, 카드, 편집 및 삭제 기능을 표시합니다."""
    page_header("책장", "읽고 싶은 책과 읽는 중인 책을 모아보세요")
    books = data_store.read_table("books")
    if books.empty:
        empty_state("아직 책이 없어요. ＋ 책 추가로 시작해 보세요.")
        return

    books = _filter_books(books)
    if books.empty:
        empty_state("검색 조건에 맞는 책이 없어요.")
        return

    ratings = data_store.read_table("ratings")
    rating_by_book = dict(zip(ratings["book_id"], ratings["rating"], strict=True))
    _render_all_bookshelf(books, rating_by_book)

    counts = {
        status: int((books["status"] == status).sum()) for status in STATUS_OPTIONS
    }
    labels = {status: f"{status} ({counts[status]})" for status in STATUS_OPTIONS}
    reverse_labels = {label: status for status, label in labels.items()}
    selected_status = st.session_state.get("shelf_selected_status", "위시")
    if selected_status not in STATUS_OPTIONS:
        selected_status = "위시"
    st.session_state["shelf_selected_status"] = selected_status
    control_key = "shelf_status_control"
    st.session_state[control_key] = labels[selected_status]
    if hasattr(st, "segmented_control"):
        st.segmented_control(
            "책 상태",
            list(labels.values()),
            key=control_key,
            on_change=_sync_selected_status,
            args=(reverse_labels,),
        )
    else:
        st.radio(
            "책 상태",
            list(labels.values()),
            key=control_key,
            horizontal=True,
            on_change=_sync_selected_status,
            args=(reverse_labels,),
        )
    selected_status = reverse_labels.get(
        st.session_state.get(control_key, labels[selected_status]), selected_status
    )

    selected_books = books.loc[books["status"] == selected_status].copy()
    if selected_status == "읽는 중":
        selected_books = selected_books.sort_values(
            "start_date", ascending=False, kind="stable"
        )
    elif selected_status == "완독":
        selected_books = selected_books.sort_values(
            "finish_date", ascending=False, kind="stable"
        )
    if selected_books.empty:
        empty_state("이 상태의 책이 아직 없어요.")
        return

    rows = [row.to_dict() for _, row in selected_books.iterrows()]
    for offset in range(0, len(rows), 4):
        columns = st.columns(4)
        for column, book in zip(columns, rows[offset : offset + 4]):
            with column:
                book_card(book, rating_by_book.get(book["book_id"]))
                _render_book_actions(book)
                