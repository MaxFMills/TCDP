"""Citizen contact form — public-facing page."""

import streamlit as st

from db.models import DistributionList, Message, PrecinctChair, Topic
from db.session import SessionLocal
from services.email_service import notify_distribution_list, notify_precinct_chair
from services.precinct_lookup import lookup_precinct
from services.security import encrypt_field


def render():
    st.title("📬 Contact Your Precinct Chair")
    st.markdown(
        "Use this form to send a message to your Travis County Democratic Party "
        "precinct chair. Your message will be routed based on your address."
    )

    db = SessionLocal()

    try:
        topics = db.query(Topic).filter_by(is_active=True).order_by(Topic.name).all()
        topic_options = {t.name: t.id for t in topics}

        with st.form("citizen_contact_form", clear_on_submit=True):
            anonymous = st.checkbox(
                "Send anonymously",
                help="Your name, contact info, and address will not be shared.",
            )

            name = ""
            contact_method = "email"
            contact_info = ""
            address = ""

            if not anonymous:
                st.subheader("Your Information")

                name = st.text_input("Full Name *", placeholder="Jane Doe")

                contact_method = st.selectbox(
                    "Preferred Contact Method *",
                    ["email", "phone", "mail"],
                    format_func=lambda x: x.capitalize(),
                )

                if contact_method == "email":
                    contact_info = st.text_input("Email Address *", placeholder="jane@example.com")
                elif contact_method == "phone":
                    contact_info = st.text_input("Phone Number *", placeholder="(512) 555-1234")
                else:
                    contact_info = st.text_area("Mailing Address *", placeholder="123 Main St, Austin, TX 78701")

                address = st.text_area(
                    "Your Home Address *",
                    placeholder="123 Main St, Austin, TX 78701",
                    help="Used to determine your precinct. Your address is not shared publicly.",
                )

            st.subheader("Your Message")

            selected_topic = st.selectbox("Topic *", list(topic_options.keys()))

            subject = st.text_input("Subject", placeholder="Brief description of your concern")

            body = st.text_area(
                "Message *",
                placeholder="Tell your precinct chair what's on your mind...",
                height=200,
            )

            submitted = st.form_submit_button("Send Message", type="primary")

        if submitted:
            # Validate required fields
            if not anonymous and not all([name, contact_info, address, body]):
                st.error("Please fill in all required fields (marked with *).")
                return
            if not body:
                st.error("Please enter a message.")
                return

            if anonymous:
                name = "Anonymous"
                contact_method = "email"
                contact_info = "anonymous"
                address = ""

            # Look up precinct from address
            precinct = lookup_precinct(address)

            # Find precinct chair
            chair = None
            if precinct:
                chair = (
                    db.query(PrecinctChair)
                    .filter_by(precinct_number=precinct, is_active=True)
                    .first()
                )

            topic_id = topic_options.get(selected_topic)
            topic_obj = db.query(Topic).get(topic_id) if topic_id else None

            # Create message record (encrypt PII at rest)
            msg = Message(
                sender_name=name,
                sender_contact_method=contact_method,
                sender_contact_info=encrypt_field(contact_info),
                sender_address=encrypt_field(address),
                precinct_chair_id=chair.id if chair else None,
                topic_id=topic_id,
                resolved_precinct=precinct,
                subject=subject or None,
                body=body,
            )
            db.add(msg)
            db.commit()
            db.refresh(msg)

            # Send notifications
            email_sent = False
            if chair:
                email_sent = notify_precinct_chair(chair, msg)

            # Also notify distribution list for the topic
            if topic_obj and topic_obj.distribution_list:
                notify_distribution_list(topic_obj.distribution_list, msg)

            # Feedback
            st.success("✅ Your message has been submitted! Thank you for reaching out.")
            if precinct:
                st.info(f"Your precinct: **{precinct}**")
                if chair:
                    st.info(f"Routed to: **{chair.full_name}** (Precinct {precinct})")
                else:
                    st.warning(
                        "No active precinct chair found for your precinct. "
                        "Your message has been saved and will be delivered when a chair is assigned."
                    )
            else:
                st.warning(
                    "We couldn't determine your precinct from the address provided. "
                    "Your message has been saved and an admin will route it manually."
                )

    finally:
        db.close()
