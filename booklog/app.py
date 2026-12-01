"""BookLog Streamlit 앱의 진입점입니다."""

from datetime import datetime

import streamlit as st

from data_store import init_data, make_backup_zip, restore_backup_zip
from theme import apply_theme
from views import calendar_view, goal, home, recommend, report, review, shelf, timer

st.set_page_config(
    page_title="BookLog · 나의 독서 기록",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_theme()
init_data()

with st.sidebar:
    st.markdown(
        '<div class="booklog-logo">BookLog</div>'
        '<div class="booklog-logo-subtitle">나의 독서 기록</div>',
        unsafe_allow_html=True,
    )

if hasattr(st, "navigation") and hasattr(st, "Page"):
    pages = [
        st.Page(home.render, title="홈", icon=":material/home:", url_path="home", default=True),
        st.Page(shelf.render, title="책장", icon=":material/menu_book:", url_path="shelf"),
        st.Page(review.render, title="리뷰", icon=":material/rate_review:", url_path="review"),
        st.Page(timer.render, title="타이머", icon=":material/timer:", url_path="timer"),
        st.Page(
            calendar_view.render,
            title="캘린더",
            icon=":material/calendar_month:",
            url_path="calendar",
        ),
        st.Page(goal.render, title="목표", icon=":material/flag:", url_path="goal"),
        st.Page(
            recommend.render,
            title="추천",
            icon=":material/auto_awesome:",
            url_path="recommend",
        ),
        st.Page(
            report.render,
            title="연말 결산",
            icon=":material/auto_graph:",
            url_path="report",
        ),
    ]
    current_page = st.navigation(pages, position="sidebar")
else:
    view_functions = {
        "홈": home.render,
        "책장": shelf.render,
        "리뷰": review.render,
        "타이머": timer.render,
        "캘린더": calendar_view.render,
        "목표": goal.render,
        "추천": recommend.render,
        "연말 결산": report.render,
    }
    selected = st.sidebar.radio("메뉴", list(view_functions))
    current_page = view_functions[selected]

with st.sidebar:
    with st.expander("데이터 백업/복원"):
        today = datetime.now().strftime("%Y%m%d")
        st.download_button(
            "백업 ZIP 다운로드",
            data=make_backup_zip(),
            file_name=f"booklog_backup_{today}.zip",
            mime="application/zip",
            use_container_width=True,
        )
        uploaded_backup = st.file_uploader(
            "복원할 백업 ZIP", type=["zip"], key="booklog_backup_upload"
        )
        confirmed = st.checkbox("현재 데이터를 덮어쓰는 것에 동의합니다")
        if st.button(
            "백업 복원",
            disabled=uploaded_backup is None or not confirmed,
            use_container_width=True,
        ):
            success, message = restore_backup_zip(uploaded_backup.getvalue())
            if success:
                st.success(message)
            else:
                st.error(message)

if hasattr(current_page, "run"):
    current_page.run()
else:
    current_page()
