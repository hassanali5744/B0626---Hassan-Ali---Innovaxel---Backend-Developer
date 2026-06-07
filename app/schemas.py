from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EventCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    total_seats: int = Field(..., gt=0)
    event_date: datetime

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Event name cannot be empty or whitespace only.")
        return cleaned

    @field_validator("event_date")
    @classmethod
    def must_be_future(cls, value: datetime) -> datetime:
        now = datetime.now(value.tzinfo) if value.tzinfo else datetime.now()
        if value <= now:
            raise ValueError("Event date must be in the future.")
        return value


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    total_seats: int
    event_date: datetime
    available_seats: int
    total_registrations: int
    created_at: datetime


class RegistrationCreate(BaseModel):
    user_name: str = Field(..., min_length=1, max_length=200)
    event_id: int = Field(..., gt=0)

    @field_validator("user_name")
    @classmethod
    def strip_user_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("User name cannot be empty or whitespace only.")
        return cleaned


class RegistrationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: int
    user_name: str
    registered_at: datetime
    status: str


class CancelRegistrationRequest(BaseModel):
    user_name: str = Field(..., min_length=1, max_length=200)
    event_id: int = Field(..., gt=0)

    @field_validator("user_name")
    @classmethod
    def strip_user_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("User name cannot be empty or whitespace only.")
        return cleaned


class ErrorResponse(BaseModel):
    detail: str
