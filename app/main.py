from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, status
from fastapi.responses import JSONResponse

from app.database import init_db
from app.schemas import (
    CancelRegistrationRequest,
    ErrorResponse,
    EventCreate,
    EventResponse,
    RegistrationCreate,
    RegistrationResponse,
)
from app.services import (
    DuplicateRegistrationError,
    EventFullError,
    EventNameExistsError,
    EventNotFoundError,
    RegistrationNotFoundError,
    cancel_registration,
    create_event,
    get_event,
    list_active_registrations,
    list_events,
    register_user,
)

@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Event Registration System",
    description=(
        "API for creating events, managing registrations, and handling "
        "seat limits with concurrency-safe operations."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(EventNotFoundError)
async def event_not_found_handler(_, exc: EventNotFoundError):
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": str(exc)},
    )


@app.exception_handler(EventNameExistsError)
async def event_name_exists_handler(_, exc: EventNameExistsError):
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": str(exc)},
    )


@app.exception_handler(EventFullError)
async def event_full_handler(_, exc: EventFullError):
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": str(exc)},
    )


@app.exception_handler(DuplicateRegistrationError)
async def duplicate_registration_handler(_, exc: DuplicateRegistrationError):
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": str(exc)},
    )


@app.exception_handler(RegistrationNotFoundError)
async def registration_not_found_handler(_, exc: RegistrationNotFoundError):
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": str(exc)},
    )


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post(
    "/events",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        409: {"model": ErrorResponse, "description": "Event name already exists"},
        422: {"model": ErrorResponse, "description": "Validation error"},
    },
)
def create_event_endpoint(payload: EventCreate):
    return create_event(
        name=payload.name,
        total_seats=payload.total_seats,
        event_date=payload.event_date,
    )


@app.get(
    "/events",
    response_model=list[EventResponse],
)
def list_events_endpoint(
    upcoming_only: bool = Query(
        False,
        description="If true, return only events with a future date.",
    ),
    sort_by_date: bool = Query(
        True,
        description="If true, sort events by date ascending.",
    ),
):
    return list_events(upcoming_only=upcoming_only, sort_by_date=sort_by_date)


@app.get(
    "/events/{event_id}",
    response_model=EventResponse,
    responses={404: {"model": ErrorResponse}},
)
def get_event_endpoint(event_id: int):
    return get_event(event_id)


@app.get(
    "/events/{event_id}/registrations",
    response_model=list[RegistrationResponse],
    responses={404: {"model": ErrorResponse}},
)
def list_registrations_endpoint(event_id: int):
    return list_active_registrations(event_id)


@app.post(
    "/registrations",
    response_model=RegistrationResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"model": ErrorResponse, "description": "Event not found"},
        409: {
            "model": ErrorResponse,
            "description": "Event full or duplicate registration",
        },
    },
)
def register_user_endpoint(payload: RegistrationCreate):
    return register_user(user_name=payload.user_name, event_id=payload.event_id)


@app.post(
    "/registrations/cancel",
    response_model=RegistrationResponse,
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Event or active registration not found",
        },
    },
)
def cancel_registration_endpoint(payload: CancelRegistrationRequest):
    return cancel_registration(
        user_name=payload.user_name,
        event_id=payload.event_id,
    )
