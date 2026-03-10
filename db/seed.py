"""Seed the database with default topics and distribution lists."""

from db.models import DistributionList, Topic
from db.session import SessionLocal, init_db

DEFAULT_TOPICS = [
    ("Voting & Elections", "Questions about voter registration, polling locations, and election info"),
    ("Housing & Zoning", "Concerns about housing policy, zoning changes, and development"),
    ("Public Safety", "Issues related to policing, emergency services, and community safety"),
    ("Transportation", "Public transit, road infrastructure, biking, and pedestrian issues"),
    ("Education", "K-12 schools, higher education, and education policy"),
    ("Environment & Climate", "Environmental concerns, climate policy, and sustainability"),
    ("Healthcare", "Access to healthcare, public health, and health policy"),
    ("Immigration", "Immigration policy and support services"),
    ("Economic Justice", "Workers' rights, wages, and economic inequality"),
    ("Civil Rights & Equity", "Discrimination, civil liberties, and equity initiatives"),
    ("Party Operations", "Internal Democratic Party organizing, events, and volunteering"),
    ("Other", "Anything that doesn't fit the categories above"),
]


def seed():
    init_db()
    db = SessionLocal()
    try:
        for topic_name, topic_desc in DEFAULT_TOPICS:
            existing = db.query(Topic).filter_by(name=topic_name).first()
            if existing:
                continue
            topic = Topic(name=topic_name, description=topic_desc)
            db.add(topic)
            db.flush()

            dist_list = DistributionList(
                name=f"{topic_name} Distribution List",
                topic_id=topic.id,
            )
            db.add(dist_list)

        db.commit()
        print("Seed complete.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
