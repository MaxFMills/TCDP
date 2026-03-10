"""Simple precinct chair login page."""

import hashlib

import streamlit as st

from db.models import PrecinctChair
from db.session import SessionLocal


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def render():
    st.title("🔐 Precinct Chair Login")

    if st.session_state.get("chair_id"):
        chair_id = st.session_state["chair_id"]
        db = SessionLocal()
        try:
            chair = db.query(PrecinctChair).get(chair_id)
            if chair:
                st.success(f"Logged in as **{chair.full_name}** (Precinct {chair.precinct_number})")
                if st.button("Log out"):
                    del st.session_state["chair_id"]
                    st.rerun()
                return
        finally:
            db.close()

    with st.form("login_form"):
        email = st.text_input("Email", placeholder="your.email@example.com")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log In", type="primary")

    if submitted:
        if not email or not password:
            st.error("Please enter both email and password.")
            return

        db = SessionLocal()
        try:
            chair = (
                db.query(PrecinctChair)
                .filter_by(personal_email=email, is_active=True)
                .first()
            )
            if chair and chair.password_hash == _hash_password(password):
                st.session_state["chair_id"] = chair.id
                st.success(f"Welcome, {chair.full_name}!")
                st.rerun()
            else:
                st.error("Invalid email or password.")
        finally:
            db.close()

    st.markdown("---")
    st.caption("Contact your county party admin if you need login credentials.")
