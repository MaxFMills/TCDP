"""Email sending and forwarding management.

Shell implementation — fill in SMTP credentials and provider-specific
forwarding API calls when ready.
"""

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime, timezone

from db.models import EmailForwarding
from db.session import SessionLocal
from services.security import decrypt_field


def send_email(to_address: str, subject: str, body_html: str, from_address: str | None = None) -> bool:
    """Send an email via SMTP.

    Returns True on success, False on failure.
    """
    host = os.environ.get("SMTP_HOST")
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ.get("SMTP_USER")
    password = os.environ.get("SMTP_PASSWORD")

    if not all([host, user, password]):
        print("[EMAIL] SMTP not configured — skipping send.")
        return False

    from_addr = from_address or user

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = to_address
    msg.attach(MIMEText(body_html, "html"))

    try:
        with smtplib.SMTP(host, port) as server:
            server.starttls()
            server.login(user, password)
            server.sendmail(from_addr, [to_address], msg.as_string())
        return True
    except Exception as e:
        print(f"[EMAIL] Send failed: {e}")
        return False


def notify_precinct_chair(chair, message):
    """Send notification email to a precinct chair about a new message."""
    subject = f"[TCDP] New constituent message — {message.subject or 'No subject'}"
    body = f"""
    <h3>New message from {message.sender_name}</h3>
    <p><strong>Topic:</strong> {message.topic.name if message.topic else 'N/A'}</p>
    <p><strong>Contact method:</strong> {message.sender_contact_method}</p>
    <p><strong>Contact info:</strong> {decrypt_field(message.sender_contact_info)}</p>
    <hr>
    <p>{message.body}</p>
    """
    return send_email(chair.personal_email, subject, body)


def notify_distribution_list(dist_list, message):
    """Send notification to all members of a distribution list."""
    results = []
    for member in dist_list.members:
        if member.is_active:
            results.append(notify_precinct_chair(member, message))
    return results


# ---------------------------------------------------------------------------
# Email forwarding management (shell)
# ---------------------------------------------------------------------------

def setup_forwarding(precinct_email: str, personal_email: str, chair_id: int) -> bool:
    """Configure email forwarding from precinct address to personal address.

    TODO: Implement actual provider API call (Google Workspace, etc.)
    For now, just records the mapping in the database.
    """
    db = SessionLocal()
    try:
        fwd = EmailForwarding(
            precinct_email=precinct_email,
            personal_email=personal_email,
            precinct_chair_id=chair_id,
            is_active=True,
        )
        db.add(fwd)
        db.commit()
        print(f"[EMAIL] Forwarding recorded: {precinct_email} → {personal_email}")
        # TODO: actual API call to email provider
        return True
    finally:
        db.close()


def remove_forwarding(precinct_email: str) -> bool:
    """Remove/deactivate forwarding for a precinct email.

    TODO: Implement actual provider API call.
    """
    db = SessionLocal()
    try:
        fwd = (
            db.query(EmailForwarding)
            .filter_by(precinct_email=precinct_email, is_active=True)
            .first()
        )
        if fwd:
            fwd.is_active = False
            fwd.deactivated_at = datetime.now(timezone.utc)
            db.commit()
            print(f"[EMAIL] Forwarding deactivated: {precinct_email}")
            # TODO: actual API call to email provider
        return True
    finally:
        db.close()
