"""BookLog의 실제 독서 현황 대시보드를 제공합니다."""

from __future__ import annotations

import html
from datetime import date, datetime

import streamlit as st

import data_store
from components import (
    book_card,
    empty_state,
    page_header,
    quote_card,
    ring,
    section_title,
)
from goal_metrics import DEFAULT_YEARLY_GOAL, calculate_yearly_goal_metrics

DAILY_MESSAGES = (
    "한 페이지도 오늘의 나를 바꿔요.",
    "천천히 읽어도 이야기는 곁에 머물러요.",
    "책장을 넘기는 만큼 마음에도 여백이 생겨요.",
    "오늘의 작은 독서가 내일의 생각을 키워요.",
    "잠시 멈춰 읽는 시간도 충분히 소중해요.",
    "한 문장에 오래 머물러도 괜찮아요.",
    "읽고 싶은 마음이 오늘의 좋은 시작이에요.",
    "책과 함께라면 익숙한 하루도 새로워져요.",
    "몇 쪽이든 읽어낸 만큼 마음이 자라요.",
    "오늘 만난 이야기가 오래 따뜻하게 남길 바라요.",
    "서두르지 말고 나만의 속도로 읽어가요.",
    "책 속의 낯선 길이 생각의 길을 넓혀줘요.",
    "잠깐의 독서가 하루에 고요한 쉼표를 놓아요.",
    "오늘 읽은 한 줄이 마음의 작은 빛이 돼요.",
    "책을 펼친 지금, 이미 좋은 시간을 시작했어요.",
    "한 장씩 쌓인 시간이 나만의 이야기가 돼요.",
    "마음이 가는 문장과 오늘을 함께 걸어요.",
    "읽는 동안만큼은 생각도 편안히 쉬어가요.",
    "오늘의 독서는 내일의 나에게 건네는 선물이에요.",
    "다 읽지 않아도 괜찮아요, 오늘의 한 쪽이면 충분해요.",
)

_HERO_STYLE = """
<style>
.bl-hero {
  position: relative;
  width: 100%;
  container-type: inline-size;
  min-height: 340px;
  height: 46vh;
  max-height: 620px;
  border-radius: 14px;
  overflow: hidden;
  isolation: isolate;
  background: #171a29;
  box-shadow: inset 0 0 0 1px rgba(230, 197, 138, 0.28),
              0 18px 40px -24px rgba(20, 14, 30, 0.65);
}
.bl-hero::after {
  content: "";
  position: absolute;
  inset: 8px;
  border: 1px solid rgba(230, 197, 138, 0.16);
  border-radius: 9px;
  pointer-events: none;
  z-index: 3;
}
.bl-hero-scene {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: block;
  z-index: 0;
}
.bl-hero-copy {
  position: absolute;
  left: 5%;
  bottom: 7%;
  z-index: 2;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.35rem;
  max-width: 42%;
  text-align: left;
}
.bl-hero-note {
  position: absolute;
  left: var(--x);
  top: var(--y);
  z-index: 2;
  display: flex;
  align-items: center;
  transform: translateY(-50%);
  color: var(--booklog-ivory);
  text-shadow: 0 1px 8px rgba(10, 8, 20, 0.8);
}
.bl-hero-note.is-west {
  flex-direction: row-reverse;
  transform: translate(-100%, -50%);
}
.bl-hero-note-dot {
  flex: 0 0 auto;
  width: max(4px, 0.55cqw);
  height: max(4px, 0.55cqw);
  border: 1px solid var(--booklog-ivory);
  border-radius: 50%;
  background: var(--booklog-gold);
  box-shadow: 0 0 0 max(2px, 0.25cqw) rgba(247, 244, 237, 0.18);
}
.bl-hero-note-rule {
  flex: 0 0 auto;
  width: 5cqw;
  height: 1px;
  background: rgba(247, 244, 237, 0.72);
}
.bl-hero-note-copy {
  display: flex;
  flex-direction: column;
  min-width: 13cqw;
  padding: 0 0 0.35cqw;
  border-bottom: 1px solid rgba(247, 244, 237, 0.55);
  color: var(--booklog-ivory);
}
.bl-hero-note.is-west .bl-hero-note-copy {
  align-items: flex-end;
  text-align: right;
}
.bl-hero-note-label {
  color: var(--booklog-ivory);
  font-family: var(--booklog-serif);
  font-size: clamp(8px, 0.95cqw, 12px);
  font-weight: 500;
  letter-spacing: 0.12em;
  line-height: 1.4;
  white-space: nowrap;
}
.bl-hero-note-value {
  color: var(--booklog-ivory);
  font-family: var(--booklog-serif);
  font-size: clamp(13px, 2.15cqw, 25px);
  font-weight: 500;
  line-height: 1.3;
  white-space: nowrap;
}
.bl-hero .bl-hero-greeting {
  margin: 0;
  font-family: var(--booklog-serif);
  font-weight: 600;
  font-size: clamp(1rem, 2.1cqw, 21px);
  line-height: 1.4;
  letter-spacing: 0.02em;
  color: var(--booklog-ivory) !important;
  text-shadow: 0 2px 18px rgba(10, 8, 20, 0.7);
  word-break: keep-all;
}
.bl-hero .bl-hero-message {
  margin: 0;
  font-family: var(--booklog-serif);
  font-weight: 300;
  font-size: clamp(0.75rem, 1.1cqw, 13px);
  letter-spacing: 0.02em;
  color: var(--booklog-ivory) !important;
  text-shadow: 0 1px 12px rgba(10, 8, 20, 0.8);
  word-break: keep-all;
}
@container (max-width: 700px) {
  .bl-hero-note-rule { width: 3cqw; }
  .bl-hero-note-copy { min-width: 19cqw; }
  .bl-hero-note-label { font-size: clamp(7px, 1.2cqw, 9px); }
  .bl-hero-note-value { font-size: clamp(11px, 2.4cqw, 16px); }
  .bl-hero-copy { max-width: 46%; }
}
.bl-hero .bl-star { animation: bl-twinkle 4.5s ease-in-out infinite; }
.bl-hero .bl-star:nth-of-type(2n) { animation-delay: -1.6s; animation-duration: 5.5s; }
.bl-hero .bl-star:nth-of-type(3n) { animation-delay: -3.1s; animation-duration: 3.8s; }
.bl-hero .bl-steam {
  animation: bl-steam 5.5s ease-in-out infinite;
  transform-box: fill-box;
  transform-origin: bottom center;
}
.bl-hero .bl-steam.s2 { animation-delay: -1.8s; }
.bl-hero .bl-steam.s3 { animation-delay: -3.6s; }
.bl-hero .bl-dust { animation: bl-drift 14s ease-in-out infinite; }
.bl-hero .bl-dust:nth-of-type(2n) { animation-duration: 18s; animation-delay: -6s; }
.bl-hero .bl-dust:nth-of-type(3n) { animation-duration: 11s; animation-delay: -3s; }
.bl-hero .bl-glow { animation: bl-breathe 7s ease-in-out infinite; }
@keyframes bl-twinkle { 0%, 100% { opacity: 0.25; } 50% { opacity: 1; } }
@keyframes bl-steam {
  0% { opacity: 0; transform: translateY(6px) scaleY(0.85); }
  35% { opacity: 0.55; }
  100% { opacity: 0; transform: translateY(-14px) scaleY(1.1); }
}
@keyframes bl-drift {
  0%, 100% { transform: translate(0, 0); opacity: 0.2; }
  50% { transform: translate(8px, -14px); opacity: 0.85; }
}
@keyframes bl-breathe { 0%, 100% { opacity: 0.85; } 50% { opacity: 1; } }
@media (prefers-reduced-motion: reduce) {
  .bl-hero .bl-star, .bl-hero .bl-steam,
  .bl-hero .bl-dust, .bl-hero .bl-glow { animation: none; }
}
</style>
"""

_HERO_SCENE = """
<svg class="bl-hero-scene" viewBox="0 0 1200 340" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
<defs>
<linearGradient id="blWall" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="#141829"/>
<stop offset="0.6" stop-color="#262036"/>
<stop offset="1" stop-color="#36262a"/>
</linearGradient>
<linearGradient id="blNight" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="#0b1020"/>
<stop offset="1" stop-color="#2a3557"/>
</linearGradient>
<linearGradient id="blBeam" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#d4dcff" stop-opacity="0.2"/>
<stop offset="1" stop-color="#d4dcff" stop-opacity="0"/>
</linearGradient>
<radialGradient id="blLampGlow" cx="0.5" cy="0.5" r="0.5">
<stop offset="0" stop-color="#ffd8a0" stop-opacity="0.5"/>
<stop offset="0.45" stop-color="#f0a85a" stop-opacity="0.14"/>
<stop offset="1" stop-color="#f0a85a" stop-opacity="0"/>
</radialGradient>
<linearGradient id="blCone" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="#ffd8a0" stop-opacity="0.26"/>
<stop offset="1" stop-color="#ffd8a0" stop-opacity="0"/>
</linearGradient>
<radialGradient id="blVeil" cx="0.5" cy="0.5" r="0.5">
<stop offset="0" stop-color="#110e19" stop-opacity="0.62"/>
<stop offset="1" stop-color="#110e19" stop-opacity="0"/>
</radialGradient>
<linearGradient id="blVelvet" x1="0" y1="0" x2="1" y2="0">
<stop offset="0" stop-color="#2c0f18"/>
<stop offset="0.55" stop-color="#5a2231"/>
<stop offset="1" stop-color="#3a1520"/>
</linearGradient>
<linearGradient id="blBrass" x1="0" y1="0" x2="1" y2="0">
<stop offset="0" stop-color="#8a6a3b"/>
<stop offset="0.5" stop-color="#e6c58a"/>
<stop offset="1" stop-color="#8a6a3b"/>
</linearGradient>
<mask id="blMoonCut">
<circle cx="200" cy="98" r="21" fill="#fff"/>
<circle cx="210" cy="91" r="18" fill="#000"/>
</mask>
</defs>
<rect width="1200" height="340" fill="url(#blWall)"/>
<path d="M78 282 V132 A86 86 0 0 1 250 132 V282 Z" fill="url(#blNight)"/>
<circle cx="200" cy="98" r="44" fill="#f4e7c5" opacity="0.08"/>
<circle cx="200" cy="98" r="21" fill="#f4e7c5" mask="url(#blMoonCut)"/>
<circle class="bl-star" cx="118" cy="118" r="1.6" fill="#f6efd9"/>
<circle class="bl-star" cx="140" cy="84" r="1.1" fill="#f6efd9"/>
<circle class="bl-star" cx="226" cy="150" r="1.3" fill="#f6efd9"/>
<circle class="bl-star" cx="104" cy="196" r="1.0" fill="#f6efd9"/>
<circle class="bl-star" cx="232" cy="222" r="1.4" fill="#f6efd9"/>
<circle class="bl-star" cx="128" cy="244" r="1.1" fill="#f6efd9"/>
<path d="M78 282 V132 A86 86 0 0 1 250 132 V282" fill="none" stroke="#6e573a" stroke-width="7"/>
<path d="M164 48 V282 M78 178 H250" stroke="#6e573a" stroke-width="4"/>
<rect x="64" y="280" width="200" height="9" rx="2" fill="#5b4631"/>
<polygon points="78,289 250,289 560,340 250,340" fill="url(#blBeam)"/>
<path d="M0 0 H58 C40 70 74 150 52 230 C42 270 58 310 50 340 H0 Z" fill="url(#blVelvet)" opacity="0.92"/>
<path d="M18 0 C14 90 30 180 20 340" stroke="#1d0a10" stroke-width="2" fill="none" opacity="0.6"/>
<ellipse cx="44" cy="214" rx="9" ry="5" fill="url(#blBrass)"/>
<rect x="0" y="300" width="1200" height="40" fill="#1f1618"/>
<rect x="0" y="300" width="1200" height="1.2" fill="#e6c58a" opacity="0.35"/>
<ellipse class="bl-glow" cx="1062" cy="150" rx="230" ry="190" fill="url(#blLampGlow)"/>
<polygon class="bl-glow" points="1036,96 1088,96 1150,300 958,300" fill="url(#blCone)"/>
<path d="M1150 300 V78 Q1150 52 1118 52 H1072" fill="none" stroke="url(#blBrass)" stroke-width="4"/>
<ellipse cx="1150" cy="300" rx="22" ry="4" fill="#8a6a3b"/>
<path d="M1044 58 H1080 L1094 96 H1030 Z" fill="#2c4a43"/>
<path d="M1030 96 H1094" stroke="#e6c58a" stroke-width="2"/>
<rect x="898" y="270" width="192" height="30" rx="3" fill="#3a2a4b"/>
<path d="M912 270 V300 M1076 270 V300" stroke="#e6c58a" stroke-width="1.4" opacity="0.7"/>
<rect x="914" y="246" width="166" height="24" rx="3" fill="#5c2a31"/>
<path d="M928 252 H1066" stroke="#e6c58a" stroke-width="1" opacity="0.55"/>
<path d="M928 264 H1066" stroke="#e6c58a" stroke-width="1" opacity="0.55"/>
<rect x="904" y="226" width="178" height="20" rx="3" fill="#1f3c3b"/>
<path d="M1070 226 V246" stroke="#e6c58a" stroke-width="1.4" opacity="0.7"/>
<path d="M1040 246 V262 L1046 257 L1052 262 V246" fill="#b8323f"/>
<ellipse cx="992" cy="224" rx="36" ry="5" fill="#e8dfcd"/>
<path d="M968 194 H1016 V200 C1016 216 1006 222 992 222 C978 222 968 216 968 200 Z" fill="#f0e7d7"/>
<path d="M968 195 H1016" stroke="#d6b479" stroke-width="2"/>
<path d="M1016 200 C1030 200 1030 214 1013 214" fill="none" stroke="#f0e7d7" stroke-width="3"/>
<path class="bl-steam" d="M982 186 C976 176 988 168 982 156" fill="none" stroke="#f4ead8" stroke-width="2" stroke-linecap="round"/>
<path class="bl-steam s2" d="M992 186 C986 174 998 166 992 150" fill="none" stroke="#f4ead8" stroke-width="2" stroke-linecap="round"/>
<path class="bl-steam s3" d="M1002 186 C996 176 1008 168 1002 158" fill="none" stroke="#f4ead8" stroke-width="2" stroke-linecap="round"/>
<circle class="bl-dust" cx="300" cy="300" r="1.4" fill="#e9eeff"/>
<circle class="bl-dust" cx="380" cy="318" r="1.1" fill="#e9eeff"/>
<circle class="bl-dust" cx="440" cy="296" r="1.3" fill="#e9eeff"/>
<circle class="bl-dust" cx="1010" cy="140" r="1.4" fill="#ffe3b5"/>
<circle class="bl-dust" cx="1110" cy="190" r="1.1" fill="#ffe3b5"/>
<circle class="bl-dust" cx="960" cy="200" r="1.2" fill="#ffe3b5"/>
<circle class="bl-dust" cx="1080" cy="250" r="1.5" fill="#ffe3b5"/>
<ellipse cx="600" cy="168" rx="380" ry="150" fill="url(#blVeil)"/>
</svg>
"""


def _integer(value: object, default: int = 0) -> int:
    """CSV 숫자 값을 안전하게 0 이상의 정수로 변환합니다."""
    try:
        return max(0, int(float(value)))
    except (TypeError, ValueError, OverflowError):
        return default


def _format_duration(minutes: int) -> str:
    """분을 읽기 쉬운 시간·분 문자열로 반환합니다."""
    hours, remainder = divmod(max(0, minutes), 60)
    if hours:
        return f"{hours}시간 {remainder}분"
    return f"{remainder}분"


def _today_reading_minutes(sessions, today: date) -> int:
    """오늘 세션 시간과 오늘 진행 중인 타이머 시간을 합산합니다."""
    today_text = today.strftime("%Y-%m-%d")
    today_sessions = sessions.loc[sessions["start_dt"].str[:10] == today_text]
    saved_seconds = sum(
        _integer(value) * 60 for value in today_sessions["minutes"]
    )
    active_book_id = data_store.get_setting("active_timer_book_id", "") or ""
    active_start = data_store.get_setting("active_timer_start", "") or ""
    if active_book_id and active_start:
        try:
            started_at = datetime.strptime(active_start, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            started_at = None
        if started_at is not None and started_at.date() == today:
            saved_seconds += max(
                0,
                int((datetime.now() - started_at).total_seconds()),
            )
    return max(0, round(saved_seconds / 60))


def _year_minutes(sessions, year: int) -> int:
    """세션 시작 연도가 지정 연도인 독서 시간을 분 단위로 합산합니다."""
    year_sessions = sessions.loc[sessions["start_dt"].str[:4] == str(year)]
    return sum(_integer(value) for value in year_sessions["minutes"])


def _month_reading_days(sessions, month: date) -> int:
    """세션 시작 연·월 기준으로 독서한 날짜 수를 반환합니다."""
    month_prefix = month.strftime("%Y-%m")
    dates = sessions.loc[
        sessions["start_dt"].str[:7] == month_prefix, "start_dt"
    ].str[:10]
    return int(dates.nunique())


def _rating_map(ratings) -> dict[str, int]:
    """유효한 책별 별점을 정수 매핑으로 반환합니다."""
    result: dict[str, int] = {}
    for _, rating in ratings.iterrows():
        value = _integer(rating["rating"], -1)
        if 1 <= value <= 5:
            result[str(rating["book_id"])] = value
    return result


def _compact_html(markup: str) -> str:
    """st.markdown이 들여쓰기·빈 줄을 코드 블록으로 해석하지 않도록 압축합니다."""
    return "".join(line.strip() for line in markup.splitlines())


def _render_hero(
    today: date,
    annotations: tuple[tuple[str, str, int, int, bool], ...],
) -> None:
    """밤 창문 장면 위에 여섯 가지 독서 지표와 날짜별 인사말을 표시합니다."""
    message_index = (today.timetuple().tm_yday - 1) % len(DAILY_MESSAGES)
    message = html.escape(DAILY_MESSAGES[message_index], quote=True)
    notes = "".join(
        '<div class="bl-hero-note'
        f'{" is-west" if west else ""}" style="--x:{x}%;--y:{y}%;">'
        '<span class="bl-hero-note-dot"></span>'
        '<span class="bl-hero-note-rule"></span>'
        '<span class="bl-hero-note-copy">'
        f'<span class="bl-hero-note-label">{html.escape(label, quote=True)}</span>'
        f'<span class="bl-hero-note-value">{html.escape(value, quote=True)}</span>'
        "</span></div>"
        for label, value, x, y, west in annotations
    )
    hero_markup = (
        _compact_html(_HERO_STYLE)
        + '<div class="bl-hero">'
        + _compact_html(_HERO_SCENE)
        + '<div class="bl-hero-copy">'
        + '<p class="bl-hero-greeting">안녕하세요, 오늘도 책과 함께해요.</p>'
        + f'<p class="bl-hero-message">{message}</p>'
        + "</div>"
        + f'<div class="bl-hero-annotations">{notes}</div></div>'
    )
    st.markdown(hero_markup, unsafe_allow_html=True)


def _render_year_goal(books, today: date) -> None:
    """공통 연간 목표 계산 결과를 홈의 링 요약으로 표시합니다."""
    goal_value = data_store.get_setting(
        "yearly_goal_books", str(DEFAULT_YEARLY_GOAL)
    )
    goal = _integer(goal_value, DEFAULT_YEARLY_GOAL)
    metrics = calculate_yearly_goal_metrics(books, goal, today)
    section_title("연간 독서 목표")
    with st.container(border=False):
        columns = st.columns([1, 0.7, 1])
        with columns[1]:
            ring(
                metrics.percent,
                f"{metrics.completed_count} / {metrics.goal}권",
                f"{metrics.remaining_books}권 남았어요",
                size=172,
                center_font_size=15,
            )
        st.caption(
            f"{today.year}년 목표 달성률 {metrics.percent:.0f}%"
        )


def _render_reading_books(books) -> None:
    """읽는 중인 책을 최대 세 권의 카드로 표시합니다."""
    section_title("읽는 중")
    reading = books.loc[books["status"] == "읽는 중"].sort_values(
        "start_date",
        ascending=False,
        kind="stable",
    ).head(3)
    if reading.empty:
        st.caption("읽는 중인 책이 없어요.")
        return
    columns = st.columns(len(reading))
    for column, (_, book) in zip(columns, reading.iterrows(), strict=True):
        with column:
            book_card(book.to_dict())


def _render_recently_completed(books, ratings: dict[str, int]) -> None:
    """최근 완독한 책을 최대 여섯 권의 별점 카드로 표시합니다."""
    section_title("최근 완독한 책")
    completed = books.loc[
        (books["status"] == "완독") & (books["finish_date"] != "")
    ].sort_values(
        "finish_date",
        ascending=False,
        kind="stable",
    ).head(6)
    if completed.empty:
        st.caption("완독한 책이 아직 없어요.")
        return

    for start in range(0, len(completed), 3):
        columns = st.columns(3)
        for column, (_, book) in zip(
            columns,
            completed.iloc[start : start + 3].iterrows(),
            strict=False,
        ):
            with column:
                book_card(
                    book.to_dict(),
                    rating=ratings.get(str(book["book_id"])),
                )


def _render_daily_quote(quotes, books, today: date) -> None:
    """날짜의 연중 일수로 고정한 인용 하나를 표시합니다."""
    section_title("오늘의 인용")
    if quotes.empty:
        empty_state("아직 저장한 인용이 없어요.")
        return

    titles = dict(zip(books["book_id"], books["title"], strict=True))
    valid_quotes = quotes.loc[quotes["book_id"].isin(titles)].sort_values(
        "created_at",
        ascending=True,
        kind="stable",
    )
    if valid_quotes.empty:
        empty_state("아직 표시할 수 있는 인용이 없어요.")
        return

    quote_index = (today.timetuple().tm_yday - 1) % len(valid_quotes)
    quote = valid_quotes.iloc[quote_index]
    page = quote["page"] or None
    quote_card(
        quote["text"],
        titles[quote["book_id"]],
        page,
    )


def _render_empty_library_prompt() -> None:
    """책이 없는 사용자에게 첫 책 추가를 안내합니다."""
    empty_state("아직 책이 없어요. ＋ 책 추가로 독서를 기록해 보세요.")
    if st.button("＋ 책 추가로 시작", key="home_start_add_book"):
        from book_dialogs import open_add_book_dialog

        open_add_book_dialog()


def render() -> None:
    """오늘의 메시지와 실제 독서 기록 요약을 대시보드로 표시합니다."""
    page_header("BookLog")
    today = date.today()
    books = data_store.read_table("books")
    sessions = data_store.read_table("sessions")
    ratings = data_store.read_table("ratings")
    quotes = data_store.read_table("quotes")

    reading_count = int((books["status"] == "읽는 중").sum())
    today_minutes = _today_reading_minutes(sessions, today)
    yearly_complete = calculate_yearly_goal_metrics(
        books,
        DEFAULT_YEARLY_GOAL,
        today,
    )
    yearly_minutes = _year_minutes(sessions, today.year)
    monthly_days = _month_reading_days(sessions, today)
    valid_ratings = [
        _integer(value, -1)
        for value in ratings["rating"]
        if 1 <= _integer(value, -1) <= 5
    ]
    average_rating = (
        f"{sum(valid_ratings) / len(valid_ratings):.1f}점"
        if valid_ratings
        else "—"
    )
    annotations = (
        ("TOTAL TIME", _format_duration(yearly_minutes), 17, 29, False),
        ("READING DAYS", f"{monthly_days}일", 20, 64, False),
        ("READING NOW", f"{reading_count}권", 88, 23, True),
        ("TODAY", _format_duration(today_minutes), 86, 41, True),
        ("BOOKS READ", f"{yearly_complete.completed_count}권", 83, 63, True),
        ("AVG. RATING", average_rating, 76, 83, True),
    )
    _render_hero(today, annotations)

    if books.empty:
        _render_empty_library_prompt()

    _render_year_goal(books, today)
    _render_reading_books(books)
    _render_recently_completed(books, _rating_map(ratings))
    _render_daily_quote(quotes, books, today)
