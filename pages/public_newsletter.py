"""Public newsletter subscribe/unsubscribe page for constituents."""

from datetime import datetime, timezone

import streamlit as st

from db.models import NewsletterSubscriber, PrecinctChair
from db.session import SessionLocal


def render():
    st.title("📰 Subscribe to Newsletter")
    st.markdown(
        "Stay informed! Subscribe to receive updates from your precinct chair."
    )

    db = SessionLocal()
    try:
        active_chairs = (
            db.query(PrecinctChair)
            .filter_by(is_active=True)
            .order_by(PrecinctChair.precinct_number)
            .all()
        )

        if not active_chairs:
            st.info("No active precinct chairs at this time.")
            return

        tab_subscribe, tab_unsubscribe = st.tabs(["Subscribe", "Unsubscribe"])

        with tab_subscribe:
            chair_options = {
                f"Precinct {c.precinct_number} — {c.full_name}": c.id
                for c in active_chairs
            }

            with st.form("subscribe_form", clear_on_submit=True):
                selected_chair = st.selectbox(
                    "Select your precinct chair *",
                    list(chair_options.keys()),
                )
                sub_name = st.text_input("Your Name", placeholder="Jane Doe")
                sub_email = st.text_input("Your Email *", placeholder="jane@example.com")
                submitted = st.form_submit_button("Subscribe", type="primary")

            if submitted:
                if not sub_email:
                    st.error("Email is required.")
                else:
                    chair_id = chair_options[selected_chair]

                    # Check if already subscribed
                    existing = (
                        db.query(NewsletterSubscriber)
                        .filter_by(
                            precinct_chair_id=chair_id,
                            email=sub_email,
                            is_active=True,
                        )
                        .first()
                    )
                    if existing:
                        st.info("You're already subscribed to this chair's newsletter!")
                    else:
                        # Reactivate if previously unsubscribed
                        inactive = (
                            db.query(NewsletterSubscriber)
                            .filter_by(
                                precinct_chair_id=chair_id,
                                email=sub_email,
                                is_active=False,
                            )
                            .first()
                        )
                        if inactive:
                            inactive.is_active = True
                            inactive.unsubscribed_at = None
                            inactive.name = sub_name or inactive.name
                            db.commit()
                        else:
                            sub = NewsletterSubscriber(
                                precinct_chair_id=chair_id,
                                email=sub_email,
                                name=sub_name or None,
                            )
                            db.add(sub)
                            db.commit()

                        st.success("✅ Subscribed! You'll receive newsletters from your precinct chair.")

        with tab_unsubscribe:
            with st.form("unsubscribe_form", clear_on_submit=True):
                unsub_email = st.text_input("Your Email *", placeholder="jane@example.com")
                unsub_submit = st.form_submit_button("Unsubscribe")

            if unsub_submit:
                if not unsub_email:
                    st.error("Email is required.")
                else:
                    subs = (
                        db.query(NewsletterSubscriber)
                        .filter_by(email=unsub_email, is_active=True)
                        .all()
                    )
                    if not subs:
                        st.info("No active subscriptions found for this email.")
                    else:
                        for sub in subs:
                            sub.is_active = False
                            sub.unsubscribed_at = datetime.now(timezone.utc)
                        db.commit()
                        st.success(
                            f"✅ Unsubscribed from {len(subs)} newsletter(s). "
                            "You can resubscribe at any time."
                        )

    finally:
        db.close()
