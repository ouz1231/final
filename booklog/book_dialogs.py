"""책 추가와 수정 다이얼로그를 제공합니다."""

from __future__ import annotations

import os
import tempfile
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Protocol

import streamlit as st

import data_store
from theme import GENRES, GENRE_TAGS

COVERS_DIR = Path(__file__).resolve().parent / "data" / "covers"
STATUSES = ("위시", "읽는 중", "완독")


class UploadedBookCover(Protocol):
    """표지 업로드 위젯에서 사용하는 파일 인터페이스입니다."""

    name: str

    def getvalue(self) -> bytes:
        """업로드된 파일의 원본 바이트를 반환합니다."""
        ...


def _key(prefix: str, field: str, book_id: str | None = None) -> str:
    """다이얼로그 위젯용으로 충돌하지 않는 상태 키를 반환합니다."""
    target = f"{prefix}_{book_id}" if book_id else prefix
    return f"book_dialog_{target}_{field}"


def _as_int(value: object, default: int = 0) -> int:
    """저장된 값 또는 위젯 값을 안전하게 정수로 변환합니다."""
    try:
        return int(float(value))
    except (TypeError, ValueError, OverflowError):
        return default


def _parse_date(value: object) -> date | None:
    """ISO 날짜 문자열을 날짜로 바꾸고 잘못된 값은 None으로 반환합니다."""
    if not value:
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def _normalize_title(value: str) -> str:
    """제목 비교에서 모든 공백과 대소문자 차이를 무시합니다."""
    return "".join(value.split()).casefold()


def _filter_tags(genre_key: str, tags_key: str) -> None:
    """장르 변경 후 태그 선택값을 현재 장르의 목록으로 제한합니다."""
    genre = st.session_state[genre_key]
    allowed = GENRE_TAGS.get(genre, ())
    st.session_state[tags_key] = [
        tag for tag in st.session_state.get(tags_key, []) if tag in allowed
    ]


def _status_changed(status_key: str, start_key: str, finish_key: str) -> None:
    """상태 전환에 맞춰 날짜 입력의 기본값을 설정합니다."""
    status = st.session_state[status_key]
    if status == "완독":
        st.session_state[start_key] = None
        st.session_state[finish_key] = date.today()
    elif status == "읽는 중":
        st.session_state[start_key] = date.today()


def _clear_widget_state(prefix: str) -> None:
    """해당 다이얼로그의 이전 위젯 상태를 지웁니다."""
    for key in tuple(st.session_state):
        if key.startswith(prefix):
            del st.session_state[key]


def _find_completion_session(book_id: str, finish_date: str) -> dict[str, str] | None:
    """완독일에 기록된 수동 세션 중 가장 마지막 행을 반환합니다."""
    sessions = data_store.read_table("sessions")
    matching = sessions.loc[
        (sessions["book_id"] == book_id)
        & (sessions["source"] == "manual")
        & (
            (sessions["start_dt"].str[:10] == finish_date)
            | (sessions["end_dt"].str[:10] == finish_date)
        )
    ]
    if matching.empty:
        return None
    return matching.iloc[-1].to_dict()


def _init_add_state() -> None:
    """새 책 다이얼로그의 기본 위젯 상태를 설정합니다."""
    prefix = "book_dialog_add_"
    _clear_widget_state(prefix)
    st.session_state[_key("add", "title")] = ""
    st.session_state[_key("add", "author")] = ""
    st.session_state[_key("add", "genre")] = GENRES[0]
    st.session_state[_key("add", "tags")] = []
    st.session_state[_key("add", "status")] = "위시"
    st.session_state[_key("add", "total_pages")] = 0
    st.session_state[_key("add", "current_page")] = 0
    st.session_state[_key("add", "start_date")] = date.today()
    st.session_state[_key("add", "finish_date")] = date.today()
    st.session_state[_key("add", "minutes")] = None


def open_add_book_dialog() -> None:
    """책 추가 다이얼로그를 기본값으로 열어 표시합니다."""
    _init_add_state()
    _add_book_dialog()


def open_edit_book_dialog(book_id: str) -> None:
    """책 데이터를 읽어 수정 다이얼로그를 해당 책의 값으로 엽니다."""
    books = data_store.read_table("books")
    matches = books.loc[books["book_id"] == book_id]
    if matches.empty:
        st.error("수정할 책을 찾을 수 없어요.")
        return
    row = matches.iloc[0]
    prefix = f"book_dialog_edit_{book_id}_"
    _clear_widget_state(prefix)

    genre = str(row["genre"]) if row["genre"] in GENRES else GENRES[0]
    status = str(row["status"]) if row["status"] in STATUSES else "위시"
    allowed_tags = GENRE_TAGS[genre]
    tags = [
        tag for tag in str(row["tags"]).split(";") if tag and tag in allowed_tags
    ]
    today = date.today()
    total_pages = max(0, _as_int(row["total_pages"]))
    if status != "위시":
        total_pages = max(1, total_pages)
    current_page = min(max(0, _as_int(row["current_page"])), total_pages)
    start_date = _parse_date(row["start_date"])
    finish_date = _parse_date(row["finish_date"])
    if start_date and start_date > today:
        start_date = today
    if finish_date is None or finish_date > today:
        finish_date = today
    if status == "읽는 중" and start_date is None:
        start_date = today
    if status == "완독" and not row["start_date"]:
        start_date = None

    state_values: dict[str, object] = {
        "title": str(row["title"]),
        "author": str(row["author"]),
        "genre": genre,
        "tags": tags,
        "status": status,
        "total_pages": total_pages,
        "current_page": current_page,
        "start_date": start_date if status == "완독" else start_date or today,
        "finish_date": finish_date,
        "minutes": None,
        "completion_session_id": "",
    }
    if status == "완독":
        session = _find_completion_session(book_id, str(row["finish_date"]))
        if session:
            state_values["completion_session_id"] = session["session_id"]
            state_values["minutes"] = max(1, _as_int(session["minutes"], 1))
    for field, value in state_values.items():
        st.session_state[_key("edit", field, book_id)] = value
    _edit_book_dialog(book_id)


def _save_cover(book_id: str, uploaded_file: UploadedBookCover) -> str:
    """업로드한 PNG/JPG를 표지 폴더에 안전하게 저장하고 상대 경로를 반환합니다."""
    filename = Path(str(uploaded_file.name))
    suffix = filename.suffix.lower()
    if suffix == ".jpeg":
        suffix = ".jpg"
    if suffix not in {".png", ".jpg"}:
        raise ValueError("표지는 PNG 또는 JPG 파일만 사용할 수 있어요.")
    COVERS_DIR.mkdir(parents=True, exist_ok=True)
    target = COVERS_DIR / f"{book_id}{suffix}"
    fd, temp_name = tempfile.mkstemp(prefix=f".{book_id}_", dir=COVERS_DIR)
    try:
        with os.fdopen(fd, "wb") as temp_file:
            temp_file.write(uploaded_file.getvalue())
            temp_file.flush()
            os.fsync(temp_file.fileno())
        os.replace(temp_name, target)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    return f"covers/{target.name}"


def _remove_cover(relative_path: str) -> None:
    """data/covers 안에 있는 표지 파일만 제거합니다."""
    if not relative_path:
        return
    path = (Path(__file__).resolve().parent / "data" / relative_path).resolve()
    covers_root = COVERS_DIR.resolve()
    if path.is_relative_to(covers_root) and path.is_file():
        path.unlink()


def _spine_path(book_id: str) -> Path | None:
    """책등 이미지 경로를 확장자 순으로 찾아 반환합니다."""
    for suffix in (".jpg", ".png"):
        path = COVERS_DIR / f"{book_id}_spine{suffix}"
        if path.is_file():
            return path
    return None


def _save_spine(book_id: str, uploaded_file: UploadedBookCover) -> Path:
    """업로드한 PNG/JPG 책등 이미지를 표지 폴더에 원자적으로 저장합니다."""
    suffix = Path(str(uploaded_file.name)).suffix.lower()
    if suffix == ".jpeg":
        suffix = ".jpg"
    if suffix not in {".jpg", ".png"}:
        raise ValueError("책등 이미지는 PNG 또는 JPG 파일만 사용할 수 있어요.")
    COVERS_DIR.mkdir(parents=True, exist_ok=True)
    target = COVERS_DIR / f"{book_id}_spine{suffix}"
    fd, temp_name = tempfile.mkstemp(prefix=f".{book_id}_spine_", dir=COVERS_DIR)
    try:
        with os.fdopen(fd, "wb") as temp_file:
            temp_file.write(uploaded_file.getvalue())
            temp_file.flush()
            os.fsync(temp_file.fileno())
        os.replace(temp_name, target)
        for previous_suffix in {".jpg", ".png"} - {suffix}:
            (COVERS_DIR / f"{book_id}_spine{previous_suffix}").unlink(
                missing_ok=True
            )
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    return target


def _remove_spine(book_id: str) -> None:
    """책 ID에 해당하는 PNG/JPG 책등 이미지를 제거합니다."""
    for suffix in (".jpg", ".png"):
        (COVERS_DIR / f"{book_id}_spine{suffix}").unlink(missing_ok=True)


def _completion_session_row(
    book_id: str,
    finish_date: date,
    minutes: int,
    pages_read: int,
    session_id: str | None = None,
) -> dict[str, object]:
    """완독일에 시작한 수동 독서 세션에 완독 페이지와 시간을 기록합니다."""
    start_dt = datetime.combine(finish_date, time.min)
    end_dt = start_dt + timedelta(minutes=minutes)
    return {
        "session_id": session_id or data_store.new_id(),
        "book_id": book_id,
        "start_dt": start_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "end_dt": end_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "minutes": minutes,
        "pages_read": pages_read,
        "source": "manual",
    }


def _render_book_fields(
    mode: str,
    book_id: str | None,
    existing: dict[str, str] | None,
) -> None:
    """추가/수정 다이얼로그의 공통 입력 위젯과 저장 로직을 표시합니다."""
    title_key = _key(mode, "title", book_id)
    author_key = _key(mode, "author", book_id)
    genre_key = _key(mode, "genre", book_id)
    tags_key = _key(mode, "tags", book_id)
    status_key = _key(mode, "status", book_id)
    total_key = _key(mode, "total_pages", book_id)
    current_key = _key(mode, "current_page", book_id)
    start_key = _key(mode, "start_date", book_id)
    finish_key = _key(mode, "finish_date", book_id)
    minutes_key = _key(mode, "minutes", book_id)
    cover_key = _key(mode, "cover", book_id)
    remove_cover_key = _key(mode, "remove_cover", book_id)
    spine_key = _key(mode, "spine", book_id)
    remove_spine_key = _key(mode, "remove_spine", book_id)

    st.text_input("제목 *", key=title_key, max_chars=200)
    st.text_input("저자", key=author_key, max_chars=120)
    st.selectbox(
        "장르",
        GENRES,
        key=genre_key,
        on_change=_filter_tags,
        args=(genre_key, tags_key),
    )
    allowed_tags = GENRE_TAGS[st.session_state[genre_key]]
    st.session_state[tags_key] = [
        tag for tag in st.session_state.get(tags_key, []) if tag in allowed_tags
    ]
    st.multiselect("태그", allowed_tags, key=tags_key)
    st.selectbox(
        "상태",
        STATUSES,
        key=status_key,
        on_change=_status_changed,
        args=(status_key, start_key, finish_key),
    )

    status = st.session_state[status_key]
    if status != "위시" and _as_int(st.session_state[total_key]) < 1:
        st.session_state[total_key] = 1
    total_pages = st.number_input(
        "총 페이지",
        min_value=0 if status == "위시" else 1,
        step=1,
        key=total_key,
    )

    current_page = 0
    start_date: date | None = None
    finish_date: date | None = None
    minutes: int | None = None
    if status == "읽는 중":
        start_date = st.date_input(
            "시작일",
            key=start_key,
            max_value=date.today(),
        )
        if _as_int(st.session_state[current_key]) > int(total_pages):
            st.session_state[current_key] = int(total_pages)
        current_page = st.number_input(
            "현재 페이지",
            min_value=0,
            max_value=int(total_pages),
            step=1,
            key=current_key,
        )
    elif status == "완독":
        start_date = st.date_input(
            "시작일 (선택)",
            key=start_key,
            value=None,
            max_value=date.today(),
        )
        finish_date = st.date_input(
            "완독일",
            key=finish_key,
            max_value=date.today(),
        )
        minutes = st.number_input(
            "독서 시간 (분, 선택)",
            min_value=1,
            value=None,
            step=1,
            key=minutes_key,
        )
        current_page = int(total_pages)

    cover = st.file_uploader(
        "표지 이미지 (선택, PNG/JPG)",
        type=["png", "jpg", "jpeg"],
        key=cover_key,
    )
    spine = st.file_uploader(
        "책등 이미지 (선택, PNG/JPG)",
        type=["png", "jpg", "jpeg"],
        key=spine_key,
    )
    old_cover = existing["cover_path"] if existing else ""
    if old_cover:
        old_path = (Path(__file__).resolve().parent / "data" / old_cover).resolve()
        if old_path.is_relative_to(COVERS_DIR.resolve()) and old_path.is_file():
            st.image(str(old_path), caption="현재 표지", width=120)
        st.checkbox("기존 표지 제거", key=remove_cover_key)
    old_spine = _spine_path(book_id) if book_id else None
    if old_spine is not None:
        st.image(str(old_spine), caption="현재 책등 이미지", width=100)
        st.checkbox("기존 책등 이미지 제거", key=remove_spine_key)

    title = st.session_state[title_key].strip()
    duplicates = False
    if mode == "add" and title:
        normalized = _normalize_title(title)
        books = data_store.read_table("books")
        duplicates = any(
            _normalize_title(str(value)) == normalized
            for value in books["title"]
        )
        if duplicates:
            st.warning("같은 제목의 책이 이미 있어요.")
            allow_duplicate = st.checkbox(
                "그래도 추가", key=_key(mode, "allow_duplicate")
            )
        else:
            allow_duplicate = False
    else:
        allow_duplicate = True

    save_label = "책 추가" if mode == "add" else "수정 저장"
    if st.button(
        save_label,
        type="primary",
        key=_key(mode, "save", book_id),
        disabled=duplicates and not allow_duplicate,
        use_container_width=True,
    ):
        if not title:
            st.error("제목을 입력해 주세요.")
            return
        if status != "위시" and int(total_pages) < 1:
            st.error("읽는 중 또는 완독 책은 총 페이지를 1 이상 입력해 주세요.")
            return
        today = date.today()
        if status == "읽는 중":
            if start_date is None or start_date > today:
                st.error("시작일은 오늘 이후일 수 없어요.")
                return
            if current_page < 0 or current_page > total_pages:
                st.error("현재 페이지는 0부터 총 페이지 사이로 입력해 주세요.")
                return
        elif status == "완독":
            if finish_date is None or finish_date > today:
                st.error("완독일은 오늘 또는 그 이전 날짜로 입력해 주세요.")
                return
            if start_date and (start_date > finish_date or start_date > today):
                st.error("시작일은 완독일보다 늦을 수 없어요.")
                return
            minutes = int(st.session_state[minutes_key]) if st.session_state[minutes_key] else None
        else:
            start_date = None
            finish_date = None

        target_id = book_id or data_store.new_id()
        old_cover_path = old_cover
        remove_cover = bool(
            st.session_state.get(remove_cover_key, False) and cover is None
        )
        remove_spine = bool(
            st.session_state.get(remove_spine_key, False) and spine is None
        )
        try:
            cover_path = _save_cover(target_id, cover) if cover is not None else old_cover
            if spine is not None:
                _save_spine(target_id, spine)
        except (OSError, ValueError) as exc:
            st.error(f"이미지를 저장하지 못했습니다: {exc}")
            return
        if remove_cover:
            cover_path = ""

        row: dict[str, object] = {
            "book_id": target_id,
            "title": title,
            "author": st.session_state[author_key].strip(),
            "genre": st.session_state[genre_key],
            "tags": ";".join(st.session_state[tags_key]),
            "total_pages": int(total_pages),
            "current_page": int(current_page),
            "status": status,
            "start_date": start_date.strftime("%Y-%m-%d") if start_date else "",
            "finish_date": finish_date.strftime("%Y-%m-%d") if finish_date else "",
            "cover_path": cover_path,
        }
        if mode == "add":
            data_store.add_row("books", row)
        else:
            data_store.update_row("books", "book_id", target_id, row)

        if mode == "edit" and remove_cover:
            _remove_cover(old_cover_path)
        elif mode == "edit" and cover is not None and old_cover_path != cover_path:
            _remove_cover(old_cover_path)
        if remove_spine:
            _remove_spine(target_id)

        if status == "완독" and minutes:
            session_id = (
                st.session_state.get(_key("edit", "completion_session_id", book_id))
                if mode == "edit"
                else None
            )
            session_row = _completion_session_row(
                target_id,
                finish_date,
                minutes,
                int(total_pages),
                session_id or None,
            )
            if session_id:
                data_store.update_row("sessions", "session_id", session_id, session_row)
            else:
                data_store.add_row("sessions", session_row)

        st.toast("책을 추가했어요." if mode == "add" else "책 정보를 수정했어요.")
        st.rerun()


@st.dialog("책 추가")
def _add_book_dialog() -> None:
    """일반 위젯으로 책 추가 입력을 받고 저장합니다."""
    _render_book_fields("add", None, None)


@st.dialog("책 수정")
def _edit_book_dialog(book_id: str) -> None:
    """기존 책 데이터를 일반 위젯에 표시하고 변경 내용을 저장합니다."""
    books = data_store.read_table("books")
    matches = books.loc[books["book_id"] == book_id]
    if matches.empty:
        st.error("수정할 책을 찾을 수 없어요.")
        return
    _render_book_fields("edit", book_id, matches.iloc[0].to_dict())
