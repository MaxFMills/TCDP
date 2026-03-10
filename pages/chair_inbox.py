"""Precinct chair inbox — view messages from citizens and distribution lists."""

import streamlit as st

from db.models import DistributionList, Message, PrecinctChair
from db.session import SessionLocal
from services.security import decrypt_field


def _require_login():
    chair_id = st.session_state.get("chair_id")
    if not chair_id:
        st.warning("Please log in first via the **Chair Login** page.")
        st.stop()
    return chair_id


def render():
    st.title("📥 Inbox")
    chair_id = _require_login()

    db = SessionLocal()
    try:
        chair = db.query(PrecinctChair).get(chair_id)
        if not chair:
            st.error("Chair not found.")
            return

        # ----- Filter tabs -----
        tab_direct, tab_distro, tab_all = st.tabs(
            ["Direct Messages", "Distribution List", "All Messages"]
        )

        # Direct messages (sent specifically to this chair)
        direct_messages = (
            db.query(Message)
            .filter_by(precinct_chair_id=chair.id)
            .order_by(Message.created_at.desc())
            .all()
        )

        # Distribution list messages (from lists this chair belongs to)
        dist_list_ids = [dl.id for dl in chair.distribution_lists]
        distro_messages = []
        if dist_list_ids:
            dist_topic_ids = [
                dl.topic_id
                for dl in db.query(DistributionList)
                .filter(DistributionList.id.in_(dist_list_ids))
                .all()
                if dl.topic_id
            ]
            if dist_topic_ids:
                distro_messages = (
                    db.query(Message)
                    .filter(Message.topic_id.in_(dist_topic_ids))
                    .order_by(Message.created_at.desc())
                    .all()
                )

        # Combine and deduplicate for "all"
        all_msg_ids = set()
        all_messages = []
        for msg in direct_messages + distro_messages:
            if msg.id not in all_msg_ids:
                all_msg_ids.add(msg.id)
                all_messages.append(msg)
        all_messages.sort(key=lambda m: m.created_at, reverse=True)

        def _display_messages(messages):
            if not messages:
                st.info("No messages.")
                return

            unread_count = sum(1 for m in messages if not m.is_read)
            if unread_count:
                st.markdown(f"**{unread_count} unread message(s)**")

            for msg in messages:
                read_icon = "📩" if not msg.is_read else "📧"
                topic_name = msg.topic.name if msg.topic else "N/A"
                header = (
                    f"{read_icon} **{msg.subject or '(No subject)'}** — "
                    f"from {msg.sender_name} · {topic_name} · "
                    f"{msg.created_at.strftime('%Y-%m-%d %H:%M')}"
                )

                with st.expander(header):
                    st.markdown(f"**From:** {msg.sender_name}")
                    st.markdown(f"**Contact:** {msg.sender_contact_method} — {decrypt_field(msg.sender_contact_info)}")
                    st.markdown(f"**Address:** {decrypt_field(msg.sender_address)}")
                    st.markdown(f"**Topic:** {topic_name}")
                    if msg.resolved_precinct:
                        st.markdown(f"**Precinct:** {msg.resolved_precinct}")
                    st.markdown("---")
                    st.markdown(msg.body)

                    if not msg.is_read:
                        if st.button("Mark as read", key=f"read_{msg.id}"):
                            msg.is_read = True
                            db.commit()
                            st.rerun()

        with tab_direct:
            st.subheader("Messages sent directly to you")
            _display_messages(direct_messages)

        with tab_distro:
            st.subheader("Messages from your distribution lists")
            if not dist_list_ids:
                st.info("You're not a member of any distribution lists yet.")
            else:
                list_names = [dl.name for dl in chair.distribution_lists]
                st.markdown(f"Your lists: {', '.join(list_names)}")
                _display_messages(distro_messages)

        with tab_all:
            st.subheader("All messages")
            _display_messages(all_messages)

    finally:
        db.close()
