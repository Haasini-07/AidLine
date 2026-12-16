from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Incident(Base):
    __tablename__ = 'incidents'

    id: Mapped[str] = mapped_column(String, primary_key=True)
    emergency_type: Mapped[str] = mapped_column(String)
    location: Mapped[str] = mapped_column(String)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    people_count: Mapped[int] = mapped_column(Integer, default=1)
    description: Mapped[str] = mapped_column(Text, default='')
    status: Mapped[str] = mapped_column(String, default='SOS_CREATED')
    truth_state: Mapped[str] = mapped_column(String, default='CONFIRMED')
    assigned_responder: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    control_centre_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    severity: Mapped[int] = mapped_column(Integer, default=5)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Responder(Base):
    __tablename__ = 'responders'

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default='AVAILABLE')
    current_incident_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Event(Base):
    __tablename__ = 'events'

    id: Mapped[str] = mapped_column(String, primary_key=True)
    incident_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    actor_type: Mapped[str] = mapped_column(String)
    actor_id: Mapped[str] = mapped_column(String)
    event_type: Mapped[str] = mapped_column(String)
    event_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    sequence: Mapped[int] = mapped_column(Integer, default=0)
    source_mode: Mapped[str] = mapped_column(String, default='ONLINE')
    payload_json: Mapped[str] = mapped_column(Text, default='{}')
    ack_state: Mapped[str] = mapped_column(String, default='NOT_APPLICABLE')


class ExceptionRow(Base):
    __tablename__ = 'exceptions'

    id: Mapped[str] = mapped_column(String, primary_key=True)
    incident_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    type: Mapped[str] = mapped_column(String)
    detail: Mapped[str] = mapped_column(Text)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class SafetyDecision(Base):
    __tablename__ = 'safety_decisions'

    id: Mapped[str] = mapped_column(String, primary_key=True)
    incident_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    allowed: Mapped[bool] = mapped_column(Boolean)
    rule_id: Mapped[str] = mapped_column(String)
    reason: Mapped[str] = mapped_column(Text)
    evidence: Mapped[str] = mapped_column(Text)
    recommended_next_step: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class BridgeMessage(Base):
    __tablename__ = 'bridge_messages'

    id: Mapped[str] = mapped_column(String, primary_key=True)
    incident_id: Mapped[str] = mapped_column(String, index=True)
    sender_role: Mapped[str] = mapped_column(String)
    sender_id: Mapped[str] = mapped_column(String)
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)


class Evidence(Base):
    __tablename__ = 'evidence'

    id: Mapped[str] = mapped_column(String, primary_key=True)
    kind: Mapped[str] = mapped_column(String)
    incident_id: Mapped[Optional[str]] = mapped_column(String, nullable=True, index=True)
    source: Mapped[str] = mapped_column(String)
    verification_state: Mapped[str] = mapped_column(String, default='UNVERIFIED')
    url: Mapped[str] = mapped_column(String)
    sha256: Mapped[str] = mapped_column(String)
    original_filename: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    stored_filename: Mapped[str] = mapped_column(String)
    mime_type: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    captured_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ai_analysis_state: Mapped[str] = mapped_column(String, default='NOT_ANALYZED', nullable=True)
    ai_summary: Mapped[str] = mapped_column(Text, default='', nullable=True)
    ai_issue_type: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    ai_severity: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    ai_access_assessment: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    ai_observations_json: Mapped[str] = mapped_column(Text, default='[]', nullable=True)
    ai_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ai_model: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    ai_analyzed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)


class AccessConstraint(Base):
    __tablename__ = 'access_constraints'

    id: Mapped[str] = mapped_column(String, primary_key=True)
    road: Mapped[str] = mapped_column(String)
    area: Mapped[str] = mapped_column(String, default='')
    status: Mapped[str] = mapped_column(String, default='BLOCKED')
    note: Mapped[str] = mapped_column(Text, default='')
    reported_by: Mapped[str] = mapped_column(String, default='NGO / field partner')
    evidence_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    evidence_state: Mapped[str] = mapped_column(String, default='FIELD_REPORTED')
    verification_note: Mapped[str] = mapped_column(Text, default='')
    verified_by: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
