# SportSync Backend

FastAPI backend for the SportSync campus sports resource booking system.

## Requirements

- Python 3.11 or newer
- MySQL with the `sportsync_v2` database created
- MySQL tables and columns matching the SportSync database schema

## Setup

From the directory that contains the `backend` folder:

```bash
python -m venv .venv
```

Activate the virtual environment, then install dependencies:

```bash
python -m pip install -r backend/requirements.txt
```

Create the local environment file:

```bash
copy backend\.env.example backend\.env
```

On macOS/Linux:

```bash
cp backend/.env.example backend/.env
```

Edit `backend/.env` and set `DATABASE_URL` and a strong `JWT_SECRET_KEY`.
Do not commit `.env` to source control.

## Run

From the directory that contains the `backend` folder:

```bash
uvicorn backend.app.main:app --reload
```

API documentation:

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Health check: http://127.0.0.1:8000/health

## Important booking rules

- Student bookings are created as `Pending`.
- Only Faculty can approve or reject Student bookings.
- Coach bookings are immediately `Confirmed`.
- Faculty and Administrators can manage facilities, timeslots, and equipment.
- Equipment stock is deducted only when a booking becomes `Confirmed`.
- Cancelling a confirmed booking restores the quantity reserved by that booking.
- Recommendations do not create bookings or reserve resources.

The Python resource locks are process-local. Database transactions and row locks remain
necessary for consistency when running multiple server workers.

## Environment and security

The original uploaded `.env` file is intentionally not included in this archive.
Create your own local `.env` from `.env.example`. Never share production credentials
or JWT signing secrets.
