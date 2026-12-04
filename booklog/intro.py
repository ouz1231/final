"""BookLog 시작 인트로 애니메이션을 제공합니다."""

from __future__ import annotations

import html
import logging
from datetime import date
from string import Template

import pandas as pd
import streamlit as st

import data_store
from theme import BEIGE, BURGUNDY, GOLD, INK, IVORY, MUTED, WHITE

INTRO_ENABLED = True
SESSION_KEY = "booklog_intro_shown"
CONTAINER_KEY = "booklog_intro"
FONT_SERIF = "'Noto Serif KR', 'Nanum Myeongjo', 'AppleMyungjo', 'Batang', serif"
FONT_SANS = (
    "'Pretendard Variable', Pretendard, -apple-system, 'Apple SD Gothic Neo', "
    "'Malgun Gothic', 'Noto Sans KR', sans-serif"
)
QUOTE_MAX_CHARS = 84

APPEAR_DUR = 0.6
OPEN_AT, OPEN_DUR = 1.2, 1.0
LINE_AT, LINE_DUR = 1.95, 0.45
QUOTE_AT, QUOTE_DUR = 2.2, 0.7
SOURCE_AT, SOURCE_DUR = 2.6, 0.5
RIBBON_AT, RIBBON_DUR = 2.9, 0.5
OUT_AT, OUT_DUR = 3.7, 0.6

FALLBACK_LINES = (
    "오늘 읽는 한 쪽이 내일의 나를 조금 바꿔요.",
    "서두르지 않아도 괜찮아요. 한 쪽씩 넘기면 돼요.",
    "책장을 열면 오늘도 조용한 방 하나가 생겨요.",
    "읽은 만큼 쌓이는 기록, 오늘도 한 줄 보태요.",
    "좋은 문장은 천천히 읽을수록 깊어져요.",
    "잠깐의 독서도 하루의 쉼표가 돼요.",
    "마음에 남는 문장을 오늘도 하나 만나 봐요.",
)

_CSS = Template("""
.st-key-$CKEY,[data-testid="stLayoutWrapper"]:has(> .st-key-$CKEY){position:fixed;top:0;left:0;width:0;height:0;overflow:visible;pointer-events:none;z-index:99999999;}
.bl-intro{--bw:min(42vw,320px,38vh);position:fixed;inset:0;z-index:99999999;display:flex;align-items:center;justify-content:center;background:$IVORY;pointer-events:auto;animation:bl-out ${OUT_DUR}s ease ${OUT_AT}s forwards;}
.bl-stage{perspective:1600px;animation:bl-appear ${APPEAR_DUR}s cubic-bezier(.22,.8,.3,1) both;}
.bl-book{position:relative;width:var(--bw);height:calc(var(--bw)*1.5);transform-style:preserve-3d;animation:bl-shift ${OPEN_DUR}s cubic-bezier(.6,0,.25,1) ${OPEN_AT}s both;}
.bl-page{position:absolute;inset:0;box-sizing:border-box;background:$WHITE;border-radius:2px 8px 8px 2px;box-shadow:0 18px 40px rgba(40,41,37,.18),0 2px 6px rgba(40,41,37,.08);padding:calc(var(--bw)*.16) calc(var(--bw)*.2) calc(var(--bw)*.14) calc(var(--bw)*.11);display:flex;flex-direction:column;justify-content:center;gap:calc(var(--bw)*.07);}
.bl-line{height:1px;width:calc(var(--bw)*.16);background:rgba(40,41,37,.35);transform-origin:left center;animation:bl-line ${LINE_DUR}s ease ${LINE_AT}s both;}
.bl-quote{margin:0;font-family:$SERIF;font-size:calc(var(--bw)*.056);line-height:1.85;color:$INK;word-break:keep-all;display:-webkit-box;-webkit-line-clamp:8;-webkit-box-orient:vertical;overflow:hidden;animation:bl-rise ${QUOTE_DUR}s ease ${QUOTE_AT}s both;}
.bl-src{font-family:$SANS;font-size:calc(var(--bw)*.042);color:$MUTED;animation:bl-rise ${SOURCE_DUR}s ease ${SOURCE_AT}s both;}
.bl-cover{position:absolute;inset:0;transform-origin:left center;transform-style:preserve-3d;transform:translateZ(1px);animation:bl-open ${OPEN_DUR}s cubic-bezier(.6,0,.25,1) ${OPEN_AT}s both;}
.bl-face{position:absolute;inset:0;box-sizing:border-box;backface-visibility:hidden;-webkit-backface-visibility:hidden;}
.bl-front{background-color:$BURGUNDY;background-image:linear-gradient(90deg,rgba(0,0,0,.22) 0,rgba(0,0,0,0) 7%);border-radius:3px 10px 10px 3px;box-shadow:0 18px 40px rgba(40,41,37,.28);color:$WHITE;padding:calc(var(--bw)*.075);}
.bl-frame{height:100%;box-sizing:border-box;border:1px solid rgba(255,255,255,.38);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:calc(var(--bw)*.04);text-align:center;}
.bl-title{font-family:$SERIF;font-weight:700;font-size:calc(var(--bw)*.16);letter-spacing:.01em;line-height:1.2;}
.bl-sub{font-family:$SANS;font-size:calc(var(--bw)*.05);opacity:.86;}
.bl-back{background-color:$BEIGE;background-image:linear-gradient(270deg,rgba(40,41,37,.14) 0,rgba(40,41,37,0) 12%);border-radius:10px 3px 3px 10px;transform:rotateY(180deg);}
.bl-ribbon{position:absolute;top:0;right:calc(var(--bw)*.12);width:calc(var(--bw)*.075);height:calc(var(--bw)*.42);background:linear-gradient(90deg,rgba(255,255,255,.2) 0,rgba(0,0,0,.06) 100%),$GOLD;clip-path:polygon(0 0,100% 0,100% 100%,50% 86%,0 100%);transform:translateZ(2px);animation:bl-drop ${RIBBON_DUR}s cubic-bezier(.3,1.4,.5,1) ${RIBBON_AT}s both;}
@keyframes bl-out{from{opacity:1;visibility:visible}to{opacity:0;visibility:hidden}}
@keyframes bl-appear{from{opacity:0;transform:translateY(14px) scale(.98)}to{opacity:1;transform:none}}
@keyframes bl-shift{from{transform:translateX(0)}to{transform:translateX(calc(var(--bw)*.5))}}
@keyframes bl-open{from{transform:translateZ(1px) rotateY(0deg)}to{transform:translateZ(1px) rotateY(-180deg)}}
@keyframes bl-line{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes bl-rise{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
@keyframes bl-drop{from{opacity:0;transform:translateZ(2px) translateY(-110%)}to{opacity:1;transform:translateZ(2px) translateY(0)}}
@media (prefers-reduced-motion:reduce){.bl-intro{display:none}}
""")


def _escape(text: str) -> str:
    """HTML 문맥에 넣을 텍스트를 이스케이프합니다."""
    return html.escape(text, quote=True).replace("$", "&#36;")


def _shorten(text: str, limit: int = QUOTE_MAX_CHARS) -> str:
    """인용문 줄바꿈을 공백으로 바꾸고 정해진 길이로 줄입니다."""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[:limit].rstrip() + "…"


def _pick_quote() -> tuple[str, str]:
    """오늘 날짜에 맞는 저장 인용이나 기본 문구와 출처를 반환합니다."""
    day = date.today().toordinal()
    rows: list[tuple[str, str, str]] = []
    try:
        quotes = data_store.read_table("quotes")
        books = data_store.read_table("books")
        titles = dict(zip(books["book_id"], books["title"], strict=False))
        for _, row in quotes.iterrows():
            text = str(row["text"]).strip()
            if text:
                title = str(titles.get(row["book_id"], "")).strip()
                rows.append((text, str(row["page"]).strip(), title))
    except (OSError, UnicodeError, ValueError, KeyError, pd.errors.ParserError):
        logging.getLogger(__name__).exception(
            "인트로 인용 데이터를 읽지 못했습니다. 기본 문구를 표시합니다."
        )
        rows = []

    if not rows:
        return FALLBACK_LINES[day % len(FALLBACK_LINES)], "BookLog"

    text, page, title = rows[day % len(rows)]
    source = f"『{title}』" if title else ""
    if page:
        source += f"{', ' if source else ''}{page}쪽"
    return _shorten(text), source


def _build_html(quote: str, source: str) -> str:
    """인트로 스타일과 HTML 마크업을 생성합니다."""
    css = _CSS.substitute(
        CKEY=CONTAINER_KEY,
        IVORY=IVORY,
        BEIGE=BEIGE,
        WHITE=WHITE,
        BURGUNDY=BURGUNDY,
        GOLD=GOLD,
        INK=INK,
        MUTED=MUTED,
        SERIF=FONT_SERIF,
        SANS=FONT_SANS,
        APPEAR_DUR=APPEAR_DUR,
        OPEN_AT=OPEN_AT,
        OPEN_DUR=OPEN_DUR,
        LINE_AT=LINE_AT,
        LINE_DUR=LINE_DUR,
        QUOTE_AT=QUOTE_AT,
        QUOTE_DUR=QUOTE_DUR,
        SOURCE_AT=SOURCE_AT,
        SOURCE_DUR=SOURCE_DUR,
        RIBBON_AT=RIBBON_AT,
        RIBBON_DUR=RIBBON_DUR,
        OUT_AT=OUT_AT,
        OUT_DUR=OUT_DUR,
    )
    css = "".join(line.strip() for line in css.splitlines())
    source_html = f'<div class="bl-src">{_escape(source)}</div>' if source else ""
    body = (
        '<div class="bl-intro" role="status" aria-live="polite">'
        '<div class="bl-stage"><div class="bl-book">'
        '<div class="bl-page"><div class="bl-line"></div>'
        f'<p class="bl-quote">&ldquo;{_escape(quote)}&rdquo;</p>{source_html}</div>'
        '<div class="bl-cover">'
        '<div class="bl-face bl-front"><div class="bl-frame">'
        '<div class="bl-title">BookLog</div><div class="bl-sub">나의 독서 기록</div></div></div>'
        '<div class="bl-face bl-back"></div></div>'
        '<div class="bl-ribbon"></div>'
        "</div></div></div>"
    )
    return f"<style>{css}</style>{body}"


def render_intro() -> None:
    """앱 세션에서 인트로를 한 번 표시합니다."""
    if not INTRO_ENABLED or st.session_state.get(SESSION_KEY):
        return
    st.session_state[SESSION_KEY] = True
    quote, source = _pick_quote()
    with st.container(key=CONTAINER_KEY):
        st.markdown(_build_html(quote, source), unsafe_allow_html=True)
