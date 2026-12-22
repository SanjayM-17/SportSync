# SportSync
## Smart Campus Sports Resource Allocation, Scheduling and Recommendation System

SportSync is a web-based campus sports facility and equipment booking platform designed to simplify sports resource allocation, scheduling and booking management within a college campus.

The application provides a centralized platform for students, coaches, faculty and administrators to manage sports facilities, equipment and booking schedules.

It integrates Data Structures and Algorithms, Database Management Systems, Operating Systems and Software Engineering concepts to provide reliable resource allocation, conflict detection, concurrency management and intelligent recommendations.

---

## 1. Problem Statement

Traditional campus sports booking processes often depend on manual communication and record keeping. This can lead to duplicate bookings, overlapping schedules, inefficient resource allocation and difficulties in managing equipment availability.

SportSync addresses these problems through a centralized web application that automates resource selection, booking validation, conflict detection, approval workflows and equipment allocation.

## 2. Project Objectives

- Centralize campus sports facility booking.
- Manage sports facilities and equipment.
- Detect overlapping and conflicting bookings.
- Prevent duplicate and invalid resource allocation.
- Support concurrent booking requests.
- Recommend suitable alternative facilities.
- Maintain accurate equipment availability.
- Implement role-based authentication and authorization.
- Maintain database consistency using transactions.
- Reduce manual administrative work.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Frontend | React |
| Programming Language | JavaScript |
| Backend | Python |
| Backend Framework | FastAPI |
| Database | MySQL |
| Database Toolkit | SQLAlchemy |
| Data Validation | Pydantic |
| Authentication | JWT |
| Password Hashing | Argon2 |
| Frontend Styling | Tailwind CSS |
| Frontend Build Tool | Vite |
| API Communication | Axios |
| Testing | Pytest |

## 4. System Architecture

SportSync follows a modular architecture consisting of a React frontend, FastAPI backend, four logical processing engines and a MySQL database.

### Frontend Layer
Provides role-specific interfaces for:
- Students
- Coaches
- Faculty
- Administrators

### Backend Layer
Handles:
- Authentication
- Booking requests
- Booking confirmation
- Booking approval and rejection
- Resource management
- Conflict detection
- Recommendations
- Database operations

### Processing Engines

**E1 – Filtering, Conflict Detection and Recommendation Engine**

Filters suitable facilities, validates booking requirements, identifies resource conflicts and recommends alternatives.

**E2 – Booking Transaction and Data Consistency Engine**

Manages booking creation, validation, equipment allocation, database transactions and rollback operations.

**E3 – Concurrency Control Engine**

Uses operating-system synchronization concepts such as mutex locks, semaphores and critical sections to coordinate simultaneous booking operations.

**E4 – Guided Selection and Access Control Engine**

Guides users through resource selection and enforces role-based access permissions.

### Database Layer

MySQL stores:
- Users
- Facilities
- Equipment
- TimeSlots
- Bookings

## 5. User Roles

### Student
- Register and log in.
- View sports and facilities.
- Check available time slots.
- Submit booking requests.
- View booking history.
- Cancel eligible bookings.

Student bookings initially receive Pending status and require Faculty approval.

### Coach
- View available resources.
- Submit booking requests.
- View booking history.
- Cancel eligible bookings.

Coach bookings are immediately Confirmed without Faculty approval.

### Faculty
- View pending student bookings.
- Approve or reject booking requests.
- Manage sports.
- Manage facilities.
- Manage equipment.
- Manage time slots.

### Administrator
- Manage sports.
- Manage facilities.
- Manage equipment.
- Manage time slots.
- Manage administrative resources and accounts as implemented.

Faculty is responsible for approving or rejecting student bookings.

## 6. Booking Workflow

### Student Booking

1. Student selects a sport.
2. Student selects a suitable facility.
3. Student selects a date and time slot.
4. Student selects required equipment.
5. The system validates the request.
6. The booking is created with Pending status.
7. Faculty reviews the booking.
8. Faculty approves or rejects the request.

### Coach Booking

1. Coach selects resources.
2. The system validates availability.
3. The booking is directly confirmed.
4. Required equipment is allocated.

### Faculty Approval

When a student booking is approved:
- The system verifies that the booking is Pending.
- Resource availability is checked again.
- Equipment availability is validated.
- The booking becomes Confirmed.
- Equipment quantity is reduced.
- The database transaction is committed.

### Booking Rejection

When a student booking is rejected:
- Its status changes to Rejected.
- Equipment is not deducted.
- The booking record is retained for history.

### Booking Cancellation

When a confirmed booking is cancelled:
- Its status changes to Cancelled.
- Reserved equipment is restored.
- Restoration must happen only once.
- Database consistency is maintained.

**Important business rule:** Equipment is deducted only after successful booking confirmation.

## 7. Conflict Detection

SportSync detects conflicts involving facilities, time slots, capacity, equipment and concurrent booking requests.

For interval overlap detection, the system uses:

`Conflict = (S1 < E2) AND (S2 < E1)`

Where:
- S1 and E1 represent the first booking interval.
- S2 and E2 represent the second booking interval.

If the expression is true, the two time intervals overlap.

Confirmed bookings block the relevant resource and time interval. Pending bookings do not block initial recommendations, but availability must be rechecked before confirmation.

## 8. Concurrency Control

Concurrency control prevents multiple users from incorrectly reserving the same resources simultaneously.

Relevant concepts include:

- Mutex locks
- Semaphores
- Mutual exclusion
- Critical sections
- Deadlock prevention
- Resource locking
- Lock timeout handling

The application coordinates booking operations using synchronization mechanisms and database transaction management.

## 9. Database Design

The application uses MySQL to maintain the following main entities:

| Table | Purpose |
|---|---|
| Users | Stores user accounts and roles |
| Facilities | Stores sports facility information |
| Equipment | Stores equipment details and quantities |
| TimeSlots | Stores facility scheduling information |
| Bookings | Stores booking requests and statuses |

Database consistency is maintained through appropriate keys, relationships, validation, transactions and rollback operations.

## 10. Project Structure

```text
SportSync/
│
├── backend/
│   ├── app/
│   │   ├── database/
│   │   ├── engines/
│   │   ├── routers/
│   │   ├── schemas/
│   │   ├── security/
│   │   ├── services/
│   │   └── main.py
│   ├── debug_recommendation.py
│   ├── requirements.txt
│   └── README.md
│
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   ├── App.jsx
│   │   ├── api.js
│   │   ├── auth.jsx
│   │   ├── index.css
│   │   ├── main.jsx
│   │   └── roles.js
│   ├── package.json
│   ├── package-lock.json
│   ├── vite.config.js
│   └── README.md
│
├── create_admin.py
├── test_concurrent_booking.py
├── .gitignore
└── README.md
```

## 11. Installation and Setup

### Prerequisites

- Python 3.11 or newer.
- Node.js and npm.
- MySQL Server.
- Git.

### Clone the Repository

```bash
git clone https://github.com/SanjayM-17/SportSync.git
cd SportSync
```

### Backend Setup

Create and activate a virtual environment:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Install backend dependencies:

```powershell
pip install -r backend/requirements.txt
```

Configure the backend environment using the provided example file:

```powershell
Copy-Item backend/.env.example backend/.env
```

Update the local database credentials and other required configuration values in `backend/.env`.

Create the required MySQL database and ensure the schema matches the backend implementation.

Start the backend:

```powershell
uvicorn backend.app.main:app --reload
```

Backend API:

`http://127.0.0.1:8000`

Swagger documentation:

`http://127.0.0.1:8000/docs`

### Frontend Setup

Open another terminal:

```powershell
cd frontend
npm install
```

Create the local frontend environment file:

```powershell
Copy-Item .env.example .env
```

Configure the required frontend environment variables.

Start the frontend:

```powershell
npm run dev
```

Open the URL displayed in the terminal, usually:

`http://localhost:5173`

## 12. Testing

SportSync requires functional, integration and concurrency testing.

### Functional Testing
- User registration and login.
- Student booking requests.
- Faculty approval and rejection.
- Coach immediate confirmation.
- Facility and equipment validation.
- Booking cancellation.
- Equipment restoration.
- Booking history.

### Concurrency Testing
- Simultaneous booking requests.
- Duplicate booking prevention.
- Facility conflicts.
- Equipment conflicts.
- Lock timeout handling.
- Transaction rollback.

### Performance Requirements

- Filtering target: within 2 seconds.
- Concurrency target: at least 50 parallel booking requests.

These are project targets and should be validated through actual test results.

## 13. Non-Functional Requirements

- Reliability: prevent invalid and duplicate successful bookings.
- Performance: efficient resource filtering and booking operations.
- Security: authentication and role-based access control.
- Consistency: maintain accurate database and equipment records.
- Maintainability: modular and reusable implementation.
- Usability: guided selection and understandable error messages.

## 14. Academic Concepts Integrated

**Data Structures and Algorithms**
- Searching
- Filtering
- Sorting
- Ranking
- Resource selection
- Conflict detection

**Database Management Systems**
- Relational database design
- SQL queries
- Primary and foreign keys
- Transactions
- ACID properties
- Data consistency

**Operating Systems**
- Threads
- Mutex locks
- Semaphores
- Mutual exclusion
- Critical sections
- Deadlock prevention
- Concurrency control

**Software Engineering**
- Modular architecture
- Separation of concerns
- Role-based workflows
- Functional requirements
- Non-functional requirements
- Testing and validation

## 15. Future Enhancements

Potential improvements include:
- Advanced recommendation algorithms.
- Real-time booking notifications.
- Calendar integration.
- Detailed usage analytics.
- Automated booking reminders.
- Enhanced administrative reporting.
- Mobile-friendly application improvements.

## 16. Conclusion

SportSync provides a centralized solution for campus sports facility and equipment management.

By combining React, FastAPI, MySQL, filtering algorithms, conflict detection, database transactions and operating-system synchronization concepts, the application aims to provide reliable and efficient resource allocation.

The system supports multiple user roles, structured booking workflows, equipment management and concurrency-aware resource allocation.

The project demonstrates the practical integration of core Computer Science Engineering concepts into a real-world campus management application.

---

**Repository:** https://github.com/SanjayM-17/SportSync

**Branch:** main