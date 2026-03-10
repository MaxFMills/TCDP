# TCDP — Travis County Democratic Party Precinct Chair Tool

A Streamlit dashboard for managing precinct chair operations: citizen contact routing, chair profiles, onboarding/offboarding, and social media integration.

## Features

### Citizen Contact Form
- Public form for constituents to reach their precinct chair
- Collects name, preferred contact method (email/phone/mail), address, topic, and message
- Anonymous submission option
- Auto-routes to the correct precinct chair based on address (lookup is a pluggable shell)
- Also sends to the distribution list associated with the selected topic

### Precinct Chair Profiles
- Social-media-style profile with photo, bio, and precinct info
- Pinnable featured event with optional flyer/image
- Blog-style posts with RSS feed generation
- Optional auto-sync of posts to social media (Twitter/X, Facebook, Mastodon, Bluesky, LinkedIn)

### Newsletter
- Chairs compose and send bulk updates to opted-in subscribers
- Save drafts, view sent history with recipient counts
- Public subscribe/unsubscribe page for constituents

### Office Hours
- Chairs create time slots with date, time, and location
- Constituents browse and book available slots
- Booking management (confirm, cancel, complete)

### Precinct Chair Inbox
- View direct messages from constituents
- View messages from subscribed distribution lists
- Mark messages as read/unread

### Admin Dashboard (password-protected)
- **Onboard**: Create new chair accounts, set up email forwarding, assign precinct
- **Offboard**: Archive profile, deactivate email forwarding, remove from distribution lists (data preserved)
- **Mover**: Reassign a chair to a different precinct with updated email forwarding
- **Rehire**: Reactivate an archived chair and assign to a precinct
- **Topics**: Manage contact form topic categories
- **Distribution Lists**: Manage list membership

### Security
- bcrypt password hashing (12 rounds, auto-salted)
- Fernet (AES-128-CBC) encryption for PII at rest
- Admin dashboard gated by password
- All secrets via environment variables, never in code

## Tech Stack

- **Frontend**: Streamlit
- **Database**: PostgreSQL (production) / SQLite (local dev) via SQLAlchemy ORM
- **Security**: bcrypt, cryptography (Fernet)
- **RSS**: feedgen
- **Social Media**: tweepy (Twitter), requests (Facebook, Mastodon, Bluesky, LinkedIn)

---

## Local Development

```bash
git clone https://github.com/MaxFMills/TCDP.git
cd TCDP
pip install -r requirements.txt
cp .env.example .env   # edit .env with your credentials
streamlit run app.py
```

Defaults to SQLite locally. Database and default topics are created automatically on first run.

---

## Production Deployment (Railway + PostgreSQL + Custom Domain)

### Step 1: Create a Railway project

1. Go to [railway.app](https://railway.app) and sign in with GitHub
2. Click **New Project** → **Deploy from GitHub Repo** → select `MaxFMills/TCDP`
3. Railway will detect the `Procfile` and start building

### Step 2: Add a PostgreSQL database

1. In your Railway project, click **New** → **Database** → **PostgreSQL**
2. Railway auto-sets `DATABASE_URL` as a shared variable — the app picks it up automatically
3. No manual database setup needed; tables and seed data are created on first boot

### Step 3: Set environment variables

In your Railway service, go to **Variables** and add:

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | Auto-set by Railway Postgres | PostgreSQL connection string |
| `TCDP_ENCRYPTION_KEY` | Yes | Auto-generated on first run, or generate with: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `TCDP_ADMIN_PASSWORD` | Yes | Password to access the admin dashboard |
| `SMTP_HOST` | For email | SMTP server hostname |
| `SMTP_PORT` | For email | SMTP port (usually 587) |
| `SMTP_USER` | For email | SMTP username |
| `SMTP_PASSWORD` | For email | SMTP password |
| `TWITTER_API_KEY` | Optional | Twitter/X API key |
| `TWITTER_API_SECRET` | Optional | Twitter/X API secret |
| `TWITTER_ACCESS_TOKEN` | Optional | Twitter/X access token |
| `TWITTER_ACCESS_SECRET` | Optional | Twitter/X access token secret |
| `FACEBOOK_PAGE_TOKEN` | Optional | Facebook page access token |
| `MASTODON_INSTANCE_URL` | Optional | Mastodon instance URL |
| `MASTODON_ACCESS_TOKEN` | Optional | Mastodon access token |
| `BLUESKY_HANDLE` | Optional | Bluesky handle |
| `BLUESKY_APP_PASSWORD` | Optional | Bluesky app password |
| `LINKEDIN_ACCESS_TOKEN` | Optional | LinkedIn access token |

### Step 4: Custom domain

1. In your Railway service, go to **Settings** → **Networking** → **Custom Domain**
2. Enter your domain (e.g., `app.traviscountydemocrats.org`)
3. Railway gives you a CNAME record — add it at your domain registrar:
   - **Type**: CNAME
   - **Name**: `app` (or `@` for root domain)
   - **Value**: the `*.up.railway.app` value Railway provides
4. Wait for DNS propagation (usually minutes, up to 48hrs)
5. Railway auto-provisions an SSL certificate via Let's Encrypt

### Step 5: Verify

Visit your domain. You should see the TCDP app running with HTTPS.

---

## Alternative Deployment: Render

1. Go to [render.com](https://render.com), connect GitHub
2. New **Web Service** → select `MaxFMills/TCDP`
3. **Build command**: `pip install -r requirements.txt`
4. **Start command**: `streamlit run app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true`
5. Add a **PostgreSQL** database from the Render dashboard
6. Set environment variables (same as above)
7. Custom domain: Settings → Custom Domains → add CNAME

---

## Project Structure

```
TCDP/
├── app.py                      # Main Streamlit entry point
├── Procfile                    # Railway/Heroku process definition
├── railway.toml                # Railway deployment config
├── .streamlit/config.toml      # Streamlit server + theme config
├── requirements.txt
├── .env.example                # Environment variable template
├── db/
│   ├── models.py               # SQLAlchemy models
│   ├── session.py              # DB engine and session factory
│   └── seed.py                 # Default topic/distribution list seeder
├── services/
│   ├── security.py             # bcrypt + Fernet encryption utilities
│   ├── email_service.py        # SMTP sending + forwarding management
│   ├── precinct_lookup.py      # Address → precinct lookup (shell)
│   ├── rss_service.py          # RSS feed generation
│   └── social_service.py       # Social media auto-sync
└── pages/
    ├── contact_form.py         # Public citizen contact form
    ├── public_newsletter.py    # Public newsletter subscribe/unsubscribe
    ├── public_office_hours.py  # Public office hours booking
    ├── chair_login.py          # Chair authentication
    ├── chair_profile.py        # Profile + posts + RSS management
    ├── chair_inbox.py          # Message inbox
    ├── chair_newsletter.py     # Newsletter compose + send
    ├── chair_office_hours.py   # Office hours slot management
    └── admin_dashboard.py      # Admin workflows (password-protected)
```

## Shell / TODO Items

These features are wired up in the codebase but need real credentials or implementation:

- **Address-to-precinct lookup** (`services/precinct_lookup.py`): Needs integration with Travis County GIS, a shapefile, or the county's lookup API
- **Email forwarding** (`services/email_service.py`): Records mappings in DB; actual provider API calls (Google Workspace, etc.) need to be added
- **SMTP sending**: Configure `SMTP_*` vars in environment
- **Social media APIs**: Configure API keys in environment for each platform

## License

MIT
