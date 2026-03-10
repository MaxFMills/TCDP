"""Public office hours page — constituents view and book available slots."""

from datetime import date

import streamlit as st

from db.models import OfficeHoursBooking, OfficeHoursSlot, PrecinctChair
from db.session import SessionLocal
from services.calendar_service import generate_booking_ics
from services.security import encrypt_field


def render():
    st.title("🕐 Book Office Hours")
    st.markdown(
        "Meet with your precinct chair! Browse available time slots and book one below."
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

        chair_options = {
            f"Precinct {c.precinct_number} — {c.full_name}": c.id
            for c in active_chairs
        }

        selected_chair = st.selectbox("Select a precinct chair", list(chair_options.keys()))
        chair_id = chair_options[selected_chair]

        chair = db.query(PrecinctChair).get(chair_id)

        # Show chair blurb if available
        if chair.blurb:
            st.markdown(f"*{chair.blurb}*")

        st.markdown("---")

        # ----- Available slots -----
        today_str = date.today().isoformat()
        available_slots = (
            db.query(OfficeHoursSlot)
            .filter(
                OfficeHoursSlot.chair_id == chair_id,
                OfficeHoursSlot.date >= today_str,
                OfficeHoursSlot.is_available == True,
            )
            .order_by(OfficeHoursSlot.date, OfficeHoursSlot.start_time)
            .all()
        )

        # Filter out already-booked slots
        open_slots = [s for s in available_slots if s.booking is None]

        if not open_slots:
            st.info(
                "No available office hours slots right now. "
                "Check back later or contact your chair directly."
            )
            return

        st.subheader("Available Slots")

        slot_options = {
            (
                f"{s.date} | {s.start_time}–{s.end_time}"
                + (f" | {s.location}" if s.location else "")
                + (f" | {s.notes}" if s.notes else "")
            ): s.id
            for s in open_slots
        }

        with st.form("book_slot_form", clear_on_submit=True):
            selected_slot = st.selectbox("Choose a time slot *", list(slot_options.keys()))

            st.subheader("Your Information")
            book_name = st.text_input("Full Name *", placeholder="Jane Doe")
            book_email = st.text_input("Email *", placeholder="jane@example.com")
            book_phone = st.text_input("Phone (optional)", placeholder="(512) 555-1234")
            book_topic = st.text_input(
                "What would you like to discuss?",
                placeholder="Brief topic description",
            )
            book_notes = st.text_area(
                "Additional notes (optional)",
                placeholder="Anything else your chair should know...",
                height=100,
            )

            book_submit = st.form_submit_button("Book Slot", type="primary")

        if book_submit:
            if not book_name or not book_email:
                st.error("Name and email are required.")
            else:
                slot_id = slot_options[selected_slot]
                slot = db.query(OfficeHoursSlot).get(slot_id)

                # Double-check it's still available
                if slot.booking is not None:
                    st.error("Sorry, this slot was just booked by someone else. Please choose another.")
                else:
                    booking = OfficeHoursBooking(
                        slot_id=slot.id,
                        constituent_name=book_name,
                        constituent_email=encrypt_field(book_email),
                        constituent_phone=encrypt_field(book_phone) if book_phone else None,
                        topic=book_topic or None,
                        notes=book_notes or None,
                    )
                    db.add(booking)
                    db.commit()

                    st.success(
                        f"✅ Booked! You're meeting with {chair.full_name} on "
                        f"{slot.date} at {slot.start_time}–{slot.end_time}."
                    )
                    if slot.location:
                        st.info(f"📍 Location: {slot.location}")

                    # Generate .ics download
                    ics_data = generate_booking_ics(slot, booking, chair)
                    st.download_button(
                        "📅 Add to Calendar (.ics)",
                        data=ics_data,
                        file_name=f"office_hours_{slot.date}_{slot.start_time}.ics",
                        mime="text/calendar",
                    )

                    st.markdown(
                        "You'll receive a confirmation if email is configured. "
                        "The chair can see your booking in their dashboard."
                    )

    finally:
        db.close()
