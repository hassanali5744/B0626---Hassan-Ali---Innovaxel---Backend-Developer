from datetime import datetime, timezone

from app.database import _utc_now_iso, get_connection, transaction


class EventNotFoundError(Exception):
    pass


class EventNameExistsError(Exception):
    pass


class EventFullError(Exception):
    pass


class DuplicateRegistrationError(Exception):
    pass


class RegistrationNotFoundError(Exception):
    pass


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _row_to_event(row, active_count: int) -> dict:
    total_seats = row["total_seats"]
    return {
        "id": row["id"],
        "name": row["name"],
        "total_seats": total_seats,
        "event_date": _parse_datetime(row["event_date"]),
        "available_seats": total_seats - active_count,
        "total_registrations": active_count,
        "created_at": _parse_datetime(row["created_at"]),
    }


def create_event(name: str, total_seats: int, event_date: datetime) -> dict:
    created_at = _utc_now_iso()
    event_date_iso = event_date.isoformat()

    try:
        with transaction() as conn:
            cursor = conn.execute(
                """
                INSERT INTO events (name, total_seats, event_date, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (name, total_seats, event_date_iso, created_at),
            )
            event_id = cursor.lastrowid

            row = conn.execute(
                "SELECT * FROM events WHERE id = ?", (event_id,)
            ).fetchone()

    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise EventNameExistsError(
                f"An event with the name '{name}' already exists."
            ) from exc
        raise

    return _row_to_event(row, active_count=0)


def list_events(
    *,
    upcoming_only: bool = False,
    sort_by_date: bool = True,
) -> list[dict]:
    query = """
        SELECT
            e.*,
            COALESCE(SUM(CASE WHEN r.status = 'active' THEN 1 ELSE 0 END), 0)
                AS active_count
        FROM events e
        LEFT JOIN registrations r ON r.event_id = e.id
    """
    params: list = []
    where_clauses: list[str] = []

    if upcoming_only:
        where_clauses.append("e.event_date > ?")
        params.append(datetime.now(timezone.utc).replace(microsecond=0).isoformat())

    if where_clauses:
        query += " WHERE " + " AND ".join(where_clauses)

    query += " GROUP BY e.id"

    if sort_by_date:
        query += " ORDER BY e.event_date ASC"
    else:
        query += " ORDER BY e.id ASC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return [_row_to_event(row, active_count=row["active_count"]) for row in rows]


def get_event(event_id: int) -> dict:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
        if row is None:
            raise EventNotFoundError(f"Event with id {event_id} not found.")

        active_count = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM registrations
            WHERE event_id = ? AND status = 'active'
            """,
            (event_id,),
        ).fetchone()["count"]

    return _row_to_event(row, active_count=active_count)


def register_user(user_name: str, event_id: int) -> dict:
    registered_at = _utc_now_iso()

    try:
        with transaction() as conn:
            event = conn.execute(
                "SELECT id, total_seats FROM events WHERE id = ?",
                (event_id,),
            ).fetchone()

            if event is None:
                raise EventNotFoundError(f"Event with id {event_id} not found.")

            active_count = conn.execute(
                """
                SELECT COUNT(*) AS count
                FROM registrations
                WHERE event_id = ? AND status = 'active'
                """,
                (event_id,),
            ).fetchone()["count"]

            if active_count >= event["total_seats"]:
                raise EventFullError(
                    f"Event with id {event_id} is full. No seats available."
                )

            cursor = conn.execute(
                """
                INSERT INTO registrations (event_id, user_name, registered_at, status)
                VALUES (?, ?, ?, 'active')
                """,
                (event_id, user_name, registered_at),
            )
            registration_id = cursor.lastrowid

            row = conn.execute(
                "SELECT * FROM registrations WHERE id = ?",
                (registration_id,),
            ).fetchone()

    except EventNotFoundError:
        raise
    except EventFullError:
        raise
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise DuplicateRegistrationError(
                f"User '{user_name}' is already registered for event {event_id}."
            ) from exc
        raise

    return {
        "id": row["id"],
        "event_id": row["event_id"],
        "user_name": row["user_name"],
        "registered_at": _parse_datetime(row["registered_at"]),
        "status": row["status"],
    }


def cancel_registration(user_name: str, event_id: int) -> dict:
    with transaction() as conn:
        event = conn.execute(
            "SELECT id FROM events WHERE id = ?",
            (event_id,),
        ).fetchone()

        if event is None:
            raise EventNotFoundError(f"Event with id {event_id} not found.")

        registration = conn.execute(
            """
            SELECT * FROM registrations
            WHERE event_id = ? AND user_name = ? COLLATE NOCASE AND status = 'active'
            """,
            (event_id, user_name),
        ).fetchone()

        if registration is None:
            raise RegistrationNotFoundError(
                f"No active registration found for user '{user_name}' "
                f"on event {event_id}."
            )

        conn.execute(
            """
            UPDATE registrations
            SET status = 'cancelled'
            WHERE id = ?
            """,
            (registration["id"],),
        )

        row = conn.execute(
            "SELECT * FROM registrations WHERE id = ?",
            (registration["id"],),
        ).fetchone()

    return {
        "id": row["id"],
        "event_id": row["event_id"],
        "user_name": row["user_name"],
        "registered_at": _parse_datetime(row["registered_at"]),
        "status": row["status"],
    }


def list_active_registrations(event_id: int) -> list[dict]:
    with get_connection() as conn:
        event = conn.execute(
            "SELECT id FROM events WHERE id = ?",
            (event_id,),
        ).fetchone()

        if event is None:
            raise EventNotFoundError(f"Event with id {event_id} not found.")

        rows = conn.execute(
            """
            SELECT * FROM registrations
            WHERE event_id = ? AND status = 'active'
            ORDER BY registered_at ASC
            """,
            (event_id,),
        ).fetchall()

    return [
        {
            "id": row["id"],
            "event_id": row["event_id"],
            "user_name": row["user_name"],
            "registered_at": _parse_datetime(row["registered_at"]),
            "status": row["status"],
        }
        for row in rows
    ]
