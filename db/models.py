from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Association tables
# ---------------------------------------------------------------------------

distribution_list_members = Table(
    "distribution_list_members",
    Base.metadata,
    Column("distribution_list_id", Integer, ForeignKey("distribution_lists.id"), primary_key=True),
    Column("precinct_chair_id", Integer, ForeignKey("precinct_chairs.id"), primary_key=True),
)


# ---------------------------------------------------------------------------
# Precinct Chairs
# ---------------------------------------------------------------------------

class PrecinctChair(Base):
    __tablename__ = "precinct_chairs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    personal_email = Column(String(255), nullable=False)
    phone = Column(String(30))
    precinct_number = Column(String(20))
    precinct_email = Column(String(255))  # the auto-forwarding address
    profile_pic_path = Column(String(500))
    blurb = Column(Text)
    featured_event_title = Column(String(300))
    featured_event_date = Column(String(10))  # YYYY-MM-DD
    featured_event_time = Column(String(5))   # HH:MM (24h)
    featured_event_location = Column(String(500))
    featured_event_description = Column(Text)
    featured_event_image_path = Column(String(500))
    is_active = Column(Boolean, default=True, nullable=False)
    archived_at = Column(DateTime)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    # Password hash for chair login (simple auth)
    password_hash = Column(String(255))

    posts = relationship("Post", back_populates="author", lazy="dynamic")
    messages_received = relationship("Message", back_populates="precinct_chair", lazy="dynamic")
    distribution_lists = relationship(
        "DistributionList",
        secondary=distribution_list_members,
        back_populates="members",
    )

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"


# ---------------------------------------------------------------------------
# Topics & Distribution Lists
# ---------------------------------------------------------------------------

class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False, unique=True)
    description = Column(Text)
    is_active = Column(Boolean, default=True)

    distribution_list = relationship("DistributionList", back_populates="topic", uselist=False)


class DistributionList(Base):
    __tablename__ = "distribution_lists"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    email = Column(String(255))  # list email address, if any
    topic_id = Column(Integer, ForeignKey("topics.id"), unique=True)
    is_active = Column(Boolean, default=True)

    topic = relationship("Topic", back_populates="distribution_list")
    members = relationship(
        "PrecinctChair",
        secondary=distribution_list_members,
        back_populates="distribution_lists",
    )


# ---------------------------------------------------------------------------
# Messages (citizen → precinct chair / distro list)
# ---------------------------------------------------------------------------

class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    # Sender info (citizen)
    sender_name = Column(String(200), nullable=False)
    sender_contact_method = Column(Enum("email", "phone", "mail", name="contact_methods"), nullable=False)
    sender_contact_info = Column(String(300), nullable=False)
    sender_address = Column(Text, nullable=False)

    # Routing
    precinct_chair_id = Column(Integer, ForeignKey("precinct_chairs.id"))
    topic_id = Column(Integer, ForeignKey("topics.id"))
    resolved_precinct = Column(String(20))  # precinct determined from address

    # Content
    subject = Column(String(300))
    body = Column(Text, nullable=False)

    # Status
    is_read = Column(Boolean, default=False)
    email_sent = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    precinct_chair = relationship("PrecinctChair", back_populates="messages_received")
    topic = relationship("Topic")


# ---------------------------------------------------------------------------
# Posts (precinct chair blog / RSS)
# ---------------------------------------------------------------------------

class Post(Base):
    __tablename__ = "posts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    author_id = Column(Integer, ForeignKey("precinct_chairs.id"), nullable=False)
    title = Column(String(300), nullable=False)
    body = Column(Text, nullable=False)
    published = Column(Boolean, default=False)
    auto_sync_social = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    author = relationship("PrecinctChair", back_populates="posts")
    social_syncs = relationship("SocialSync", back_populates="post", lazy="dynamic")


# ---------------------------------------------------------------------------
# Social media sync log
# ---------------------------------------------------------------------------

class SocialSync(Base):
    __tablename__ = "social_syncs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    post_id = Column(Integer, ForeignKey("posts.id"), nullable=False)
    platform = Column(String(50), nullable=False)  # twitter, facebook, mastodon, bluesky, linkedin
    external_id = Column(String(300))  # id on the platform
    status = Column(Enum("pending", "success", "failed", name="sync_status"), default="pending")
    error_message = Column(Text)
    synced_at = Column(DateTime)

    post = relationship("Post", back_populates="social_syncs")


# ---------------------------------------------------------------------------
# Email forwarding mapping
# ---------------------------------------------------------------------------

class EmailForwarding(Base):
    """Tracks which precinct email forwards to which personal email.
    This is the canonical mapping — the actual forwarding setup is
    handled by the email provider (shell/placeholder for now)."""
    __tablename__ = "email_forwarding"

    id = Column(Integer, primary_key=True, autoincrement=True)
    precinct_email = Column(String(255), nullable=False)
    personal_email = Column(String(255), nullable=False)
    precinct_chair_id = Column(Integer, ForeignKey("precinct_chairs.id"))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    deactivated_at = Column(DateTime)

    precinct_chair = relationship("PrecinctChair")


# ---------------------------------------------------------------------------
# Newsletter
# ---------------------------------------------------------------------------

class NewsletterSubscriber(Base):
    """A constituent who has opted in to receive newsletters from a precinct chair."""
    __tablename__ = "newsletter_subscribers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    precinct_chair_id = Column(Integer, ForeignKey("precinct_chairs.id"), nullable=False)
    email = Column(String(255), nullable=False)
    name = Column(String(200))
    is_active = Column(Boolean, default=True)
    subscribed_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    unsubscribed_at = Column(DateTime)

    precinct_chair = relationship("PrecinctChair", backref="subscribers")


class Newsletter(Base):
    """A newsletter sent by a precinct chair to their subscribers."""
    __tablename__ = "newsletters"

    id = Column(Integer, primary_key=True, autoincrement=True)
    author_id = Column(Integer, ForeignKey("precinct_chairs.id"), nullable=False)
    subject = Column(String(300), nullable=False)
    body = Column(Text, nullable=False)
    sent = Column(Boolean, default=False)
    sent_at = Column(DateTime)
    recipient_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    author = relationship("PrecinctChair", backref="newsletters")


# ---------------------------------------------------------------------------
# Office Hours
# ---------------------------------------------------------------------------

class OfficeHoursSlot(Base):
    """A time slot a precinct chair has made available for office hours."""
    __tablename__ = "office_hours_slots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    chair_id = Column(Integer, ForeignKey("precinct_chairs.id"), nullable=False)
    date = Column(String(10), nullable=False)  # YYYY-MM-DD
    start_time = Column(String(5), nullable=False)  # HH:MM (24h)
    end_time = Column(String(5), nullable=False)  # HH:MM (24h)
    location = Column(String(500))  # physical address, Zoom link, etc.
    notes = Column(Text)
    is_available = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    chair = relationship("PrecinctChair", backref="office_hours_slots")
    booking = relationship("OfficeHoursBooking", back_populates="slot", uselist=False)


class OfficeHoursBooking(Base):
    """A constituent's booking of an office hours slot."""
    __tablename__ = "office_hours_bookings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    slot_id = Column(Integer, ForeignKey("office_hours_slots.id"), nullable=False)
    constituent_name = Column(String(200), nullable=False)
    constituent_email = Column(String(255), nullable=False)
    constituent_phone = Column(String(30))
    topic = Column(String(300))
    notes = Column(Text)
    status = Column(
        Enum("confirmed", "cancelled", "completed", name="booking_status"),
        default="confirmed",
    )
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    slot = relationship("OfficeHoursSlot", back_populates="booking")
