# SportSync frontend
npm install
npm run dev        # open the printed link (http://localhost:5173)

## Two modes (.env)
- VITE_USE_MOCK=true  : built-in mock booking and auth flows. Works with no backend. Try booking Badminton Court 2 at 07:00-08:00 to see a rejection plus alternatives.
- VITE_USE_MOCK=false : calls the backend at VITE_API_URL. Booking request/response shapes follow Handbook 4.19; update the ENDPOINTS table in src/api.js if your existing routes differ. Enable CORS for http://localhost:5173.

## Authentication API contract

The login and registration UI uses these proposed backend routes; the frontend repository does not include auth server code or database migrations:

- `POST /auth/login` accepts `{ user_id, password, role, remember_me }`. Return either `{ user: { user_id, user_role, ... }, access_token? }` or the user fields at the response root. The server must verify the password and requested role.
- `GET /auth/me` returns the authenticated user. The frontend calls it before showing protected routes and when restoring a saved login.
- `POST /auth/register` accepts the registration form fields (`full_name`, `email`, `mobile_number`, `user_id`, `password`, `college_name`, `department`, `academic_year`, `semester`, `user_role`) and role-specific fields (`club_name`, `sport_type`, `staff_id`, `designation`). Hash passwords on the server and reject administrator self-registration.
- `POST /auth/forgot-password` accepts `{ user_id, role }` and should respond without revealing whether an account exists.
- `POST /auth/logout` invalidates the server session when cookie sessions are used.

Role values are `Student`, `Sports Club / Team`, `Coach / PE Staff`, and `Sports / Resource Administrator`. The frontend checks the returned role and restricts administrator routes; the backend must enforce authorization on every protected endpoint. Prefer an HttpOnly, Secure, SameSite session cookie. If using bearer tokens, the frontend attaches the returned token to requests; “Remember me” controls whether client auth state is stored in session or local storage.

Mock mode supports signup and login only for the current page session; it does not persist accounts, hash passwords, or provide real authentication. Wire the routes above to the existing backend before using real accounts.
