"""Newsletter tool — chairs compose and send bulk updates to opted-in subscribers."""

from datetime import datetime, timezone

import streamlit as st

from db.models import Newsletter, NewsletterSubscriber, PrecinctChair
from db.session import SessionLocal
from services.email_service import send_email


def _require_login():
    chair_id = st.session_state.get("chair_id")
    if not chair_id:
        st.warning("Please log in first via the **Chair Login** page.")
        st.stop()
    return chair_id


def render():
    st.title("📰 Newsletter")
    chair_id = _require_login()

    db = SessionLocal()
    try:
        chair = db.query(PrecinctChair).get(chair_id)
        if not chair:
            st.error("Chair not found.")
            return

        # ----- Subscriber stats -----
        active_subs = (
            db.query(NewsletterSubscriber)
            .filter_by(precinct_chair_id=chair.id, is_active=True)
            .all()
        )

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Active Subscribers", len(active_subs))
        with col2:
            total_sent = (
                db.query(Newsletter)
                .filter_by(author_id=chair.id, sent=True)
                .count()
            )
            st.metric("Newsletters Sent", total_sent)
        with col3:
            drafts = (
                db.query(Newsletter)
                .filter_by(author_id=chair.id, sent=False)
                .count()
            )
            st.metric("Drafts", drafts)

        st.markdown("---")

        # ----- Compose newsletter -----
        st.subheader("✍️ Compose Newsletter")

        with st.form("compose_newsletter"):
            nl_subject = st.text_input("Subject *", placeholder="Monthly update from Precinct...")
            nl_body = st.text_area(
                "Body *",
                placeholder="Write your newsletter content here...",
                height=300,
            )
            col_save, col_send = st.columns(2)
            with col_save:
                save_draft = st.form_submit_button("Save as Draft")
            with col_send:
                send_now = st.form_submit_button("Send Now", type="primary")

        if save_draft or send_now:
            if not nl_subject or not nl_body:
                st.error("Subject and body are required.")
            else:
                newsletter = Newsletter(
                    author_id=chair.id,
                    subject=nl_subject,
                    body=nl_body,
                    sent=False,
                )
                db.add(newsletter)
                db.commit()
                db.refresh(newsletter)

                if send_now:
                    _send_newsletter(db, newsletter, active_subs, chair)
                else:
                    st.success("Draft saved!")
                    st.rerun()

        st.markdown("---")

        # ----- Drafts -----
        st.subheader("📝 Drafts")
        draft_newsletters = (
            db.query(Newsletter)
            .filter_by(author_id=chair.id, sent=False)
            .order_by(Newsletter.created_at.desc())
            .all()
        )

        if not draft_newsletters:
            st.info("No drafts.")
        else:
            for nl in draft_newsletters:
                with st.expander(f"📝 {nl.subject} ({nl.created_at.strftime('%Y-%m-%d')})"):
                    st.markdown(nl.body)
                    col_a, col_b, col_c = st.columns(3)
                    with col_a:
                        if st.button("Send", key=f"send_{nl.id}"):
                            _send_newsletter(db, nl, active_subs, chair)
                    with col_b:
                        if st.button("Delete Draft", key=f"del_draft_{nl.id}"):
                            db.delete(nl)
                            db.commit()
                            st.rerun()

        st.markdown("---")

        # ----- Sent newsletters -----
        st.subheader("📤 Sent Newsletters")
        sent_newsletters = (
            db.query(Newsletter)
            .filter_by(author_id=chair.id, sent=True)
            .order_by(Newsletter.sent_at.desc())
            .all()
        )

        if not sent_newsletters:
            st.info("No newsletters sent yet.")
        else:
            for nl in sent_newsletters:
                with st.expander(
                    f"✅ {nl.subject} — sent {nl.sent_at.strftime('%Y-%m-%d %H:%M')} "
                    f"to {nl.recipient_count} subscriber(s)"
                ):
                    st.markdown(nl.body)

        st.markdown("---")

        # ----- Manage subscribers -----
        st.subheader("👥 Subscribers")

        if not active_subs:
            st.info(
                "No subscribers yet. Share your subscribe link with constituents — "
                "they can also subscribe via the **Subscribe to Newsletter** page."
            )
        else:
            for sub in active_subs:
                st.markdown(f"- **{sub.name or 'Anonymous'}** — {sub.email}")

        st.markdown("---")
        st.caption(
            "Constituents can subscribe via the **Subscribe to Newsletter** page "
            "in the sidebar navigation."
        )

    finally:
        db.close()


def _send_newsletter(db, newsletter, subscribers, chair):
    """Send a newsletter to all active subscribers."""
    if not subscribers:
        st.warning("No active subscribers to send to.")
        return

    success_count = 0
    for sub in subscribers:
        body_html = f"""
        <h2>{newsletter.subject}</h2>
        <p><em>From {chair.full_name}, Precinct {chair.precinct_number or '?'}</em></p>
        <hr>
        {newsletter.body}
        <hr>
        <p style="font-size: 0.8em; color: #888;">
            You received this because you subscribed to updates from your
            precinct chair. To unsubscribe, visit the TCDP tool.
        </p>
        """
        sent = send_email(sub.email, newsletter.subject, body_html)
        if sent:
            success_count += 1

    newsletter.sent = True
    newsletter.sent_at = datetime.now(timezone.utc)
    newsletter.recipient_count = len(subscribers)
    db.commit()

    st.success(
        f"✅ Newsletter sent to {len(subscribers)} subscriber(s)! "
        f"({success_count} email(s) delivered — others queued or SMTP not configured)"
    )
    st.rerun()
