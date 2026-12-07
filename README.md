# Vaccine Scheduler Optimizer

A Flask + MongoDB web application that optimizes vaccination appointment scheduling using a **Python `heapq` Min-Heap Priority Queue** to allocate scarce hospital slots in strict priority order while balancing hospital load and enforcing operating hours.

---

## 1. Project Overview

Vaccine Scheduler Optimizer allows users to register, authenticate, book vaccination appointments by city and age category, and view their assigned hospital and appointment slot. Administrators authenticate via a separate role-protected admin portal to monitor hospital capacities, view bookings, and run the Min-Heap scheduling engine across pending requests.

---

## 2. Technology Stack

- **Backend:** Python 3.12+, Flask 3.1, Flask-CORS, Werkzeug Security
- **Database:** MongoDB + PyMongo
- **DSA Engine:** Python standard-library `heapq` (Min-Heap Priority Queue)
- **Frontend:** HTML5, CSS3, Vanilla JavaScript (Jinja2 templates)
- **Testing:** `pytest`, `selenium` (headless Chrome)
- **Configuration:** `python-dotenv`

---

## 3. Project Architecture

The previous dual-server layout (`connect.py` on port 5000 and `admin/admin.py` on port 5100) has been consolidated into a **single Flask application** with modular Blueprints so authentication, sessions, MongoDB access, and scheduling share one consistent backend:

```text
vaccine/
├── app.py                     # Unified Flask app factory, CORS, error handlers
├── connect.py                 # Backward-compatible entry point (`python connect.py`)
├── config.py                  # Environment-based configuration
├── db.py                      # MongoDB client, health checks, indexes, normalization
├── auth.py                    # User & admin auth blueprint, PBKDF2/scrypt hashing, RBAC
├── user_routes.py             # User dashboard, booking, result, legacy claim APIs
├── scheduler.py               # DSA Min-Heap priority queue scheduler
├── manage.py                  # CLI for admin creation & MongoDB backup
├── admin/
│   ├── __init__.py
│   ├── admin.py               # Re-exports admin_bp (no duplicate server)
│   ├── routes.py              # Protected admin dashboard & scheduling APIs
│   └── templates/
│       └── admin.html         # Admin console UI
├── static/
│   └── style.css              # Shared responsive stylesheet
├── templates/
│   ├── welcome.html           # Landing page
│   ├── register.html          # User registration
│   ├── login.html             # User login
│   ├── admin_login.html       # Admin portal login
│   ├── dashboard.html         # Protected user dashboard
│   ├── index.html             # Appointment booking form
│   ├── hospital.html          # Appointment schedule result page
│   └── error.html             # Clean error page
├── tests/
│   ├── conftest.py            # Isolated test DB fixtures
│   ├── test_dsa_scheduler.py  # DSA Min-Heap unit tests
│   ├── test_backend_api.py    # Auth, RBAC, booking, & DB error tests
│   └── test_selenium_e2e.py   # End-to-end Selenium browser tests
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## 4. MongoDB Database Setup

Database name: `vaccine` (configurable via `MONGO_DB_NAME`)

Collections:
- `schedule`: Hospital records (`Hospital Name`, `Address`, `Ownership Type`)
- `users`: Vaccination booking records (`bookingId`, `accountId`, `fullName`, `email`, `dob`, `category`, `vaccine`, `city`, `suggestedHospital`, `scheduledTime`, `slotReason`, `status`, `createdAt`, `updatedAt`)
- `accounts`: Authenticated user and admin accounts (`userId`, `fullName`, `email`, `passwordHash`, `role`, `createdAt`, `updatedAt`)

Startup automatically verifies MongoDB connectivity and creates non-destructive indexes (`accounts.email`, `accounts.userId`, sparse `users.bookingId`, `users.accountId`, `users.status`, `schedule.Address`).

---

## 5. Existing Database Preservation & Backup/Restore

All existing records in `vaccine.schedule` and `vaccine.users` are preserved untouched. Legacy booking records without `accountId` remain valid and backward-compatible. Users who booked prior to authentication can securely link legacy records from their dashboard by verifying **exact full name + date of birth + city + vaccine** (`POST /api/bookings/claim`).

### Backup Procedure

Run the included CLI command or `mongodump` directly:

```bash
python manage.py backup-db
# or:
mongodump --uri="mongodb://localhost:27017/" --db=vaccine --out=backups/vaccine_backup
```

### Restore Procedure

To restore from a `mongodump` backup directory:

```bash
mongorestore --uri="mongodb://localhost:27017/" --db=vaccine backups/vaccine_backup/vaccine
```

> Never run tests directly against the `vaccine` database. Both `pytest` and Selenium suites create isolated temporary databases (`vaccine_test_*` / `vaccine_selenium_*`) and drop only those temporary databases after execution.

---

## 6. Environment Configuration

Copy `.env.example` to `.env` and set your own values:

```bash
cp .env.example .env
```

Variables in `.env.example`:
- `SECRET_KEY`: Random hex string for Flask session signing
- `FLASK_DEBUG`: `false` in production
- `HOST` / `PORT`: Bind address and port (default `127.0.0.1:5000`)
- `CORS_ORIGINS`: Comma-separated allowed origins
- `SESSION_COOKIE_SECURE` / `SESSION_LIFETIME_MINUTES`: Session cookie settings
- `MONGO_URI`: MongoDB connection string (default `mongodb://localhost:27017/`)
- `MONGO_DB_NAME`: Database name (default `vaccine`)
- `MONGO_SERVER_SELECTION_TIMEOUT_MS`: Connection timeout in milliseconds
- `AUTO_BOOTSTRAP_ADMIN` / `ADMIN_NAME` / `ADMIN_EMAIL` / `ADMIN_PASSWORD`: Optional initial admin bootstrap settings

Never commit `.env` to version control (excluded in `.gitignore`).

---

## 7. Installation Instructions

1. Ensure Python 3.12+ and MongoDB (`mongod` running on `localhost:27017`) are installed.
2. Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

---

## 8. How to Run the Project

Start MongoDB if it is not already running, then start the unified Flask server:

```bash
python app.py
# or:
python connect.py
```

Open in your browser:
- Public Landing Page: `http://127.0.0.1:5000/`
- User Registration: `http://127.0.0.1:5000/register`
- User Login: `http://127.0.0.1:5000/login`
- User Dashboard: `http://127.0.0.1:5000/dashboard`
- Admin Login: `http://127.0.0.1:5000/admin/login`
- Admin Dashboard: `http://127.0.0.1:5000/admin`

---

## 9. How to Create the First Admin Account

Admin credentials are never hardcoded. Create an admin account via the CLI:

```bash
python manage.py create-admin --name "Admin User" --email "admin@example.com"
```

(You will be prompted securely for the password, minimum 8 characters.)

Alternatively, configure `ADMIN_NAME`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, and `AUTO_BOOTSTRAP_ADMIN=true` in your local `.env` for first-time startup seeding.

---

## 10. How to Run `pytest` (Backend & DSA Tests)

```bash
pytest -v tests/test_dsa_scheduler.py tests/test_backend_api.py
```

---

## 11. How to Run Selenium Tests

Ensure Google Chrome is installed, then run:

```bash
pytest -v tests/test_selenium_e2e.py
```

If any Selenium assertion fails, a PNG screenshot is automatically saved under `tests/screenshots/`.

---

## 12. DSA Priority Queue / Min-Heap Algorithm

The scheduling engine in `scheduler.py` uses Python's `heapq` Min-Heap across clearly separated stages:

1. **Pre-load Hospital State (`initialize_hospital_state`):** Once per scheduling run (not inside the loop), initialize per-hospital category usage (`infant: 10`, `senior: 10`, `elder: 5`, `young: 5`) and occupied time-slot sets from existing active scheduled bookings in MongoDB.
2. **Priority Calculation (`calculate_priority`):** Maps standardized categories to priority ranks:
   - `infant` → `0` (highest)
   - `senior` → `1`
   - `elder` → `2`
   - `young` → `3`
3. **Heap Insertion (`build_priority_heap`):** Pushes `(priority_rank, sequence_idx, stable_key, user_doc)` into the Min-Heap. The monotonic `sequence_idx` ensures deterministic FIFO tie-breaking for equal-priority applicants.
4. **Heap Extraction (`pop_next_user`):** Pops the highest-priority applicant in `O(log U)` time.
5. **City Matching & Capacity Validation (`find_city_hospitals`, `select_hospital_with_capacity`):** Uses word-boundary regex matching against hospital `Address`/`City` fields and selects the next hospital with remaining category capacity via round-robin rotation.
6. **Time-Slot Assignment (`assign_next_available_slot`):** Allocates the earliest non-conflicting 15-minute slot within hospital operating hours (`09:00–17:00`, rolling over to `09:00` the next day when a day fills up), preventing double-booked timestamps.
7. **Persistence:** Updates each booking document in MongoDB by its unique `_id`. Already-scheduled bookings are preserved across repeated runs.

---

## 13. Time Complexity

Let $U$ = pending bookings, $H$ = total hospitals, $H_c \le H$ = hospitals in a user's city, and $S$ = existing scheduled bookings:

- Pre-loading capacity & occupied slots: $O(S + H)$
- Building Min-Heap (`heapq.heappush` for $U$ users): $O(U \log U)$
- Extracting $U$ users (`heapq.heappop`): $O(\log U)$ per extraction $\implies O(U \log U)$ total
- City filtering & round-robin hospital/slot selection: $O(H)$ per user $\implies O(U \cdot H)$
- **Overall Time Complexity:** $O(S + U \log U + U \cdot H)$
- **Space Complexity:** $O(U + H + S)$

---

## 14. Common Errors & Solutions

| Error / Symptom | Cause | Solution |
| :--- | :--- | :--- |
| `503 Database service is currently unavailable` | MongoDB (`mongod`) is not running or `MONGO_URI` is incorrect | Start `mongod` and verify `MONGO_URI` in `.env` |
| `401 Authentication required` on `/api/*` | User session expired or not logged in | Sign in at `/login` or `/admin/login` |
| `403 Admin privileges required` | Normal user attempted to access admin endpoint/page | Log in with an admin account created via `manage.py create-admin` |
| `409 An active booking for this vaccine and city already exists` | Duplicate active booking submission | View or cancel your existing booking on `/dashboard` |
| `No hospital in your city` | Entered city does not match any hospital `Address` | Check spelling or try a supported city (e.g. `Vashi`, `Nerul`, `Panvel`, `Airoli`) |
| `No slot available in your city` | All hospitals in that city reached category capacity | Wait for new capacity or cancel unused bookings |
