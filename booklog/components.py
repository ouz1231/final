"""BookLog의 재사용 가능한 한국어 HTML 컴포넌트를 제공합니다."""

from __future__ import annotations

import base64
import html
import math
import mimetypes
import struct
from collections.abc import Mapping
from pathlib import Path

import streamlit as st

from theme import (
    BEIGE,
    BORDER,
    BURGUNDY,
    CARD_RADIUS,
    CARD_SHADOW,
    COVER_RADIUS,
    COVER_RULE,
    COVER_SHADOW,
    COMPLETED_BG,
    COMPLETED_INK,
    DIVIDER,
    GENRE_COLORS,
    GOLD,
    INK,
    IVORY,
    MUTED,
    SPINE_DEFAULT_HEIGHT,
    SPINE_DEFAULT_WIDTH,
    SPINE_MAX_HEIGHT,
    SPINE_MAX_WIDTH,
    MUTED_LIGHT,
    PILL_RADIUS,
    SERIF_FONT,
    WHITE,
)

DATA_DIR = Path(__file__).resolve().parent / "data"
CARD_STYLE = (
    f"background:{WHITE};border:1px solid {BORDER};border-radius:{CARD_RADIUS};"
    f"box-shadow:{CARD_SHADOW};padding:22px;"
)


def _text(value: object, fallback: str = "") -> str:
    """빈 값과 결측 값을 처리한 뒤 HTML 이스케이프 문자열을 반환합니다."""
    if value is None:
        return fallback
    try:
        if value != value:
            return fallback
    except (TypeError, ValueError):
        pass
    return html.escape(str(value), quote=True)


def _percent(value: object) -> float:
    """진행률을 0부터 100 사이의 유한 실수로 변환합니다."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    return min(100.0, max(0.0, number)) if math.isfinite(number) else 0.0


def _render(markup: str) -> None:
    """안전하게 조합된 HTML을 Streamlit에 표시합니다."""
    st.markdown(markup, unsafe_allow_html=True)


def page_header(title: str, subtitle: str | None = None) -> None:
    """세리프 제목과 전역 책 추가 버튼을 페이지 상단에 표시합니다."""
    description = (
        f'<p style="margin:8px 0 0;color:{MUTED};font-size:15px;">'
        f'{_text(subtitle)}</p>'
        if subtitle
        else ""
    )
    heading, action = st.columns([0.82, 0.18], vertical_alignment="top")
    with heading:
        _render(
            f'<div style="margin:8px 0 30px;"><h1 class="booklog-serif" '
            f'style="font-size:32px;margin:0;color:{INK};">{_text(title)}</h1>'
            f"{description}</div>"
        )
    with action:
        with st.container(
            horizontal=True,
            horizontal_alignment="right",
            vertical_alignment="top",
            gap=None,
        ):
            if st.button("＋ 책 추가", key="global_add_book"):
                from book_dialogs import open_add_book_dialog

                open_add_book_dialog()


def section_title(text: str) -> None:
    """구분선과 함께 섹션 제목을 표시합니다."""
    _render(
        f'<div style="border-bottom:1px solid {DIVIDER};padding:0 0 10px;'
        f'margin:26px 0 16px;font-family:var(--booklog-serif);font-size:20px;'
        f'font-weight:600;color:{INK};">{_text(text)}</div>'
    )


def kpi_card(label: str, value: object, caption: str | None = None) -> None:
    """요약 지표를 흰색 카드로 표시합니다."""
    subline = (
        f'<div style="margin-top:7px;font-size:12px;color:{MUTED_LIGHT};">'
        f'{_text(caption)}</div>'
        if caption
        else ""
    )
    _render(
        f'<div style="{CARD_STYLE}min-height:110px;">'
        f'<div style="font-size:13px;color:{MUTED};">{_text(label)}</div>'
        f'<div style="font-size:30px;font-weight:650;margin-top:8px;color:{INK};">'
        f"{_text(value)}</div>{subline}</div>"
    )


def status_badge(status: str) -> None:
    """책의 상태를 명세된 색상의 배지로 표시합니다."""
    styles = {
        "위시": (BEIGE, INK),
        "읽는 중": (BURGUNDY, IVORY),
        "완독": (COMPLETED_BG, COMPLETED_INK),
    }
    background, foreground = styles.get(status, (BEIGE, INK))
    badge_class = "booklog-status-badge"
    if status == "읽는 중":
        badge_class += " booklog-status-badge-reading"
    _render(
        f'<span class="{badge_class}" style="display:inline-block;'
        f'background:{background};'
        f'color:{foreground} !important;'
        f'border-radius:{PILL_RADIUS};padding:4px 10px;font-size:12px;font-weight:600;">'
        f"<span>{_text(status)}</span></span>"
    )


def tag_chip(tag: str, highlight: bool = False) -> None:
    """태그를 표시하고 선택된 태그에는 버건디 강조색을 적용합니다."""
    background, foreground = (BURGUNDY, IVORY) if highlight else (BEIGE, INK)
    _render(
        f'<span style="display:inline-block;background:{background};'
        f'color:{foreground} !important;'
        f'border-radius:{PILL_RADIUS};padding:5px 11px;margin:2px;font-size:12px;">'
        f"{_text(tag)}</span>"
    )


def progress_bar(percent: float) -> None:
    """달성률을 표시하는 접근 가능한 가로 진행 막대를 그립니다."""
    value = _percent(percent)
    _render(
        f'<div role="progressbar" aria-valuenow="{value:g}" aria-valuemin="0" '
        f'aria-valuemax="100" style="height:9px;background:{BEIGE};border-radius:99px;'
        f'overflow:hidden;"><div style="width:{value:g}%;height:100%;'
        f'background:{BURGUNDY};border-radius:99px;"></div></div>'
    )


def ring(
    percent: float,
    center_text: str,
    sub_text: str | None = None,
    *,
    size: int = 112,
    center_font_size: int = 18,
) -> None:
    """SVG 원형 진행률과 가운데 텍스트를 표시합니다."""
    value = _percent(percent)
    size = max(112, int(size))
    center_font_size = min(32, max(12, int(center_font_size)))
    scale = size / 112
    center = size / 2
    radius = 43 * scale
    stroke_width = 9 * scale
    circumference = 2 * math.pi * radius
    offset = circumference * (1 - value / 100)
    subtitle = (
        f'<div style="font-size:12px;color:{MUTED_LIGHT};margin-top:4px;">'
        f'{_text(sub_text)}</div>'
        if sub_text
        else ""
    )
    _render(
        f'<div style="display:flex;align-items:center;gap:14px;">'
        f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}" role="img" '
        f'aria-label="진행률 {value:g}%"><circle cx="{center:g}" cy="{center:g}" '
        f'r="{radius:g}" fill="none" stroke="{BEIGE}" stroke-width="{stroke_width:g}"/>'
        f'<circle cx="{center:g}" cy="{center:g}" r="{radius:g}" fill="none" '
        f'stroke="{BURGUNDY}" stroke-width="{stroke_width:g}" stroke-linecap="round" '
        f'stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{offset:.2f}" '
        f'transform="rotate(-90 {center:g} {center:g})"/><text x="{center:g}" '
        f'y="{center + center_font_size * 0.28:g}" text-anchor="middle" '
        f'font-family="{SERIF_FONT}" font-size="{center_font_size}" '
        f'font-weight="700" font-variant-numeric="tabular-nums" '
        f'fill="{INK}">{_text(center_text)}</text></svg><div>{subtitle}</div></div>'
    )


def star_display(rating: int | float | None) -> None:
    """1부터 5까지의 평점을 골드 별로 표시합니다."""
    try:
        score = max(0, min(5, int(float(rating)))) if rating is not None else 0
    except (TypeError, ValueError):
        score = 0
    stars = "★" * score + "☆" * (5 - score)
    _render(
        f'<span aria-label="별점 {score}점" style="color:{GOLD};font-size:18px;'
        f'letter-spacing:2px;">{stars}</span>'
    )


def genre_cover(title: str, author: str, genre: str) -> str:
    """책 제목과 저자를 넣은 2:3 비율 타이포 표지 HTML을 반환합니다."""
    background = GENRE_COLORS.get(genre, INK)
    return (
        f'<div style="aspect-ratio:2/3;width:100%;background:{background};'
        f'color:{IVORY} !important;'
        f'padding:18px 14px;box-sizing:border-box;display:flex;flex-direction:column;'
        f'justify-content:space-between;text-align:center;border-radius:{COVER_RADIUS};'
        f'box-shadow:{COVER_SHADOW};">'
        f'<div style="height:1px;background:{COVER_RULE};"></div>'
        f'<div style="font-family:var(--booklog-serif);font-size:clamp(14px,2vw,21px);'
        f'font-weight:600;line-height:1.55;overflow-wrap:anywhere;">{_text(title)}</div>'
        f'<div style="font-size:11px;opacity:.88;">{_text(author)}</div></div>'
    )


def _image_dimensions(image_bytes: bytes, mime_type: str) -> tuple[int, int] | None:
    """PNG/JPG 바이트에서 이미지의 너비와 높이를 읽습니다."""
    if mime_type == "image/png":
        if (
            len(image_bytes) < 24
            or image_bytes[:8] != b"\x89PNG\r\n\x1a\n"
            or image_bytes[12:16] != b"IHDR"
        ):
            return None
        width, height = struct.unpack(">II", image_bytes[16:24])
        return (width, height) if width and height else None

    if mime_type != "image/jpeg" or not image_bytes.startswith(b"\xff\xd8"):
        return None

    frame_markers = {
        0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
        0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
    }
    offset = 2
    while offset + 4 <= len(image_bytes):
        if image_bytes[offset] != 0xFF:
            offset += 1
            continue
        while offset < len(image_bytes) and image_bytes[offset] == 0xFF:
            offset += 1
        if offset >= len(image_bytes):
            return None
        marker = image_bytes[offset]
        offset += 1
        if marker in {0xD8, 0xD9, 0x01, *range(0xD0, 0xD8)}:
            continue
        if offset + 2 > len(image_bytes):
            return None
        segment_length = struct.unpack(">H", image_bytes[offset : offset + 2])[0]
        if segment_length < 2 or offset + segment_length > len(image_bytes):
            return None
        if marker in frame_markers and segment_length >= 7:
            height, width = struct.unpack(">HH", image_bytes[offset + 3 : offset + 7])
            return (width, height) if width and height else None
        if marker == 0xDA:
            return None
        offset += segment_length
    return None


def book_spine(book_row: Mapping[str, object], key: str) -> bool:
    """이미지 또는 장르색 대체 책등을 상세 팝업을 여는 버튼으로 표시합니다."""
    book_id = str(book_row.get("book_id", ""))
    title = str(book_row.get("title", "") or "")
    genre = str(book_row.get("genre", ""))
    background = GENRE_COLORS.get(genre, INK)
    if not key.isidentifier():
        raise ValueError("책등 버튼 key는 유효한 식별자여야 합니다.")

    image_uri = ""
    image_size: tuple[int, int] | None = None
    for suffix in (".jpg", ".png"):
        candidate = (DATA_DIR / "covers" / f"{book_id}_spine{suffix}").resolve()
        covers_root = (DATA_DIR / "covers").resolve()
        if not candidate.is_relative_to(covers_root) or not candidate.is_file():
            continue
        mime_type = mimetypes.guess_type(candidate.name)[0]
        if mime_type not in {"image/jpeg", "image/png"}:
            continue
        try:
            image_bytes = candidate.read_bytes()
        except OSError:
            continue
        image_size = _image_dimensions(image_bytes, mime_type)
        if image_size is None:
            continue
        encoded = base64.b64encode(image_bytes).decode("ascii")
        image_uri = f"data:{mime_type};base64,{encoded}"
        break

    spine_width, spine_height = SPINE_DEFAULT_WIDTH, SPINE_DEFAULT_HEIGHT
    if image_size is not None:
        original_width, original_height = image_size
        scale = min(
            SPINE_MAX_WIDTH / original_width,
            SPINE_MAX_HEIGHT / original_height,
            1.0,
        )
        spine_width = max(1, round(original_width * scale))
        spine_height = max(1, round(original_height * scale))

    image_style = (
        f"background-image:url('{image_uri}');background-size:100% 100%;"
        "color:transparent;font-size:0;"
        if image_uri
        else f"background-color:{background};"
    )
    st.markdown(
        f"<style>.st-key-{key} button {{"
        f"width:{spine_width}px!important;height:{spine_height}px!important;"
        f"{image_style}}}</style>",
        unsafe_allow_html=True,
    )
    label = "\u00a0" if image_uri else title
    return st.button(label, key=key, help=f"{title} 상세 보기")


def _cover_image(path_value: object) -> str | None:
    """data/covers 안에 있는 표지 이미지를 이스케이프된 data URI로 반환합니다."""
    if not path_value:
        return None
    relative = Path(str(path_value))
    if relative.is_absolute():
        return None
    candidate = (DATA_DIR / relative).resolve()
    covers_root = (DATA_DIR / "covers").resolve()
    if not candidate.is_relative_to(covers_root) or not candidate.is_file():
        return None
    mime_type = mimetypes.guess_type(candidate.name)[0]
    if mime_type not in {"image/jpeg", "image/png", "image/webp", "image/gif"}:
        return None
    try:
        image_bytes = candidate.read_bytes()
    except OSError:
        return None
    encoded = base64.b64encode(image_bytes).decode("ascii")
    return f'<img src="data:{mime_type};base64,{encoded}" alt="책 표지" style="width:100%;aspect-ratio:2/3;object-fit:cover;border-radius:8px;box-shadow:0 5px 14px rgba(40,41,37,.14);">'


def _badge_markup(status: str) -> str:
    """책 카드 안에 삽입할 상태 배지 HTML을 만듭니다."""
    styles = {
        "위시": (BEIGE, INK),
        "읽는 중": (BURGUNDY, IVORY),
        "완독": (COMPLETED_BG, COMPLETED_INK),
    }
    background, foreground = styles.get(status, (BEIGE, INK))
    badge_class = "booklog-status-badge"
    if status == "읽는 중":
        badge_class += " booklog-status-badge-reading"
    return (
        f'<span class="{badge_class}" style="display:inline-block;'
        f'background:{background};'
        f'color:{foreground} !important;'
        f'border-radius:{PILL_RADIUS};padding:4px 10px;font-size:12px;font-weight:600;">'
        f"<span>{_text(status)}</span></span>"
    )


def book_card(book_row: Mapping[str, object], rating: int | float | None = None) -> None:
    """표지와 책의 기본 정보 및 상태에 맞는 진행 정보를 카드에 표시합니다."""
    title = book_row.get("title", "")
    author = book_row.get("author", "")
    genre = str(book_row.get("genre", ""))
    status = str(book_row.get("status", ""))
    image = _cover_image(book_row.get("cover_path"))
    cover = image or genre_cover(str(title or ""), str(author or ""), genre)
    details = ""
    if status == "읽는 중":
        try:
            total = float(book_row.get("total_pages", 0) or 0)
            current = float(book_row.get("current_page", 0) or 0)
            percent = _percent(current / total * 100) if total > 0 else 0
        except (TypeError, ValueError):
            total = 0
            current = 0
            percent = 0
        if total <= 0:
            details = (
                f'<div style="font-size:12px;color:{MUTED};margin-top:14px;">'
                f'{_text(book_row.get("current_page", 0))} / -쪽 · -</div>'
            )
        else:
            details = (
                f'<div style="font-size:12px;color:{MUTED};margin-top:14px;">'
                f'{_text(book_row.get("current_page", 0))} / '
                f'{_text(book_row.get("total_pages", 0))}쪽 · {percent:.0f}%</div>'
                f'<div style="height:6px;background:{BEIGE};border-radius:99px;margin-top:7px;'
                f'overflow:hidden;"><div style="width:{percent:.0f}%;height:100%;'
                f'background:{BURGUNDY};"></div></div>'
            )
    elif status == "완독":
        details = (
            f'<div style="font-size:12px;color:{MUTED};margin-top:13px;">완독 · '
            f'{_text(book_row.get("finish_date", ""))}</div>'
        )
        if rating is not None:
            try:
                score = max(0, min(5, int(float(rating))))
            except (TypeError, ValueError):
                score = 0
            details += (
                f'<div style="color:{GOLD};font-size:15px;margin-top:5px;">'
                f'{"★" * score}{"☆" * (5 - score)}</div>'
            )
    _render(
        f'<div style="{CARD_STYLE}display:flex;gap:16px;align-items:flex-start;">'
        f'<div style="width:38%;max-width:145px;flex-shrink:0;">{cover}</div>'
        f'<div style="min-width:0;flex:1;padding-top:4px;">'
        f'<div style="font-family:var(--booklog-serif);font-size:18px;font-weight:600;'
        f'line-height:1.45;overflow-wrap:anywhere;">{_text(title)}</div>'
        f'<div style="font-size:13px;color:{MUTED};margin:6px 0 12px;">'
        f'{_text(author)}</div>'
        f'{_badge_markup(status)}{details}</div></div>'
    )


def quote_card(text: str, book_title: str, page: int | str | None = None) -> None:
    """인용문을 버건디 강조선과 책 정보가 있는 카드로 표시합니다."""
    page_label = f" · {_text(page)}쪽" if page not in (None, "") else ""
    _render(
        f'<div style="{CARD_STYLE}border-left:4px solid {BURGUNDY};padding-left:22px;">'
        f'<div style="font-family:var(--booklog-serif);font-size:30px;line-height:.7;'
        f'color:{BURGUNDY};">“</div><div style="font-family:var(--booklog-serif);'
        f'font-size:17px;line-height:1.9;margin:8px 0 16px;">{_text(text)}</div>'
        f'<div style="font-size:12px;color:{MUTED};">'
        f'— {_text(book_title)}{page_label}</div>'
        f'</div>'
    )


def empty_state(message: str) -> None:
    """간결하고 중앙 정렬된 빈 화면 안내를 표시합니다."""
    _render(
        f'<div style="{CARD_STYLE}text-align:center;padding:56px 24px;color:{MUTED_LIGHT};'
        f'font-size:15px;">{_text(message)}</div>'
    )
