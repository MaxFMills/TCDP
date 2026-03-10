"""TCDP — Travis County Democratic Party Precinct Chair Tool

Main Streamlit application entry point.
"""

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from db.session import init_db
from db.seed import seed

# Initialize database and seed defaults on first run
init_db()
seed()

# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="TCDP Precinct Chair Tool",
    page_icon="🗳️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Navigation
# ---------------------------------------------------------------------------

PAGES = {
    "Contact Your Precinct Chair": "pages.contact_form",
    "Chair Login": "pages.chair_login",
    "Chair Profile": "pages.chair_profile",
    "Chair Inbox": "pages.chair_inbox",
    "Admin Dashboard": "pages.admin_dashboard",
}

st.sidebar.title("🗳️ TCDP")
st.sidebar.markdown("Travis County Democratic Party")
st.sidebar.markdown("---")

selection = st.sidebar.radio("Navigate", list(PAGES.keys()))

# Import and run the selected page
if selection == "Contact Your Precinct Chair":
    from pages.contact_form import render
    render()
elif selection == "Chair Login":
    from pages.chair_login import render
    render()
elif selection == "Chair Profile":
    from pages.chair_profile import render
    render()
elif selection == "Chair Inbox":
    from pages.chair_inbox import render
    render()
elif selection == "Admin Dashboard":
    from pages.admin_dashboard import render
    render()
