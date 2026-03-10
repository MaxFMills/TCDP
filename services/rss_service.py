"""RSS feed generation for precinct chair posts."""

from feedgen.feed import FeedGenerator

from db.models import Post, PrecinctChair
from db.session import SessionLocal


def generate_feed_for_chair(chair_id: int, base_url: str = "http://localhost:8501") -> str:
    """Generate an RSS feed (XML string) for a precinct chair's published posts."""
    db = SessionLocal()
    try:
        chair = db.query(PrecinctChair).get(chair_id)
        if not chair:
            return ""

        fg = FeedGenerator()
        fg.id(f"{base_url}/chair/{chair_id}/rss")
        fg.title(f"{chair.full_name} — Precinct {chair.precinct_number or '?'}")
        fg.link(href=f"{base_url}/chair/{chair_id}/rss", rel="self")
        fg.description(chair.blurb or f"Posts from {chair.full_name}")

        posts = (
            db.query(Post)
            .filter_by(author_id=chair_id, published=True)
            .order_by(Post.created_at.desc())
            .limit(50)
            .all()
        )

        for post in posts:
            fe = fg.add_entry()
            fe.id(f"{base_url}/post/{post.id}")
            fe.title(post.title)
            fe.content(post.body, type="html")
            fe.published(post.created_at)
            fe.updated(post.updated_at)

        return fg.rss_str(pretty=True).decode("utf-8")
    finally:
        db.close()
