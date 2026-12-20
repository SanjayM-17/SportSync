# SportSync Frontend

## Setup

1. Install Node.js 18 or later.
2. Run `npm install`.
3. Copy `.env.example` to `.env` and set the backend URL.
4. Start with `npm run dev`.

## Environment

```env
VITE_USE_MOCK=false
VITE_API_URL=http://127.0.0.1:8000
```

Use `VITE_USE_MOCK=false` for the FastAPI backend. Mock mode is only for a limited local demonstration and does not represent the production booking workflow.

## Supported roles

- Student: submits bookings; requests remain Pending until Faculty approval.
- Coach: can book facilities; bookings are confirmed immediately.
- Faculty: reviews Student booking requests and can manage sports resources through authorized backend endpoints.
- Administrator: reviews Faculty registrations and can manage sports resources through authorized backend endpoints. Administrators cannot approve or reject Student bookings.

## Backend connection

The frontend uses `/auth/register`, `/auth/login`, `/auth/me`, `/auth/logout`, `/facilities`, `/slots`, `/equipment`, `/bookings/confirm`, `/bookings`, `/bookings/pending`, `/bookings/{booking_id}/review`, and `/resources/*` endpoints from the matching SportSync FastAPI backend. Enable CORS for the Vite origin (normally `http://localhost:5173`).

The current backend does not expose resource catalogue GET/list endpoints or the previously referenced admin overview, conflicts, utilization, sports catalogue, and user-management endpoints. The frontend does not call those unsupported endpoints.
