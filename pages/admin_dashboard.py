"""Admin dashboard — onboarding, offboarding, mover, rehire, and management."""

from datetime import datetime, timezone

import streamlit as st

from db.models import (
    DistributionList,
    EmailForwarding,
    PrecinctChair,
    Topic,
    distribution_list_members,
)
from db.session import SessionLocal
from services.email_service import remove_forwarding, setup_forwarding
from services.security import decrypt_field, encrypt_field, hash_password, verify_password

ADMIN_PASSWORD_ENV = "TCDP_ADMIN_PASSWORD"


def _require_admin():
    """Gate the admin dashboard behind a password."""
    import os
    admin_pw = os.environ.get(ADMIN_PASSWORD_ENV)
    if not admin_pw:
        st.error(
            "Admin password not configured. Set `TCDP_ADMIN_PASSWORD` in your `.env` file."
        )
        st.stop()

    if st.session_state.get("admin_authenticated"):
        return

    with st.form("admin_login"):
        st.subheader("🔒 Admin Authentication Required")
        entered = st.text_input("Admin Password", type="password")
        submitted = st.form_submit_button("Authenticate", type="primary")

    if submitted:
        if entered == admin_pw:
            st.session_state["admin_authenticated"] = True
            st.rerun()
        else:
            st.error("Invalid admin password.")

    st.stop()


def render():
    st.title("⚙️ Admin Dashboard")
    st.caption("Manage precinct chairs, topics, and distribution lists.")

    _require_admin()

    tab_chairs, tab_onboard, tab_offboard, tab_mover, tab_rehire, tab_topics, tab_distro = st.tabs([
        "All Chairs",
        "Onboard",
        "Offboard",
        "Mover",
        "Rehire",
        "Topics",
        "Distribution Lists",
    ])

    db = SessionLocal()
    try:
        # ==================================================================
        # TAB: All Chairs
        # ==================================================================
        with tab_chairs:
            st.subheader("Active Precinct Chairs")
            active_chairs = (
                db.query(PrecinctChair)
                .filter_by(is_active=True)
                .order_by(PrecinctChair.precinct_number)
                .all()
            )
            if active_chairs:
                for chair in active_chairs:
                    st.markdown(
                        f"- **{chair.full_name}** — Precinct {chair.precinct_number or 'Unassigned'} "
                        f"| {chair.personal_email} | {decrypt_field(chair.phone) if chair.phone else 'No phone'}"
                    )
            else:
                st.info("No active precinct chairs.")

            st.markdown("---")
            st.subheader("Archived Precinct Chairs")
            archived_chairs = (
                db.query(PrecinctChair)
                .filter_by(is_active=False)
                .order_by(PrecinctChair.last_name)
                .all()
            )
            if archived_chairs:
                for chair in archived_chairs:
                    st.markdown(
                        f"- **{chair.full_name}** — formerly Precinct {chair.precinct_number or '?'} "
                        f"| archived {chair.archived_at.strftime('%Y-%m-%d') if chair.archived_at else 'N/A'}"
                    )
            else:
                st.info("No archived chairs.")

        # ==================================================================
        # TAB: Onboard
        # ==================================================================
        with tab_onboard:
            st.subheader("Onboard New Precinct Chair")
            st.markdown(
                "Fill in the new chair's information. This will create their account, "
                "set up email forwarding, and add them to the system."
            )

            with st.form("onboard_form"):
                col1, col2 = st.columns(2)
                with col1:
                    ob_first = st.text_input("First Name *")
                    ob_last = st.text_input("Last Name *")
                    ob_email = st.text_input("Personal Email *")
                with col2:
                    ob_phone = st.text_input("Phone Number")
                    ob_precinct = st.text_input("Precinct Number *")
                    ob_precinct_email = st.text_input(
                        "Precinct Email Address",
                        help="The auto-forwarding precinct email (e.g., precinct123@tcdp.org)",
                    )

                ob_password = st.text_input("Initial Password *", type="password")
                ob_blurb = st.text_area("Bio / Blurb (optional)")
                ob_submit = st.form_submit_button("Onboard Chair", type="primary")

            if ob_submit:
                if not all([ob_first, ob_last, ob_email, ob_precinct, ob_password]):
                    st.error("Please fill in all required fields.")
                else:
                    # Check for existing active chair in precinct
                    existing = (
                        db.query(PrecinctChair)
                        .filter_by(precinct_number=ob_precinct, is_active=True)
                        .first()
                    )
                    if existing:
                        st.error(
                            f"Precinct {ob_precinct} already has an active chair: "
                            f"{existing.full_name}. Offboard them first."
                        )
                    else:
                        new_chair = PrecinctChair(
                            first_name=ob_first,
                            last_name=ob_last,
                            personal_email=ob_email,
                            phone=encrypt_field(ob_phone) if ob_phone else None,
                            precinct_number=ob_precinct,
                            precinct_email=ob_precinct_email or None,
                            blurb=ob_blurb or None,
                            password_hash=hash_password(ob_password),
                            is_active=True,
                        )
                        db.add(new_chair)
                        db.commit()
                        db.refresh(new_chair)

                        # Set up email forwarding
                        if ob_precinct_email:
                            setup_forwarding(ob_precinct_email, ob_email, new_chair.id)

                        st.success(
                            f"✅ {new_chair.full_name} onboarded as chair of "
                            f"Precinct {ob_precinct}!"
                        )

        # ==================================================================
        # TAB: Offboard
        # ==================================================================
        with tab_offboard:
            st.subheader("Offboard Precinct Chair")
            st.markdown(
                "Archives the chair's profile and decouples all mappings "
                "(email forwarding, distribution lists, precinct assignment). "
                "**Data is preserved, not deleted.**"
            )

            active_chairs = (
                db.query(PrecinctChair)
                .filter_by(is_active=True)
                .order_by(PrecinctChair.precinct_number)
                .all()
            )
            if not active_chairs:
                st.info("No active chairs to offboard.")
            else:
                chair_options = {
                    f"{c.full_name} (Precinct {c.precinct_number})": c.id
                    for c in active_chairs
                }
                selected = st.selectbox("Select chair to offboard", list(chair_options.keys()))

                if st.button("Offboard Selected Chair", type="primary"):
                    chair_id = chair_options[selected]
                    chair = db.query(PrecinctChair).get(chair_id)

                    # Deactivate email forwarding
                    if chair.precinct_email:
                        remove_forwarding(chair.precinct_email)

                    # Remove from distribution lists
                    chair.distribution_lists.clear()

                    # Archive
                    chair.is_active = False
                    chair.archived_at = datetime.now(timezone.utc)

                    db.commit()
                    st.success(
                        f"✅ {chair.full_name} has been offboarded. "
                        f"Profile archived, email forwarding deactivated, "
                        f"distribution list memberships removed."
                    )

        # ==================================================================
        # TAB: Mover (chair moves to a different precinct)
        # ==================================================================
        with tab_mover:
            st.subheader("Move Chair to Different Precinct")
            st.markdown(
                "Reassigns a chair to a new precinct. Updates email forwarding "
                "and precinct mappings."
            )

            active_chairs = (
                db.query(PrecinctChair)
                .filter_by(is_active=True)
                .order_by(PrecinctChair.precinct_number)
                .all()
            )
            if not active_chairs:
                st.info("No active chairs to move.")
            else:
                chair_options = {
                    f"{c.full_name} (Precinct {c.precinct_number})": c.id
                    for c in active_chairs
                }

                with st.form("mover_form"):
                    selected = st.selectbox("Select chair to move", list(chair_options.keys()))
                    new_precinct = st.text_input("New Precinct Number *")
                    new_precinct_email = st.text_input(
                        "New Precinct Email (optional)",
                        help="Leave blank to keep current precinct email.",
                    )
                    move_submit = st.form_submit_button("Move Chair", type="primary")

                if move_submit:
                    if not new_precinct:
                        st.error("New precinct number is required.")
                    else:
                        chair_id = chair_options[selected]
                        chair = db.query(PrecinctChair).get(chair_id)

                        # Check if target precinct already has a chair
                        conflict = (
                            db.query(PrecinctChair)
                            .filter_by(precinct_number=new_precinct, is_active=True)
                            .filter(PrecinctChair.id != chair.id)
                            .first()
                        )
                        if conflict:
                            st.error(
                                f"Precinct {new_precinct} already has an active chair: "
                                f"{conflict.full_name}."
                            )
                        else:
                            old_precinct = chair.precinct_number

                            # Update forwarding if precinct email changes
                            if new_precinct_email and new_precinct_email != chair.precinct_email:
                                if chair.precinct_email:
                                    remove_forwarding(chair.precinct_email)
                                setup_forwarding(new_precinct_email, chair.personal_email, chair.id)
                                chair.precinct_email = new_precinct_email

                            chair.precinct_number = new_precinct
                            db.commit()

                            st.success(
                                f"✅ {chair.full_name} moved from Precinct {old_precinct} "
                                f"to Precinct {new_precinct}."
                            )

        # ==================================================================
        # TAB: Rehire (unarchive a former chair)
        # ==================================================================
        with tab_rehire:
            st.subheader("Rehire Former Precinct Chair")
            st.markdown(
                "Reactivates an archived chair's profile and reassigns them to a precinct."
            )

            archived_chairs = (
                db.query(PrecinctChair)
                .filter_by(is_active=False)
                .order_by(PrecinctChair.last_name)
                .all()
            )
            if not archived_chairs:
                st.info("No archived chairs available for rehire.")
            else:
                chair_options = {
                    f"{c.full_name} (formerly Precinct {c.precinct_number or '?'})": c.id
                    for c in archived_chairs
                }

                with st.form("rehire_form"):
                    selected = st.selectbox("Select former chair", list(chair_options.keys()))
                    rh_precinct = st.text_input("Assign to Precinct *")
                    rh_precinct_email = st.text_input("Precinct Email (optional)")
                    rh_new_password = st.text_input(
                        "New Password (leave blank to keep old)",
                        type="password",
                    )
                    rehire_submit = st.form_submit_button("Rehire Chair", type="primary")

                if rehire_submit:
                    if not rh_precinct:
                        st.error("Precinct number is required.")
                    else:
                        chair_id = chair_options[selected]
                        chair = db.query(PrecinctChair).get(chair_id)

                        # Check for conflict
                        conflict = (
                            db.query(PrecinctChair)
                            .filter_by(precinct_number=rh_precinct, is_active=True)
                            .first()
                        )
                        if conflict:
                            st.error(
                                f"Precinct {rh_precinct} already has an active chair: "
                                f"{conflict.full_name}."
                            )
                        else:
                            chair.is_active = True
                            chair.archived_at = None
                            chair.precinct_number = rh_precinct

                            if rh_precinct_email:
                                chair.precinct_email = rh_precinct_email
                                setup_forwarding(rh_precinct_email, chair.personal_email, chair.id)

                            if rh_new_password:
                                chair.password_hash = hash_password(rh_new_password)

                            db.commit()

                            st.success(
                                f"✅ {chair.full_name} has been rehired and assigned to "
                                f"Precinct {rh_precinct}. Profile unarchived."
                            )

        # ==================================================================
        # TAB: Topics
        # ==================================================================
        with tab_topics:
            st.subheader("Manage Topics")

            topics = db.query(Topic).order_by(Topic.name).all()
            for topic in topics:
                status = "🟢" if topic.is_active else "🔴"
                st.markdown(f"- {status} **{topic.name}** — {topic.description or ''}")

            st.markdown("---")
            with st.form("add_topic"):
                t_name = st.text_input("New Topic Name")
                t_desc = st.text_input("Description")
                t_submit = st.form_submit_button("Add Topic")

            if t_submit and t_name:
                existing = db.query(Topic).filter_by(name=t_name).first()
                if existing:
                    st.error("Topic already exists.")
                else:
                    topic = Topic(name=t_name, description=t_desc or None)
                    db.add(topic)
                    db.flush()
                    # Auto-create distribution list
                    dl = DistributionList(name=f"{t_name} Distribution List", topic_id=topic.id)
                    db.add(dl)
                    db.commit()
                    st.success(f"Topic '{t_name}' added with distribution list.")
                    st.rerun()

        # ==================================================================
        # TAB: Distribution Lists
        # ==================================================================
        with tab_distro:
            st.subheader("Manage Distribution Lists")

            dist_lists = db.query(DistributionList).order_by(DistributionList.name).all()
            active_chairs = (
                db.query(PrecinctChair)
                .filter_by(is_active=True)
                .order_by(PrecinctChair.last_name)
                .all()
            )

            for dl in dist_lists:
                with st.expander(f"📋 {dl.name} ({len(dl.members)} members)"):
                    if dl.topic:
                        st.markdown(f"**Topic:** {dl.topic.name}")
                    if dl.email:
                        st.markdown(f"**List email:** {dl.email}")

                    st.markdown("**Current members:**")
                    if dl.members:
                        for m in dl.members:
                            st.markdown(f"- {m.full_name} (Precinct {m.precinct_number})")
                    else:
                        st.caption("No members yet.")

                    # Add member
                    available = [c for c in active_chairs if c not in dl.members]
                    if available:
                        chair_map = {
                            f"{c.full_name} (Precinct {c.precinct_number})": c
                            for c in available
                        }
                        selected_chair_name = st.selectbox(
                            "Add member",
                            list(chair_map.keys()),
                            key=f"add_member_{dl.id}",
                        )
                        if st.button("Add", key=f"add_btn_{dl.id}"):
                            dl.members.append(chair_map[selected_chair_name])
                            db.commit()
                            st.success(f"Added {selected_chair_name} to {dl.name}")
                            st.rerun()

    finally:
        db.close()
