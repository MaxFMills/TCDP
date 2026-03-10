"""Precinct chair profile management — social-media-style profile with posts/RSS."""

import os

import streamlit as st

from db.models import Post, PrecinctChair
from db.session import SessionLocal
from services.rss_service import generate_feed_for_chair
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
                st.markdown(f"**Phone:** {chair.phone}")
            if chair.blurb:
                st.markdown(f"*{chair.blurb}*")

        st.markdown("---")

        # ----- Edit Profile -----
        with st.expander("✏️ Edit Profile"):
            with st.form("edit_profile"):
                new_blurb = st.text_area("Bio / Blurb", value=chair.blurb or "", height=100)
                new_phone = st.text_input("Phone", value=chair.phone or "")
                uploaded_pic = st.file_uploader(
                    "Profile Picture", type=["png", "jpg", "jpeg", "webp"]
                )
                save_profile = st.form_submit_button("Save Profile")

            if save_profile:
                chair.blurb = new_blurb
                chair.phone = new_phone

                if uploaded_pic:
                    _ensure_upload_dir()
                    pic_path = os.path.join(UPLOAD_DIR, f"chair_{chair.id}.{uploaded_pic.name.split('.')[-1]}")
                    with open(pic_path, "wb") as f:
                        f.write(uploaded_pic.getbuffer())
                    chair.profile_pic_path = pic_path

                db.commit()
                st.success("Profile updated!")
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
