# TCDP — Travis County Democratic Party Precinct Chair Tool

A Streamlit dashboard for managing precinct chair operations: citizen contact routing, chair profiles, onboarding/offboarding, and social media integration.

## Features

### Citizen Contact Form
- Public form for constituents to reach their precinct chair
- Collects name, preferred contact method (email/phone/mail), address, topic, and message
- Auto-routes to the correct precinct chair based on address (lookup is a pluggable shell)
- Also sends to the distribution list associated with the selected topic

### Precinct Chair Profiles
- Social-media-style profile with photo, bio, and precinct info
- Blog-style posts with RSS feed generation
- Optional auto-sync of posts to social media (Twitter/X, Facebook, Mastodon, Bluesky, LinkedIn)

### Precinct Chair Inbox
- View direct messages from constituents
- View messages from subscribed distribution lists
- Mark messages as read/unread

### Admin Dashboard
- **Onboard**: Create new chair accounts, set up email forwarding, assign precinct
- **Offboard**: Archive profile, deactivate email forwarding, remove from distribution lists (data preserved)
- **Mover**: Reassign a chair to a different precinct with updated email forwarding
- **Rehire**: Reactivate an archived chair and assign to a precinct
- **Topics**: Manage contact form topic categories
- **Distribution Lists**: Manage list membership

## Tech Stack

- **Frontend**: Streamlit
- **Database**: SQLite via SQLAlchemy ORM
- **RSS**: feedgen
- **Social Media**: tweepy (Twitter), requests (Facebook, Mastodon, Bluesky, LinkedIn)

## Quick Start

```bash
# Clone
git clone https://github.com/yourusername/TCDP.git
cd TCDP

# Install dependencies
pip install -r requirements.txt

# Copy and configure environment variables
cp .env.example .env
# Edit .env with your credentials

# Run the app
streamlit run app.py
```

The database and default topics are created automatically on first run.

## Project Structure

```
TCDP/
├── app.py                      # Main Streamlit entry point
├── requirements.txt
├── .env.example                # Environment variable template
├── db/
│   ├── models.py               # SQLAlchemy models
│   ├── session.py              # DB engine and session factory
│   └── seed.py                 # Default topic/distribution list seeder
├── services/
│   ├── email_service.py        # SMTP sending + forwarding management
│   ├── precinct_lookup.py      # Address → precinct lookup (shell)
│   ├── rss_service.py          # RSS feed generation
│   └── social_service.py       # Social media auto-sync
└── pages/
    ├── contact_form.py         # Public citizen contact form
    ├── chair_login.py          # Chair authentication
    ├── chair_profile.py        # Profile + posts + RSS management
    ├── chair_inbox.py          # Message inbox
    └── admin_dashboard.py      # Admin workflows
```

## Shell / TODO Items

These features are wired up in the codebase but need real credentials or implementation:

- **Address-to-precinct lookup** (`services/precinct_lookup.py`): Needs integration with Travis County GIS, a shapefile, or the county's lookup API
- **Email forwarding** (`services/email_service.py`): Records mappings in DB; actual provider API calls (Google Workspace, etc.) need to be added
- **SMTP sending**: Configure `SMTP_*` vars in `.env`
- **Social media APIs**: Configure API keys in `.env` for each platform

## License

MIT
