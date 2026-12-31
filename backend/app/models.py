"""SQLAlchemy ORM models."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import JSON, Column, DateTime, Float, ForeignKey, Integer, String, Table, Text, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

speaker_availability = Table(
    "speaker_availability",
    Base.metadata,
    Column("speaker_id", ForeignKey("speakers.id", ondelete="CASCADE"), primary_key=True),
    Column("slot_id", ForeignKey("timeslots.id", ondelete="CASCADE"), primary_key=True),
)

room_availability = Table(
    "room_availability",
    Base.metadata,
    Column("room_id", ForeignKey("rooms.id", ondelete="CASCADE"), primary_key=True),
    Column("slot_id", ForeignKey("timeslots.id", ondelete="CASCADE"), primary_key=True),
)

session_preferred_slots = Table(
    "session_preferred_slots",
    Base.metadata,
    Column("session_id", ForeignKey("sessions.id", ondelete="CASCADE"), primary_key=True),
    Column("slot_id", ForeignKey("timeslots.id", ondelete="CASCADE"), primary_key=True),
)

session_prerequisites = Table(
    "session_prerequisites",
    Base.metadata,
    Column("session_id", ForeignKey("sessions.id", ondelete="CASCADE"), primary_key=True),
    Column("prerequisite_id", ForeignKey("sessions.id", ondelete="RESTRICT"), primary_key=True),
)


class TimeSlot(Base):
    __tablename__ = "timeslots"
    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[str] = mapped_column(String(10))  # YYYY-MM-DD
    start_time: Mapped[str] = mapped_column(String(5))  # HH:MM
    end_time: Mapped[str] = mapped_column(String(5))


class Room(Base):
    __tablename__ = "rooms"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    capacity: Mapped[int] = mapped_column(Integer)
    equipment: Mapped[list] = mapped_column(JSON, default=list)
    availability: Mapped[list[TimeSlot]] = relationship(secondary=room_availability, lazy="selectin",
                                                        order_by=TimeSlot.id)


class Speaker(Base):
    __tablename__ = "speakers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    expertise: Mapped[list] = mapped_column(JSON, default=list)
    max_sessions: Mapped[int] = mapped_column(Integer, default=2)
    availability: Mapped[list[TimeSlot]] = relationship(secondary=speaker_availability, lazy="selectin",
                                                        order_by=TimeSlot.id)


class Session(Base):
    __tablename__ = "sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    speaker_id: Mapped[int] = mapped_column(ForeignKey("speakers.id", ondelete="RESTRICT"))
    estimated_attendance: Mapped[int] = mapped_column(Integer)
    duration_minutes: Mapped[int] = mapped_column(Integer)
    preferred_room_id: Mapped[Optional[int]] = mapped_column(ForeignKey("rooms.id", ondelete="RESTRICT"),
                                                             nullable=True)
    assigned_room_id: Mapped[Optional[int]] = mapped_column(ForeignKey("rooms.id", ondelete="RESTRICT"),
                                                            nullable=True)
    assigned_slot_id: Mapped[Optional[int]] = mapped_column(ForeignKey("timeslots.id", ondelete="RESTRICT"),
                                                            nullable=True)

    speaker: Mapped[Speaker] = relationship(lazy="joined")
    preferred_slots: Mapped[list[TimeSlot]] = relationship(secondary=session_preferred_slots, lazy="selectin",
                                                           order_by=TimeSlot.id)
    prerequisites: Mapped[list["Session"]] = relationship(
        secondary=session_prerequisites,
        primaryjoin=lambda: Session.id == session_prerequisites.c.session_id,
        secondaryjoin=lambda: Session.id == session_prerequisites.c.prerequisite_id,
        lazy="selectin",
        order_by=lambda: Session.id,
    )


class ScheduleRun(Base):
    __tablename__ = "schedule_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    algorithm: Mapped[str] = mapped_column(String(30))
    dataset: Mapped[str] = mapped_column(String(50), default="custom")
    status: Mapped[str] = mapped_column(String(20))
    score_total: Mapped[float] = mapped_column(Float, default=0.0)
    score_normalized: Mapped[float] = mapped_column(Float, default=0.0)
    score: Mapped[dict] = mapped_column(JSON, default=dict)
    runtime_ms: Mapped[float] = mapped_column(Float, default=0.0)
    scheduled_count: Mapped[int] = mapped_column(Integer, default=0)
    unscheduled_count: Mapped[int] = mapped_column(Integer, default=0)
    conflict_count: Mapped[int] = mapped_column(Integer, default=0)
    unscheduled: Mapped[list] = mapped_column(JSON, default=list)
    stats: Mapped[dict] = mapped_column(JSON, default=dict)
    validation: Mapped[dict] = mapped_column(JSON, default=dict)
    applied: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                 default=lambda: datetime.now(timezone.utc))
    assignments: Mapped[list["ScheduleAssignment"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", lazy="selectin"
    )


class ScheduleAssignment(Base):
    """Historic record; session/room/slot ids are intentionally not foreign keys so run history
    survives later edits to the dataset."""

    __tablename__ = "schedule_assignments"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("schedule_runs.id", ondelete="CASCADE"))
    session_id: Mapped[int] = mapped_column(Integer)
    room_id: Mapped[int] = mapped_column(Integer)
    slot_id: Mapped[int] = mapped_column(Integer)
    run: Mapped[ScheduleRun] = relationship(back_populates="assignments")


class AppState(Base):
    """Single-row key/value store (e.g. active dataset name)."""

    __tablename__ = "app_state"
    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))
