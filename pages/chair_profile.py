"""Precinct chair profile management — social-media-style profile with posts/RSS."""

import os

import streamlit as st

from db.models import Post, PrecinctChair
from db.session import SessionLocal
from services.rss_service import generate_feed_for_chair
from services.security import decrypt_field, encrypt_field
from services.social_service import SUPPORTED_PLATFORMS, sync_post_to_all

UPLOAD_DIR = "uploads/profile_pics"


def _ensure_upload_dir():
    os.makedirs(UPLOAD_DIR, exist_ok=True)


def _require_login():
    chair_id = st.session_state.get("chair_id")
    if not chair_id:
        st.warning("Please log in first via the **Chair Login** page.")
        st.stop()
    return chair_id


def render():
    st.title("👤 My Profile")
    chair_id = _require_login()

    db = SessionLocal()
    try:
        chair = db.query(PrecinctChair).get(chair_id)
        if not chair:
            st.error("Chair not found.")
            return

        # ----- Profile Card -----
        col1, col2 = st.columns([1, 3])
        with col1:
            if chair.profile_pic_path and os.path.exists(chair.profile_pic_path):
                st.image(chair.profile_pic_path, width=180)
            else:
                st.markdown("🖼️ *No profile picture*")

        with col2:
            st.subheader(chair.full_name)
            st.markdown(f"**Precinct:** {chair.precinct_number or 'Unassigned'}")
            st.markdown(f"**Email:** {chair.personal_email}")
            if chair.phone:
                st.markdown(f"**Phone:** {decrypt_field(chair.phone)}")
            if chair.blurb:
                st.markdown(f"*{chair.blurb}*")

        # ----- Featured Event (pinned) -----
        if chair.featured_event_title:
            st.markdown("---")
            st.markdown("📌 **Featured Event**")
            fe_cols = st.columns([3, 1])
            with fe_cols[0]:
                st.markdown(f"### {chair.featured_event_title}")
                parts = []
                if chair.featured_event_date:
                    parts.append(f"📅 {chair.featured_event_date}")
                if chair.featured_event_time:
                    parts.append(f"🕐 {chair.featured_event_time}")
                if chair.featured_event_location:
                    parts.append(f"📍 {chair.featured_event_location}")
                if parts:
                    st.markdown(" · ".join(parts))
                if chair.featured_event_description:
                    st.markdown(chair.featured_event_description)
                if chair.featured_event_image_path and os.path.exists(chair.featured_event_image_path):
                    st.image(chair.featured_event_image_path, use_container_width=True)
            with fe_cols[1]:
                if st.button("Unpin Event"):
                    chair.featured_event_title = None
                    chair.featured_event_date = None
                    chair.featured_event_time = None
                    chair.featured_event_location = None
                    chair.featured_event_description = None
                    chair.featured_event_image_path = None
                    db.commit()
                    st.rerun()

        st.markdown("---")

        # ----- Edit Profile -----
        with st.expander("✏️ Edit Profile"):
            with st.form("edit_profile"):
                new_blurb = st.text_area("Bio / Blurb", value=chair.blurb or "", height=100)
                new_phone = st.text_input("Phone", value=decrypt_field(chair.phone) if chair.phone else "")
                uploaded_pic = st.file_uploader(
                    "Profile Picture", type=["png", "jpg", "jpeg", "webp"]
                )
                save_profile = st.form_submit_button("Save Profile")

            if save_profile:
                chair.blurb = new_blurb
                chair.phone = encrypt_field(new_phone) if new_phone else None

                if uploaded_pic:
                    _ensure_upload_dir()
                    pic_path = os.path.join(UPLOAD_DIR, f"chair_{chair.id}.{uploaded_pic.name.split('.')[-1]}")
                    with open(pic_path, "wb") as f:
                        f.write(uploaded_pic.getbuffer())
                    chair.profile_pic_path = pic_path

                db.commit()
                st.success("Profile updated!")
                st.rerun()

        # ----- Featured Event Editor -----
        with st.expander("📌 Set Featured Event"):
            with st.form("featured_event_form"):
                fe_title = st.text_input(
                    "Event Title *",
                    value=chair.featured_event_title or "",
                    placeholder="Town Hall Meeting",
                )
                fe_col_a, fe_col_b = st.columns(2)
                with fe_col_a:
                    fe_date = st.date_input("Date")
                    fe_location = st.text_input(
                        "Location",
                        value=chair.featured_event_location or "",
                        placeholder="Library, Zoom link, etc.",
                    )
                with fe_col_b:
                    fe_time = st.time_input("Time")
                fe_desc = st.text_area(
                    "Description",
                    value=chair.featured_event_description or "",
                    height=100,
                    placeholder="Details about the event...",
                )
                fe_image = st.file_uploader(
                    "Flyer / Image (optional)",
                    type=["png", "jpg", "jpeg", "webp"],
                )
                fe_submit = st.form_submit_button("Pin to Profile", type="primary")

            if fe_submit:
                if not fe_title:
                    st.error("Event title is required.")
                else:
                    chair.featured_event_title = fe_title
                    chair.featured_event_date = fe_date.isoformat()
                    chair.featured_event_time = fe_time.strftime("%H:%M")
                    chair.featured_event_location = fe_location or None
                    chair.featured_event_description = fe_desc or None
                    if fe_image:
                        flyer_dir = "uploads/event_flyers"
                        os.makedirs(flyer_dir, exist_ok=True)
                        flyer_path = os.path.join(flyer_dir, f"chair_{chair.id}.{fe_image.name.split('.')[-1]}")
                        with open(flyer_path, "wb") as f:
                            f.write(fe_image.getbuffer())
                        chair.featured_event_image_path = flyer_path
                    db.commit()
                    st.success("Featured event pinned to your profile!")
                    st.rerun()

        st.markdown("---")

        # ----- Posts -----
        st.subheader("📝 My Posts")

        with st.expander("➕ New Post"):
            with st.form("new_post_form"):
                post_title = st.text_input("Title")
                post_body = st.text_area("Content", height=200)
                post_publish = st.checkbox("Publish immediately", value=True)
                post_sync = st.checkbox("Auto-sync to social media", value=False)
                create_post = st.form_submit_button("Create Post")

            if create_post:
                if not post_title or not post_body:
                    st.error("Title and content are required.")
                else:
                    new_post = Post(
                        author_id=chair.id,
                        title=post_title,
                        body=post_body,
                        published=post_publish,
                        auto_sync_social=post_sync,
                    )
                    db.add(new_post)
                    db.commit()
                    db.refresh(new_post)

                    if post_sync and post_publish:
                        results = sync_post_to_all(new_post)
                        synced = [r for r in results if r["status"] == "success"]
                        if synced:
                            st.success(
                                f"Post created and synced to: "
                                f"{', '.join(r['platform'] for r in synced)}"
                            )
                        else:
                            st.info(
                                "Post created. Social media sync attempted but no platforms "
                                "are configured yet."
                            )
                    else:
                        st.success("Post created!")
                    st.rerun()

        # List existing posts
        posts = (
            db.query(Post)
            .filter_by(author_id=chair.id)
            .order_by(Post.created_at.desc())
            .all()
        )

        if not posts:
            st.info("You haven't written any posts yet.")
        else:
            for post in posts:
                status = "🟢 Published" if post.published else "📝 Draft"
                with st.expander(f"{status} — {post.title} ({post.created_at.strftime('%Y-%m-%d')})"):
                    st.markdown(post.body)

                    col_a, col_b, col_c = st.columns(3)
                    with col_a:
                        if not post.published:
                            if st.button("Publish", key=f"pub_{post.id}"):
                                post.published = True
                                db.commit()
                                if post.auto_sync_social:
                                    sync_post_to_all(post)
                                st.rerun()
                    with col_b:
                        if post.published and not post.auto_sync_social:
                            if st.button("Sync to Social Media", key=f"sync_{post.id}"):
                                results = sync_post_to_all(post)
                                post.auto_sync_social = True
                                db.commit()
                                st.rerun()
                    with col_c:
                        if st.button("Delete", key=f"del_{post.id}"):
                            db.delete(post)
                            db.commit()
                            st.rerun()

                    # Show sync status
                    syncs = post.social_syncs.all()
                    if syncs:
                        st.markdown("**Social Media Sync Status:**")
                        for s in syncs:
                            icon = "✅" if s.status == "success" else "❌"
                            st.markdown(f"- {icon} {s.platform}: {s.status}")

        st.markdown("---")

        # ----- RSS Feed -----
        st.subheader("📡 RSS Feed")
        st.markdown(
            "Your published posts are available as an RSS feed that others can subscribe to."
        )

        rss_xml = generate_feed_for_chair(chair.id)
        if rss_xml:
            st.code(f"Feed URL: /chair/{chair.id}/rss", language=None)
            with st.expander("Preview RSS XML"):
                st.code(rss_xml, language="xml")
        else:
            st.info("Publish a post to generate your RSS feed.")

    finally:
        db.close()
