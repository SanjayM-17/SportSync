# SportSync — Smart Campus Sports Resource Allocation

SportSync is a role-based college sports facility booking application built with React, FastAPI and MySQL. It supports facility discovery, scheduling, equipment selection, recommendations, booking review and resource administration.

## Roles and permissions

- **Student / Sports Club or Team:** register and sign in, find facilities by sport and capacity, submit booking requests, view booking history and cancel eligible future requests.
- **Faculty / Coach / PE Staff:** view pending booking requests, approve or reject requests, and view campus booking history.
- **Sports / Resource Administrator:** manage the sports catalogue, facilities, timeslots, equipment stock, user account status, Faculty registrations, bookings and CSV reports.

## Facility-to-sport rule

A facility supports **exactly one sport**. For example, Badminton Court 1 supports Badminton only; Basketball Court 1 supports Basketball only. Administrators select one sport when creating or editing a facility. Students see only facilities whose `sport_type` matches the selected sport.

## Booking and resource policy

1. Students submit a booking request; its status is **Pending**.
2. Pending requests do not reserve a facility, timeslot or equipment stock. Multiple users may request the same facility/time.
3. Faculty approval revalidates the facility, exact timeslot, sport compatibility, capacity and equipment stock.
4. If all checks pass, the booking changes to **Confirmed** and equipment stock is deducted within the same database transaction.
5. If another booking already occupies the facility/time or equipment stock is insufficient, approval fails and the request remains Pending. No stock is deducted.
6. Rejection changes the request to **Rejected** and does not change inventory.
7. Cancelling a future Pending request changes only its status. Cancelling a future Confirmed booking releases the facility/time and restores its equipment quantity.

## Project structure

```text
SportSync/
├── backend/
│   ├── app/
│   │   ├── database/
│   │   ├── engines/
│   │   ├── routers/
│   │   ├── schemas/
│   │   ├── security/
│   │   └── services/
│   ├── migrations/
│   └── .env.example
├── frontend/
│   ├── src/
│   │   └── pages/
│   └── .env.example
├── create_admin.py
├── requirements.txt
├── test_concurrent_booking.py
└── README.md
```

## Setup (Windows PowerShell)

### 1. Prerequisites

- Python 3.11 or newer (Python 3.12 is recommended)
- Node.js 20 or newer and npm
- MySQL 8.x

### 2. Create the MySQL database

Create the database used in your connection string, for example:

```sql
CREATE DATABASE sportsync_v2 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

The application expects the core tables `users`, `facilities`, `timeslots`, `equipment` and `bookings` to exist. Use the schema already supplied by your course/project database.

### 3. Configure the backend

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item backend\.env.example backend\.env
```

Edit `backend/.env` and set `DATABASE_URL` and a long random `JWT_SECRET_KEY`. Do not commit `.env`.

### 4. Apply the SportSync catalogue migration

```powershell
python backend\migrations\002_sports_catalogue_and_pending_policy.py
```

This creates the `sports` catalogue and imports sport names already present in facilities/equipment.

**Existing database inventory note:** the earlier version deducted equipment when a request became Pending. If your current database contains such legacy Pending requests, inspect the following query first:

```sql
SELECT equipment_id, SUM(equipment_quantity) AS pending_quantity
FROM bookings
WHERE booking_status='Pending' AND equipment_id IS NOT NULL
GROUP BY equipment_id;
```

Only if those quantities were previously deducted from `available_quantity`, run the one-time repair:

```powershell
python backend\migrations\002_sports_catalogue_and_pending_policy.py --restore-pending-stock
```

The repair records its execution and will not run twice. Do not use this flag if Pending requests were never deducted from stock.

### 5. Create the first Administrator account

After the database and environment are configured, run:

```powershell
python create_admin.py
```

Enter the administrator details and password when prompted. The password is hashed before it is stored.

### 6. Start the backend

From the project root (with the virtual environment activated):

```powershell
uvicorn backend.app.main:app --reload
```

API documentation: `http://127.0.0.1:8000/docs`

### 7. Start the frontend

Open a second PowerShell terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`. Ensure `VITE_USE_MOCK=false` so the frontend uses FastAPI.

## Main API groups

- Authentication: `/auth/*`
- Student selection: `POST /facilities`, `POST /slots`, `POST /equipment`
- Booking: `/bookings/*`
- Faculty review: `GET /bookings/pending`, `POST /bookings/{booking_id}/review`
- Resource management: `/resources/facilities`, `/resources/slots`, `/resources/equipment`
- Administrator: `/admin/overview`, `/admin/sports`, `/admin/faculty/pending`, `/admin/users`

## Concurrency and correctness

The approval path locks the booking, facility, timeslot and selected equipment rows. It rechecks the booking overlap against Confirmed records and deducts stock only after all validation succeeds. The database transaction commits the status change and inventory deduction together. Pending requests are deliberately excluded from facility conflict queries.

## Security and configuration

- JWT bearer authentication is used for protected endpoints.
- Password hashing and role checks are handled by the existing authentication service.
- Keep credentials in local `.env` files only.
- The archive intentionally excludes virtual environments, `node_modules`, build output, Git metadata and secret-bearing `.env` files.

## Concurrent request check

`test_concurrent_booking.py` sends two requests for the same facility/time. Under the current policy, both may be created as Pending; when Faculty approves them, only one overlapping request can become Confirmed. Supply a valid access token and test record IDs before running it.
