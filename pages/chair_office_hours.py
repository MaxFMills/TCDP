"""Office hours management for precinct chairs — create and manage time slots."""

from datetime import date, datetime, timezone

import streamlit as st

from db.models import OfficeHoursBooking, OfficeHoursSlot, PrecinctChair
from db.session import SessionLocal
from services.calendar_service import generate_booking_ics
from services.security import decrypt_field


def _require_login():
    chair_id = st.session_state.get("chair_id")
    if not chair_id:
        st.warning("Please log in first via the **Chair Login** page.")
        st.stop()
    return chair_id


def render():
    st.title("🕐 Office Hours")
    chair_id = _require_login()

    db = SessionLocal()
    try:
        chair = db.query(PrecinctChair).get(chair_id)
        if not chair:
            st.error("Chair not found.")
            return

        # ----- Stats -----
        today_str = date.today().isoformat()
        upcoming_slots = (
            db.query(OfficeHoursSlot)
            .filter(
                OfficeHoursSlot.chair_id == chair.id,
                OfficeHoursSlot.date >= today_str,
            )
            .order_by(OfficeHoursSlot.date, OfficeHoursSlot.start_time)
            .all()
        )
        booked_count = sum(1 for s in upcoming_slots if s.booking)
        available_count = sum(1 for s in upcoming_slots if not s.booking and s.is_available)

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Upcoming Slots", len(upcoming_slots))
        with col2:
            st.metric("Booked", booked_count)
        with col3:
            st.metric("Available", available_count)

        st.markdown("---")

        # ----- Create new slot -----
        st.subheader("➕ Add Office Hours Slot")

        with st.form("add_slot"):
            col_a, col_b = st.columns(2)
            with col_a:
                slot_date = st.date_input("Date", min_value=date.today())
                slot_start = st.time_input("Start Time")
            with col_b:
                slot_end = st.time_input("End Time")
                slot_location = st.text_input(
                    "Location",
                    placeholder="Coffee shop, Zoom link, etc.",
                )
            slot_notes = st.text_input("Notes (optional)", placeholder="e.g., bilingual available")
            add_submit = st.form_submit_button("Add Slot", type="primary")

        if add_submit:
            if slot_start >= slot_end:
                st.error("End time must be after start time.")
            else:
                new_slot = OfficeHoursSlot(
                    chair_id=chair.id,
                    date=slot_date.isoformat(),
                    start_time=slot_start.strftime("%H:%M"),
                    end_time=slot_end.strftime("%H:%M"),
                    location=slot_location or None,
                    notes=slot_notes or None,
                    is_available=True,
                )
                db.add(new_slot)
                db.commit()
                st.success(
                    f"✅ Slot added: {slot_date.strftime('%b %d, %Y')} "
                    f"{slot_start.strftime('%I:%M %p')}–{slot_end.strftime('%I:%M %p')}"
                )
                st.rerun()

        st.markdown("---")

        # ----- Upcoming slots -----
        st.subheader("📅 Upcoming Slots")

        if not upcoming_slots:
            st.info("No upcoming office hours. Add some above!")
        else:
            for slot in upcoming_slots:
                booking = slot.booking
                if booking:
                    status_icon = "📌"
                    status_text = f"Booked by {booking.constituent_name}"
                elif slot.is_available:
                    status_icon = "🟢"
                    status_text = "Available"
                else:
                    status_icon = "🔴"
                    status_text = "Unavailable"

                header = (
                    f"{status_icon} {slot.date} | "
                    f"{slot.start_time}–{slot.end_time} | "
                    f"{status_text}"
                )

                with st.expander(header):
                    if slot.location:
                        st.markdown(f"**Location:** {slot.location}")
                    if slot.notes:
                        st.markdown(f"**Notes:** {slot.notes}")

                    if booking:
                        st.markdown("---")
                        st.markdown(f"**Booked by:** {booking.constituent_name}")
                        st.markdown(f"**Email:** {decrypt_field(booking.constituent_email)}")
                        if booking.constituent_phone:
                            st.markdown(f"**Phone:** {decrypt_field(booking.constituent_phone)}")
                        if booking.topic:
                            st.markdown(f"**Topic:** {booking.topic}")
                        if booking.notes:
                            st.markdown(f"**Their notes:** {booking.notes}")
                        st.markdown(f"**Status:** {booking.status}")

                        col_x, col_y, col_z = st.columns(3)
                        with col_x:
                            if booking.status == "confirmed":
                                if st.button("Mark Completed", key=f"complete_{slot.id}"):
                                    booking.status = "completed"
                                    db.commit()
                                    st.rerun()
                        with col_y:
                            if booking.status == "confirmed":
                                if st.button("Cancel Booking", key=f"cancel_booking_{slot.id}"):
                                    booking.status = "cancelled"
                                    slot.is_available = True
                                    db.commit()
                                    st.rerun()
                        with col_z:
                            ics_data = generate_booking_ics(slot, booking, chair)
                            st.download_button(
                                "📅 Add to Calendar",
                                data=ics_data,
                                file_name=f"office_hours_{slot.date}_{slot.start_time}.ics",
                                mime="text/calendar",
                                key=f"ics_{slot.id}",
                            )
                    else:
                        col_m, col_n = st.columns(2)
                        with col_m:
                            if slot.is_available:
                                if st.button("Mark Unavailable", key=f"unavail_{slot.id}"):
                                    slot.is_available = False
                                    db.commit()
                                    st.rerun()
                            else:
                                if st.button("Mark Available", key=f"avail_{slot.id}"):
                                    slot.is_available = True
                                    db.commit()
                                    st.rerun()
                        with col_n:
                            if st.button("Delete Slot", key=f"del_slot_{slot.id}"):
                                db.delete(slot)
                                db.commit()
                                st.rerun()

        st.markdown("---")

        # ----- Past slots -----
        with st.expander("📜 Past Office Hours"):
            past_slots = (
                db.query(OfficeHoursSlot)
                .filter(
                    OfficeHoursSlot.chair_id == chair.id,
                    OfficeHoursSlot.date < today_str,
                )
                .order_by(OfficeHoursSlot.date.desc())
                .limit(20)
                .all()
            )
            if not past_slots:
                st.info("No past office hours.")
            else:
                for slot in past_slots:
                    booking = slot.booking
                    who = f" — met with {booking.constituent_name}" if booking else " — no booking"
                    st.markdown(
                        f"- {slot.date} | {slot.start_time}–{slot.end_time}{who}"
                    )

    finally:
        db.close()
