"""책별 별점·한줄평·인용과 인용 모아보기를 제공합니다."""

from __future__ import annotations

from datetime import datetime
from html import escape
from inspect import signature

import streamlit as st

import data_store
from components import book_card, empty_state, page_header, quote_card, star_display
from theme import GENRES


def _feedback_supports_default() -> bool:
    """별점 피드백 위젯이 초기 선택값을 지원하는지 반환합니다."""
    feedback = getattr(st, "feedback", None)
    if feedback is None:
        return False
    try:
        return "default" in signature(feedback).parameters
    except (TypeError, ValueError):
        return False


def _as_rating(value: object) -> int | None:
    """저장된 평점을 1~5 정수로 변환하고 잘못된 값은 None으로 반환합니다."""
    try:
        rating = int(float(value))
    except (TypeError, ValueError, OverflowError):
        return None
    return rating if 1 <= rating <= 5 else None


def _queue_toast(message: str) -> None:
    """다음 화면 렌더링에서 표시할 알림을 세션 상태에 저장합니다."""
    st.session_state["review_pending_toast"] = message


def _save_rating(book_id: str, widget_key: str, uses_feedback: bool) -> None:
    """현재 선택된 별점을 ratings 테이블에 저장합니다."""
    selected = st.session_state.get(widget_key)
    if selected is None:
        return
    if uses_feedback:
        rating = int(selected) + 1
    else:
        rating = int(str(selected).replace("★", ""))
    rated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data_store.upsert_row(
        "ratings",
        "book_id",
        {"book_id": book_id, "rating": rating, "rated_at": rated_at},
    )
    _queue_toast("별점을 저장했어요.")


def _save_review(book_id: str, widget_key: str) -> None:
    """현재 한줄평을 reviews 테이블에 저장하고 입력값을 비웁니다."""
    one_line = st.session_state.get(widget_key, "").strip()
    if not one_line:
        return
    updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data_store.upsert_row(
        "reviews",
        "book_id",
        {"book_id": book_id, "one_line": one_line, "updated_at": updated_at},
    )
    st.session_state[widget_key] = ""
    _queue_toast("한줄평을 저장했어요.")


def _delete_review(book_id: str, widget_key: str) -> None:
    """책의 한줄평을 reviews 테이블에서 삭제하고 입력값을 비웁니다."""
    data_store.delete_rows("reviews", "book_id", book_id)
    st.session_state[widget_key] = ""
    _queue_toast("한줄평을 삭제했어요.")


def _add_quote(
    book_id: str, text_key: str, page_key: str
) -> None:
    """인용문을 quotes 테이블에 추가하고 입력값을 비웁니다."""
    text = st.session_state.get(text_key, "").strip()
    if not text:
        return
    page_value = st.session_state.get(page_key)
    data_store.add_row(
        "quotes",
        {
            "quote_id": data_store.new_id(),
            "book_id": book_id,
            "text": text,
            "page": int(page_value) if page_value is not None else "",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        },
    )
    st.session_state[text_key] = ""
    st.session_state[page_key] = None
    _queue_toast("인용을 추가했어요.")


def _delete_quote(quote_id: str) -> None:
    """quote_id로 인용 하나를 삭제합니다."""
    data_store.delete_rows("quotes", "quote_id", quote_id)
    _queue_toast("인용을 삭제했어요.")


def _render_rating_section(book_id: str, existing_rating: int | None) -> None:
    """별점 카드와 저장 버튼을 표시합니다."""
    with st.container(border=True):
        st.subheader("별점")
        key = f"review_rating_{book_id}"
        feedback_supports_default = _feedback_supports_default()
        if feedback_supports_default:
            selected = st.feedback(
                "stars",
                default=existing_rating - 1 if existing_rating is not None else None,
                key=key,
            )
        else:
            options = [f"★{rating}" for rating in range(1, 6)]
            selected = st.radio(
                "별점",
                options,
                index=existing_rating - 1 if existing_rating is not None else None,
                horizontal=True,
                key=key,
                label_visibility="collapsed",
            )
        st.button(
            "별점 저장",
            key=f"review_save_rating_{book_id}",
            disabled=selected is None,
            on_click=_save_rating,
            args=(book_id, key, feedback_supports_default),
        )


def _render_review_section(
    book_id: str,
    saved_review: str,
    review_exists: bool,
) -> None:
    """한줄평 카드와 저장·삭제 버튼을 표시합니다."""
    key = f"review_one_line_{book_id}"
    if key not in st.session_state:
        st.session_state[key] = saved_review
    with st.container(border=True):
        st.subheader("한줄평")
        st.text_input("한줄평 (최대 100자)", max_chars=100, key=key)
        save_column, delete_column = st.columns(2)
        with save_column:
            st.button(
                "한줄평 저장",
                key=f"review_save_one_line_{book_id}",
                disabled=not st.session_state.get(key, "").strip(),
                on_click=_save_review,
                args=(book_id, key),
                use_container_width=True,
            )
        with delete_column:
            st.button(
                "한줄평 삭제",
                key=f"review_delete_one_line_{book_id}",
                disabled=not review_exists,
                on_click=_delete_review,
                args=(book_id, key),
                use_container_width=True,
            )


def _render_quote_section(book_id: str, book_quotes) -> None:
    """인용 입력과 해당 책의 저장된 인용 목록을 표시합니다."""
    text_key = f"review_quote_text_{book_id}"
    page_key = f"review_quote_page_{book_id}"
    if text_key not in st.session_state:
        st.session_state[text_key] = ""
    if page_key not in st.session_state:
        st.session_state[page_key] = None
    with st.container(border=True):
        st.subheader("인상 깊은 문장")
        st.text_area("문장", key=text_key, height=100, label_visibility="collapsed")
        page_column, add_column = st.columns([0.4, 0.6])
        with page_column:
            st.number_input(
                "페이지 (선택)",
                min_value=1,
                value=None,
                step=1,
                key=page_key,
            )
        with add_column:
            st.button(
                "추가",
                key=f"review_add_quote_{book_id}",
                disabled=not st.session_state.get(text_key, "").strip(),
                on_click=_add_quote,
                args=(book_id, text_key, page_key),
                use_container_width=True,
            )

        if book_quotes.empty:
            st.caption("아직 저장한 인용이 없어요.")
            return
        ordered_quotes = book_quotes.sort_values(
            "created_at", ascending=False, kind="stable"
        )
        for _, quote in ordered_quotes.iterrows():
            quote_column, delete_column = st.columns([0.85, 0.15])
            with quote_column:
                page = quote["page"] or None
                quote_card(quote["text"], quote["book_title"], page)
            with delete_column:
                st.button(
                    "삭제",
                    key=f"review_delete_book_quote_{quote['quote_id']}",
                    on_click=_delete_quote,
                    args=(quote["quote_id"],),
                    use_container_width=True,
                )


def _render_book_reviews() -> None:
    """완독 책을 선택해 세 종류의 독서 기록을 관리합니다."""
    books = data_store.read_table("books")
    completed = books.loc[books["status"] == "완독"]
    if completed.empty:
        empty_state("완독한 책이 아직 없어요.")
        return

    book_by_id = {
        row["book_id"]: row.to_dict() for _, row in completed.iterrows()
    }

    def format_book(book_id: str) -> str:
        """selectbox에 제목과 저자를 함께 표시합니다."""
        book = book_by_id[book_id]
        return f"{book['title']} · {book['author']}"

    book_id = st.selectbox(
        "완독한 책",
        list(book_by_id),
        format_func=format_book,
        key="review_selected_book",
    )
    book = book_by_id[book_id]

    ratings = data_store.read_table("ratings")
    rating_rows = ratings.loc[ratings["book_id"] == book_id]
    existing_rating = (
        _as_rating(rating_rows.iloc[-1]["rating"]) if not rating_rows.empty else None
    )
    reviews = data_store.read_table("reviews")
    review_rows = reviews.loc[reviews["book_id"] == book_id]
    saved_review = str(review_rows.iloc[-1]["one_line"]) if not review_rows.empty else ""
    quotes = data_store.read_table("quotes")
    book_quotes = quotes.loc[quotes["book_id"] == book_id].copy()
    book_quotes["book_title"] = book["title"]

    with st.container(border=True):
        rating_column, review_column = st.columns([0.3, 0.7])
        with rating_column:
            st.caption("현재 별점")
            if existing_rating is not None:
                star_display(existing_rating)
            else:
                st.caption("아직 별점이 없어요.")
        with review_column:
            st.caption("현재 한줄평")
            if saved_review:
                st.markdown(
                    f"<div>{escape(saved_review, quote=True)}</div>",
                    unsafe_allow_html=True,
                )
            else:
                st.caption("아직 한줄평이 없어요.")

    cover_column, records_column = st.columns([0.32, 0.68])
    with cover_column:
        book_card(book, existing_rating)
    with records_column:
        _render_rating_section(book_id, existing_rating)
        _render_review_section(book_id, saved_review, not review_rows.empty)
        _render_quote_section(book_id, book_quotes)


def _render_all_quotes() -> None:
    """저장된 모든 인용을 장르와 책 제목으로 필터링해 표시합니다."""
    quotes = data_store.read_table("quotes")
    books = data_store.read_table("books")
    if quotes.empty:
        empty_state("아직 저장한 인용이 없어요.")
        return

    book_lookup = books.set_index("book_id")[["title", "genre"]].to_dict("index")
    quotes = quotes.copy()
    quotes["book_title"] = quotes["book_id"].map(
        lambda book_id: book_lookup.get(book_id, {}).get("title", "")
    )
    quotes["book_genre"] = quotes["book_id"].map(
        lambda book_id: book_lookup.get(book_id, {}).get("genre", "")
    )
    quotes = quotes.loc[quotes["book_title"] != ""].copy()

    genre_column, search_column = st.columns([0.35, 0.65])
    with genre_column:
        genre_filter = st.selectbox(
            "장르 필터",
            ("전체", *GENRES),
            key="quotes_genre_filter",
        )
    with search_column:
        title_search = st.text_input(
            "책 제목 검색",
            key="quotes_title_search",
        ).strip()

    if genre_filter != "전체":
        quotes = quotes.loc[quotes["book_genre"] == genre_filter]
    if title_search:
        quotes = quotes.loc[
            quotes["book_title"].str.contains(title_search, case=False, regex=False)
        ]
    if quotes.empty:
        empty_state("조건에 맞는 인용이 없어요.")
        return

    quotes = quotes.sort_values("created_at", ascending=False, kind="stable")
    for _, quote in quotes.iterrows():
        quote_column, delete_column = st.columns([0.85, 0.15])
        with quote_column:
            page = quote["page"] or None
            quote_card(quote["text"], quote["book_title"], page)
        with delete_column:
            st.button(
                "삭제",
                key=f"review_delete_all_quote_{quote['quote_id']}",
                on_click=_delete_quote,
                args=(quote["quote_id"],),
                use_container_width=True,
            )


def render() -> None:
    """책별 리뷰와 인용 모아보기 탭을 표시합니다."""
    page_header("리뷰", "책에 대한 생각과 오래 간직하고 싶은 문장")
    pending_toast = st.session_state.pop("review_pending_toast", None)
    if pending_toast:
        st.toast(pending_toast)

    book_reviews_tab, all_quotes_tab = st.tabs(["책별 리뷰", "인용 모아보기"])
    with book_reviews_tab:
        _render_book_reviews()
    with all_quotes_tab:
        _render_all_quotes()
