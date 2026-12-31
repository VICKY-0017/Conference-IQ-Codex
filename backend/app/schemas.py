"""Pydantic request/response schemas with input validation."""
from __future__ import annotations

import re
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _unique_ids(v: list[int]) -> list[int]:
    if any(i < 1 for i in v):
        raise ValueError("ids must be positive integers")
    return sorted(set(v))


class TimeSlotIn(_In):
    date: str = Field(..., description="YYYY-MM-DD")
    start_time: str = Field(..., description="HH:MM (24h)")
    end_time: str = Field(..., description="HH:MM (24h)")

    @field_validator("date")
    @classmethod
    def _date(cls, v: str) -> str:
        try:
            return date.fromisoformat(v).isoformat()
        except ValueError:
            raise ValueError("date must be a valid YYYY-MM-DD date")

    @field_validator("start_time", "end_time")
    @classmethod
    def _time(cls, v: str) -> str:
        if not TIME_RE.match(v):
            raise ValueError("time must be HH:MM (00:00-23:59)")
        return v

    @model_validator(mode="after")
    def _order(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class RoomIn(_In):
    name: str = Field(..., min_length=1, max_length=100)
    capacity: int = Field(..., ge=1, le=100_000)
    equipment: list[str] = Field(default_factory=list, max_length=30)
    availability_slot_ids: list[int] = Field(default_factory=list, max_length=500)

    @field_validator("equipment")
    @classmethod
    def _equip(cls, v: list[str]) -> list[str]:
        out = []
        for e in v:
            e = e.strip()
            if not e or len(e) > 50:
                raise ValueError("equipment items must be 1-50 characters")
            if e not in out:
                out.append(e)
        return out

    @field_validator("availability_slot_ids")
    @classmethod
    def _ids(cls, v: list[int]) -> list[int]:
        return _unique_ids(v)


class SpeakerIn(_In):
    name: str = Field(..., min_length=1, max_length=100)
    expertise: list[str] = Field(default_factory=list, max_length=30)
    max_sessions: int = Field(2, ge=1, le=50)
    availability_slot_ids: list[int] = Field(default_factory=list, max_length=500)

    @field_validator("expertise")
    @classmethod
    def _exp(cls, v: list[str]) -> list[str]:
        out = []
        for e in v:
            e = e.strip()
            if not e or len(e) > 50:
                raise ValueError("expertise items must be 1-50 characters")
            if e not in out:
                out.append(e)
        return out

    @field_validator("availability_slot_ids")
    @classmethod
    def _ids(cls, v: list[int]) -> list[int]:
        return _unique_ids(v)


class SessionIn(_In):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field("", max_length=2000)
    speaker_id: int = Field(..., ge=1)
    estimated_attendance: int = Field(..., ge=1, le=100_000)
    duration_minutes: int = Field(..., ge=1, le=1440)
    prerequisite_ids: list[int] = Field(default_factory=list, max_length=100)
    preferred_slot_ids: list[int] = Field(default_factory=list, max_length=500)
    preferred_room_id: Optional[int] = Field(None, ge=1)

    @field_validator("prerequisite_ids", "preferred_slot_ids")
    @classmethod
    def _ids(cls, v: list[int]) -> list[int]:
        return _unique_ids(v)


class GenerateIn(_In):
    algorithm: Literal["greedy", "backtracking"]
    apply: bool = True
    time_limit_s: Optional[float] = Field(None, gt=0, le=120)
    node_limit: Optional[int] = Field(None, ge=1, le=5_000_000)


class CompareIn(_In):
    time_limit_s: Optional[float] = Field(None, gt=0, le=120)
    node_limit: Optional[int] = Field(None, ge=1, le=5_000_000)


class AssignmentIn(_In):
    session_id: int
    room_id: int
    slot_id: int


class ValidateIn(_In):
    assignments: Optional[list[AssignmentIn]] = Field(None, max_length=10_000)
    run_id: Optional[int] = None


class DatasetResetIn(_In):
    dataset: str = Field("primary", min_length=1, max_length=50)
