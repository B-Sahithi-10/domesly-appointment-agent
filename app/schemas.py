"""Boundary validation shared by API, MCP and the scheduler."""
from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Member = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Status = Literal["booked", "cancelled"]

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Window(Strict):
    starts_at: datetime
    ends_at: datetime

    @field_validator("starts_at", "ends_at")
    @classmethod
    def aware(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Use a timezone-aware ISO 8601 datetime.")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def valid_window(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("End must follow start.")
        return self

class Book(Window):
    title: Text
    members: list[Member] = Field(min_length=1, max_length=30)

class MemberChange(Strict):
    member: Member

class ChatRequest(Strict):
    session_id: UUID
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]

class Report(Strict):
    query: str = Field(max_length=250)
    status: Status = "booked"
    limit: int = Field(default=20, ge=1, le=100)
