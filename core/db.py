"""PostgreSQL storage (SQLAlchemy). Every change is written to an audit history."""
import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from sqlalchemy import (Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text,
                        create_engine, func, or_, select)
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()
DEFAULT_URL = "postgresql+psycopg://facility:facility@localhost:5432/facility"
Base = declarative_base()
_engine = None
_Session = None


def now():
    return datetime.now(timezone.utc)


class Incident(Base):
    __tablename__ = "facility_incidents"
    id = Column(Integer, primary_key=True)
    description = Column(Text, nullable=False)
    location = Column(String(200), nullable=False, index=True)
    issue_type = Column(String(80), nullable=False)
    category = Column(String(60), nullable=False, index=True)
    priority = Column(String(20), nullable=False, index=True)
    team = Column(String(80), nullable=False)
    status = Column(String(20), nullable=False, default="Open", index=True)
    reported_by = Column(String(100), nullable=False, default="anonymous")
    confidence = Column(Float)
    human_verified = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=now, index=True)
    updated_at = Column(DateTime(timezone=True), default=now, onupdate=now)

    def to_dict(self):
        data = {c.name: getattr(self, c.name) for c in self.__table__.columns}
        data["incident_id"] = f"INC-{self.id:04d}"
        for key in ("created_at", "updated_at"):
            value = data[key]
            if value is not None:
                if value.tzinfo is None:
                    value = value.replace(tzinfo=timezone.utc)
                data[key] = value.astimezone().isoformat(timespec="seconds")
        return data


class History(Base):
    __tablename__ = "facility_incident_history"
    id = Column(Integer, primary_key=True)
    incident_id = Column(Integer, ForeignKey("facility_incidents.id"), nullable=False, index=True)
    change = Column(Text, nullable=False)
    changed_by = Column(String(100), nullable=False)
    changed_at = Column(DateTime(timezone=True), default=now)


def init_db(url=None):
    global _engine, _Session
    if _engine is None or url:
        _engine = create_engine(url or os.getenv("DATABASE_URL", DEFAULT_URL), pool_pre_ping=True)
        _Session = sessionmaker(_engine, expire_on_commit=False)
        Base.metadata.create_all(_engine)
    return _engine


def session():
    init_db()
    return _Session()


def parse_id(incident_id):
    """Accepts 12, '12', 'INC-12' or 'INC-0012'."""
    text = str(incident_id).strip().upper().removeprefix("INC").lstrip("-# ")
    return int(text) if text.isdecimal() and len(text) < 10 else None


def create(**fields):
    with session() as s, s.begin():
        incident = Incident(**fields)
        s.add(incident)
        s.flush()
        s.add(History(incident_id=incident.id, change="Created", changed_by=incident.reported_by))
    return incident.to_dict()


def get(incident_id):
    key = parse_id(incident_id)
    if key is None:
        return None
    with session() as s:
        incident = s.get(Incident, key)
        if not incident:
            return None
        data = incident.to_dict()
        rows = s.scalars(select(History).where(History.incident_id == key).order_by(History.id))
        data["history"] = [{"change": h.change, "by": h.changed_by,
                            "at": h.changed_at.isoformat(timespec="seconds")} for h in rows]
        return data


def search(query=None, status=None, category=None, priority=None, team=None, location=None,
           open_only=False, limit=200):
    stmt = select(Incident).order_by(Incident.id.desc())
    for column, value in ((Incident.status, status), (Incident.category, category),
                          (Incident.priority, priority), (Incident.team, team)):
        if value:
            values = value if isinstance(value, (list, tuple)) else [value]
            stmt = stmt.where(func.lower(column).in_([v.lower() for v in values]))
    if location:
        stmt = stmt.where(func.lower(Incident.location).contains(location.lower(), autoescape=True))
    if open_only:
        stmt = stmt.where(Incident.status.not_in(["Resolved", "Closed"]))
    if query:
        q = query.strip().lower()
        matches = [func.lower(c).contains(q, autoescape=True)
                   for c in (Incident.description, Incident.location, Incident.issue_type)]
        if q.startswith("inc") and parse_id(q) is not None:
            matches.append(Incident.id == parse_id(q))
        stmt = stmt.where(or_(*matches))
    with session() as s:
        return [i.to_dict() for i in s.scalars(stmt.limit(limit))]


def update(incident_id, changes, note=None, changed_by="anonymous", verified=False):
    key = parse_id(incident_id)
    if key is None:
        return None
    with session() as s, s.begin():
        incident = s.get(Incident, key, with_for_update=True)
        if not incident:
            return None
        log = []
        for field, value in changes.items():
            old = getattr(incident, field)
            if old != value:
                setattr(incident, field, value)
                log.append(f"{field}: {old} -> {value}")
        if note:
            log.append(f"Note: {note}")
        if verified:
            incident.human_verified = True
            log.append("Classification verified")
        if log:
            incident.updated_at = now()
            s.add(History(incident_id=key, change="; ".join(log), changed_by=changed_by))
    return incident.to_dict()


def verified_examples():
    with session() as s:
        rows = s.scalars(select(Incident).where(Incident.human_verified.is_(True)))
        return [{"text": i.description, "category": i.category,
                 "issue_type": i.issue_type, "priority": i.priority} for i in rows]
