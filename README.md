# Event Registration System API

A FastAPI-based event registration system with SQLite storage, seat validation, and safe concurrent registrations.

Built for the **Innovaxel Take-Home Assessment**.

## Features

- **Create Event** — unique name, positive seats, future date validation
- **Register User** — prevents overbooking and duplicate registrations
- **View Events** — available seats, active registration counts, sort by date, filter upcoming
- **Cancel Registration** — frees seat; cancelled users excluded from active list
- **Concurrency safety** — SQLite `BEGIN IMMEDIATE` transactions + partial unique index

## Tech Stack

- Python 3.11+
- FastAPI
- SQLite (persistent storage in `data/events.db`)
- Pydantic for validation
- pytest for tests

## Setup

```bash
# Create virtual environment (recommended)
python -m venv .venv

# Windows
.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Run the Server

```bash
python run.py
```

API docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| POST | `/events` | Create a new event |
| GET | `/events` | List events (`?upcoming_only=true`, `?sort_by_date=true`) |
| GET | `/events/{id}` | Get event details |
| GET | `/events/{id}/registrations` | List active registrations |
| POST | `/registrations` | Register a user for an event |
| POST | `/registrations/cancel` | Cancel a registration |

## Example Usage

### Create an event

```bash
curl -X POST http://127.0.0.1:8000/events \
  -H "Content-Type: application/json" \
  -d "{\"name\": \"Tech Meetup\", \"total_seats\": 100, \"event_date\": \"2026-12-01T18:00:00+00:00\"}"
```

### Register a user

```bash
curl -X POST http://127.0.0.1:8000/registrations \
  -H "Content-Type: application/json" \
  -d "{\"user_name\": \"Alice\", \"event_id\": 1}"
```

### List upcoming events (sorted by date)

```bash
curl "http://127.0.0.1:8000/events?upcoming_only=true&sort_by_date=true"
```

### Cancel a registration

```bash
curl -X POST http://127.0.0.1:8000/registrations/cancel \
  -H "Content-Type: application/json" \
  -d "{\"user_name\": \"Alice\", \"event_id\": 1}"
```

## Run Tests

```bash
pytest -v
```

## Design Decisions

### Race condition prevention

Registration uses `BEGIN IMMEDIATE` transactions so seat checks and inserts are atomic. A partial unique index on `(event_id, user_name)` where `status = 'active'` blocks duplicate active registrations even under concurrent requests.

### Seat counting

Available seats are computed as `total_seats - active_registrations` rather than stored separately, avoiding drift from manual counter updates.

### Cancelled registrations

Cancellations set `status = 'cancelled'` instead of deleting rows, preserving audit history while keeping active counts accurate.

## Project Structure

```
├── app/
│   ├── main.py        # FastAPI routes
│   ├── schemas.py     # Request/response models
│   ├── services.py    # Business logic
│   ├── database.py    # SQLite setup & transactions
│   └── config.py      # Paths & settings
├── tests/
│   └── test_api.py    # API & concurrency tests
├── requirements.txt
├── run.py
└── README.md
```

## Repository Naming (Submission)

Rename your GitHub repo to:

```
B0626 - [Your Name] - Innovaxel - [Role]
```

Replace `[Your Name]` and `[Role]` before submitting.
