"""Social media auto-sync service.

Each platform has a publish function that posts content and returns an
external ID. All are shells/stubs until API keys are configured.
"""

import os
from datetime import datetime, timezone

from db.models import SocialSync
from db.session import SessionLocal

SUPPORTED_PLATFORMS = ["twitter", "facebook", "mastodon", "bluesky", "linkedin"]


# ---------------------------------------------------------------------------
# Twitter / X
# ---------------------------------------------------------------------------

def publish_twitter(title: str, body: str, url: str | None = None) -> str | None:
    """Post to Twitter/X via Tweepy.

    Returns the tweet ID on success, None on failure.
    """
    api_key = os.environ.get("TWITTER_API_KEY")
    api_secret = os.environ.get("TWITTER_API_SECRET")
    access_token = os.environ.get("TWITTER_ACCESS_TOKEN")
    access_secret = os.environ.get("TWITTER_ACCESS_SECRET")

    if not all([api_key, api_secret, access_token, access_secret]):
        print("[SOCIAL] Twitter not configured — skipping.")
        return None

    try:
        import tweepy

        client = tweepy.Client(
            consumer_key=api_key,
            consumer_secret=api_secret,
            access_token=access_token,
            access_token_secret=access_secret,
        )
        text = f"{title}\n\n{body[:200]}"
        if url:
            text += f"\n\n{url}"
        text = text[:280]
        response = client.create_tweet(text=text)
        return str(response.data["id"])
    except Exception as e:
        print(f"[SOCIAL] Twitter publish failed: {e}")
        return None


# ---------------------------------------------------------------------------
# Facebook
# ---------------------------------------------------------------------------

def publish_facebook(title: str, body: str, url: str | None = None) -> str | None:
    """Post to a Facebook Page via Graph API.

    Returns the post ID on success, None on failure.
    """
    page_token = os.environ.get("FACEBOOK_PAGE_TOKEN")
    if not page_token:
        print("[SOCIAL] Facebook not configured — skipping.")
        return None

    try:
        import requests

        message = f"{title}\n\n{body}"
        if url:
            message += f"\n\n{url}"
        resp = requests.post(
            "https://graph.facebook.com/me/feed",
            data={"message": message, "access_token": page_token},
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json().get("id")
    except Exception as e:
        print(f"[SOCIAL] Facebook publish failed: {e}")
        return None


# ---------------------------------------------------------------------------
# Mastodon
# ---------------------------------------------------------------------------

def publish_mastodon(title: str, body: str, url: str | None = None) -> str | None:
    """Post to Mastodon instance.

    Returns the status ID on success, None on failure.
    """
    instance = os.environ.get("MASTODON_INSTANCE_URL")
    token = os.environ.get("MASTODON_ACCESS_TOKEN")
    if not all([instance, token]):
        print("[SOCIAL] Mastodon not configured — skipping.")
        return None

    try:
        import requests

        status = f"{title}\n\n{body[:400]}"
        if url:
            status += f"\n\n{url}"
        resp = requests.post(
            f"{instance.rstrip('/')}/api/v1/statuses",
            headers={"Authorization": f"Bearer {token}"},
            json={"status": status},
            timeout=30,
        )
        resp.raise_for_status()
        return str(resp.json().get("id"))
    except Exception as e:
        print(f"[SOCIAL] Mastodon publish failed: {e}")
        return None


# ---------------------------------------------------------------------------
# Bluesky
# ---------------------------------------------------------------------------

def publish_bluesky(title: str, body: str, url: str | None = None) -> str | None:
    """Post to Bluesky via AT Protocol.

    Returns the post URI on success, None on failure.
    """
    handle = os.environ.get("BLUESKY_HANDLE")
    app_password = os.environ.get("BLUESKY_APP_PASSWORD")
    if not all([handle, app_password]):
        print("[SOCIAL] Bluesky not configured — skipping.")
        return None

    try:
        import requests
        from datetime import datetime, timezone

        # Create session
        session_resp = requests.post(
            "https://bsky.social/xrpc/com.atproto.server.createSession",
            json={"identifier": handle, "password": app_password},
            timeout=30,
        )
        session_resp.raise_for_status()
        session = session_resp.json()

        text = f"{title}\n\n{body[:250]}"
        if url:
            text += f"\n\n{url}"
        text = text[:300]

        post_resp = requests.post(
            "https://bsky.social/xrpc/com.atproto.repo.createRecord",
            headers={"Authorization": f"Bearer {session['accessJwt']}"},
            json={
                "repo": session["did"],
                "collection": "app.bsky.feed.post",
                "record": {
                    "$type": "app.bsky.feed.post",
                    "text": text,
                    "createdAt": datetime.now(timezone.utc).isoformat(),
                },
            },
            timeout=30,
        )
        post_resp.raise_for_status()
        return post_resp.json().get("uri")
    except Exception as e:
        print(f"[SOCIAL] Bluesky publish failed: {e}")
        return None


# ---------------------------------------------------------------------------
# LinkedIn
# ---------------------------------------------------------------------------

def publish_linkedin(title: str, body: str, url: str | None = None) -> str | None:
    """Post to LinkedIn via API.

    Returns the share ID on success, None on failure.
    Note: LinkedIn API requires organization/person URN — this is a simplified shell.
    """
    token = os.environ.get("LINKEDIN_ACCESS_TOKEN")
    if not token:
        print("[SOCIAL] LinkedIn not configured — skipping.")
        return None

    try:
        import requests

        text = f"{title}\n\n{body}"
        if url:
            text += f"\n\n{url}"

        # This is a simplified version — real implementation needs the author URN
        resp = requests.post(
            "https://api.linkedin.com/v2/ugcPosts",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json={
                "author": "urn:li:person:PLACEHOLDER",
                "lifecycleState": "PUBLISHED",
                "specificContent": {
                    "com.linkedin.ugc.ShareContent": {
                        "shareCommentary": {"text": text},
                        "shareMediaCategory": "NONE",
                    }
                },
                "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
            },
            timeout=30,
        )
        resp.raise_for_status()
        return resp.headers.get("x-restli-id")
    except Exception as e:
        print(f"[SOCIAL] LinkedIn publish failed: {e}")
        return None


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

PLATFORM_PUBLISHERS = {
    "twitter": publish_twitter,
    "facebook": publish_facebook,
    "mastodon": publish_mastodon,
    "bluesky": publish_bluesky,
    "linkedin": publish_linkedin,
}


def sync_post_to_all(post) -> list[dict]:
    """Sync a post to all configured social media platforms.

    Returns a list of result dicts with platform, status, and external_id.
    """
    db = SessionLocal()
    results = []
    try:
        for platform, publisher in PLATFORM_PUBLISHERS.items():
            external_id = publisher(post.title, post.body)
            status = "success" if external_id else "failed"

            sync = SocialSync(
                post_id=post.id,
                platform=platform,
                external_id=external_id,
                status=status,
                synced_at=datetime.now(timezone.utc) if external_id else None,
                error_message=None if external_id else "Not configured or API error",
            )
            db.add(sync)
            results.append({"platform": platform, "status": status, "external_id": external_id})

        db.commit()
    finally:
        db.close()

    return results
