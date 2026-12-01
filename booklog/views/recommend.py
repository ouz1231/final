"""사용자의 독서 취향을 바탕으로 로컬 후보 도서를 추천합니다."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

import data_store
from components import empty_state, genre_cover, page_header, section_title, tag_chip
from theme import GENRES, GENRE_TAGS

CANDIDATE_COLUMNS = ("title", "author", "genre", "tags")
CANDIDATE_EXAMPLE = """title,author,genre,tags
달빛 정원,김하늘,소설,성장;잔잔함
마음의 온도,이서윤,시&에세이,위로;일상
작은 습관의 힘,박도현,자기계발,습관;시간관리"""
MIN_RATED_BOOKS = 3


def _normalize_title(value: object) -> str:
    """제목의 모든 공백과 대소문자를 무시한 비교용 문자열을 반환합니다."""
    return "".join(str(value).split()).casefold()


def _valid_tags(value: object, genre: str) -> list[str]:
    """장르 태그 목록에 포함된 태그만 순서대로 중복 없이 반환합니다."""
    allowed = set(GENRE_TAGS[genre])
    tags: list[str] = []
    for raw_tag in str(value).split(";"):
        tag = raw_tag.strip()
        if tag in allowed and tag not in tags:
            tags.append(tag)
    return tags


def _candidate_format_message(message: str) -> None:
    """후보 CSV에 필요한 열과 예시 행을 안내합니다."""
    st.warning(message)
    st.caption("필요한 열 순서와 입력 예시:")
    st.code(CANDIDATE_EXAMPLE, language="csv")


def _load_candidates() -> pd.DataFrame | None:
    """후보 CSV를 읽고 파일 존재 여부와 헤더 형식을 검증합니다."""
    candidate_path = data_store.DATA_DIR / "candidates.csv"
    if not candidate_path.is_file():
        _candidate_format_message(
            "data/candidates.csv 파일이 없어요. 아래 형식으로 직접 만들어 주세요."
        )
        return None

    try:
        candidates = data_store.read_table("candidates")
    except (
        FileNotFoundError,
        UnicodeDecodeError,
        pd.errors.EmptyDataError,
        pd.errors.ParserError,
    ):
        _candidate_format_message(
            "data/candidates.csv를 읽을 수 없어요. UTF-8-SIG CSV 형식을 확인해 주세요."
        )
        return None

    if tuple(candidates.columns) != CANDIDATE_COLUMNS:
        _candidate_format_message(
            "data/candidates.csv의 헤더가 올바르지 않아요. "
            "열 이름과 순서를 아래 예시와 맞춰 주세요."
        )
        return None
    return candidates


def _preference_scores(
    books: pd.DataFrame,
    ratings: pd.DataFrame,
    genre: str,
) -> tuple[int, dict[str, int]]:
    """장르 안에서 별점 4점 이상인 책 수와 태그별 가중 점수를 계산합니다."""
    rated_books = ratings.merge(
        books[["book_id", "genre", "tags"]],
        on="book_id",
        how="inner",
    )
    rated_books = rated_books.loc[rated_books["genre"] == genre]
    scores = {tag: 0 for tag in GENRE_TAGS[genre]}
    qualifying_count = 0

    for _, book in rated_books.iterrows():
        try:
            rating = int(float(book["rating"]))
        except (TypeError, ValueError, OverflowError):
            continue
        if rating < 4:
            continue
        qualifying_count += 1
        weight = 2 if rating == 5 else 1
        for tag in _valid_tags(book["tags"], genre):
            scores[tag] += weight
    return qualifying_count, scores


def _ranked_preferences(scores: dict[str, int], genre: str) -> list[tuple[str, int]]:
    """태그 점수를 내림차순으로 정렬하고 동점은 기준 태그 순으로 정렬합니다."""
    tag_order = {tag: index for index, tag in enumerate(GENRE_TAGS[genre])}
    return sorted(scores.items(), key=lambda item: (-item[1], tag_order[item[0]]))


def _rank_candidates(
    candidates: pd.DataFrame,
    books: pd.DataFrame,
    genre: str,
    scores: dict[str, int],
) -> list[dict[str, object]]:
    """기존 책을 제외하고 취향 일치율 기준 상위 후보를 반환합니다."""
    existing_titles = {
        _normalize_title(title) for title in books["title"] if str(title).strip()
    }
    ranked_scores = _ranked_preferences(scores, genre)
    recommendations: list[dict[str, object]] = []

    for index, candidate in candidates.iterrows():
        title = str(candidate["title"]).strip()
        if (
            candidate["genre"] != genre
            or not title
            or _normalize_title(title) in existing_titles
        ):
            continue

        tags = _valid_tags(candidate["tags"], genre)
        if not tags:
            continue
        matched_tags = [
            tag for tag in tags if scores.get(tag, 0) > 0
        ]
        if not matched_tags:
            continue

        original_score = sum(scores.get(tag, 0) for tag in tags)
        denominator = sum(score for _, score in ranked_scores[: len(tags)])
        if denominator <= 0:
            continue
        match_percent = min(100, round(original_score / denominator * 100))
        tag_order = {tag: position for position, tag in enumerate(GENRE_TAGS[genre])}
        matched_tags.sort(key=lambda tag: (-scores[tag], tag_order[tag]))
        recommendations.append(
            {
                "candidate_index": index,
                "title": title,
                "author": str(candidate["author"]).strip(),
                "genre": genre,
                "tags": tags,
                "matched_tags": matched_tags,
                "original_score": original_score,
                "match_percent": match_percent,
            }
        )

    recommendations.sort(
        key=lambda item: (
            -int(item["match_percent"]),
            -int(item["original_score"]),
            int(item["candidate_index"]),
        )
    )
    return recommendations[:5]


def _add_to_wishlist(candidate: dict[str, object]) -> None:
    """추천 후보를 위시 상태의 책으로 저장합니다."""
    data_store.add_row(
        "books",
        {
            "book_id": data_store.new_id(),
            "title": candidate["title"],
            "author": candidate["author"],
            "genre": candidate["genre"],
            "tags": ";".join(candidate["tags"]),
            "total_pages": 0,
            "current_page": 0,
            "status": "위시",
            "start_date": "",
            "finish_date": "",
            "cover_path": "",
        },
    )
    st.toast("위시리스트에 추가했어요.")


def _render_recommendation_card(
    candidate: dict[str, object],
    genre: str,
    display_index: int,
) -> None:
    """표지·일치 태그·추천 이유와 위시 추가 버튼을 표시합니다."""
    title = str(candidate["title"])
    author = str(candidate["author"])
    tags = candidate["tags"]
    matched_tags = candidate["matched_tags"]
    match_percent = int(candidate["match_percent"])

    with st.container(border=True):
        st.markdown(
            genre_cover(title, author, genre),
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<div class="booklog-recommend-title">{html.escape(title)}</div>'
            f'<div class="booklog-recommend-author">'
            f"{html.escape(author)}</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<span class="booklog-match-badge">'
            f"{match_percent:02d}% MATCH</span>",
            unsafe_allow_html=True,
        )
        for tag in tags:
            tag_chip(str(tag), highlight=tag in matched_tags)

        reason_tags = ", ".join(f"`{tag}`" for tag in matched_tags)
        reason = (
            f"높게 평가한 책들의 공통 태그인 {reason_tags}가 포함되어 있어요."
        )
        st.markdown(
            '<div class="booklog-recommend-reason">이 책을 추천하는 이유<br>'
            f"{html.escape(reason)}</div>",
            unsafe_allow_html=True,
        )
        st.button(
            "위시리스트에 추가",
            key=f"recommend_wishlist_{genre}_{display_index}",
            use_container_width=True,
            on_click=_add_to_wishlist,
            args=(candidate,),
        )


def _render_genre_tab(
    genre: str,
    candidates: pd.DataFrame,
    books: pd.DataFrame,
    ratings: pd.DataFrame,
) -> None:
    """장르별로 독립된 취향 태그와 후보 추천을 렌더링합니다."""
    qualifying_count, scores = _preference_scores(books, ratings, genre)
    if qualifying_count < MIN_RATED_BOOKS:
        empty_state(
            f"이 장르에서 별점 4점 이상 책이 "
            f"{MIN_RATED_BOOKS - qualifying_count}권 더 필요해요."
        )
        return

    ranked_preferences = [
        (tag, score)
        for tag, score in _ranked_preferences(scores, genre)
        if score > 0
    ]
    section_title("내 취향 태그")
    if ranked_preferences:
        preference_columns = st.columns(min(5, len(ranked_preferences)))
        for column, (tag, score) in zip(
            preference_columns,
            ranked_preferences[:5],
            strict=True,
        ):
            with column:
                tag_chip(tag, highlight=True)
                st.caption(f"점수 {score}")
    else:
        st.info("별점 4점 이상 책에 태그를 등록하면 취향을 분석할 수 있어요.")
        return

    recommendations = _rank_candidates(candidates, books, genre, scores)
    section_title("추천 도서")
    if not recommendations:
        empty_state("내 취향 태그와 겹치는 후보가 없어요.")
        return

    for start in range(0, len(recommendations), 5):
        card_columns = st.columns(5)
        batch = recommendations[start : start + 5]
        for column, candidate in zip(card_columns, batch, strict=False):
            with column:
                _render_recommendation_card(
                    candidate,
                    genre,
                    int(candidate["candidate_index"]),
                )


def render() -> None:
    """장르별 취향을 계산하고 로컬 후보에서 추천 도서를 표시합니다."""
    page_header("추천", "내 취향에 맞는 다음 책을 찾아보세요")
    candidates = _load_candidates()
    if candidates is None:
        return

    books = data_store.read_table("books")
    ratings = data_store.read_table("ratings")
    tabs = st.tabs(list(GENRES))
    for tab, genre in zip(tabs, GENRES, strict=True):
        with tab:
            _render_genre_tab(genre, candidates, books, ratings)
