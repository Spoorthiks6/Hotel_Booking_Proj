# Hotel Booking & Dynamic Pricing Platform

A full-stack booking application built with **React (Vite), FastAPI, MongoDB, and PostgreSQL**.

## Upgrade status

The Node/Express backend has been replaced by the FastAPI implementation.
Phase 1 retains the existing React application and restores its core booking,
staff-management, pricing, review, and analytics workflows. Phase 2 adds Google
OpenID Connect sign-in while preserving password-based authentication and
existing user roles. Phase 3 adds incremental MongoDB-to-PostgreSQL analytics
ETL and moves dashboard reads to PostgreSQL analytics tables. Phase 4 adds
scikit-learn models for price suggestions, cancellation risk, and guest segments.
Phase 5 adds a database-grounded AI assistant, analytics reports, and human-
reviewed content generation. Phase 6 adds dedicated React pages for the ML and AI
features while retaining the existing dashboards.
Phases 7–8 add parameterized AWS deployment assets and project, architecture,
data, testing, and operations documentation. The private S3 data bucket and
CSV-validation Lambda are deployed and the S3-triggered validation flow has
been tested. EC2 hosting, Atlas, HTTPS, CloudWatch alarms, and the AWS Budget
still need account-specific configuration and approval.

### Local quick start

Requirements: Docker with the Compose plugin, and Python 3.12+ for generating
and validating local datasets.

```bash
cp .env.example .env
# Edit .env and replace the local PostgreSQL password and JWT secret values.
# For an existing MongoDB deployment, keep its previous JWT_SECRET to preserve
# existing Node-issued sessions and allow old bcrypt password hashes to migrate.
docker compose up --build
```

The React app is served at `http://localhost:5173`; FastAPI health endpoints are
at `http://localhost:8000/api/health` and
`http://localhost:8000/api/health/ready`. MongoDB and PostgreSQL are only
reachable inside the Compose network; database ports are not published to the
host.

Generate the default synthetic datasets and run the Phase 0 data tests:

```bash
python3 data/generate_synthetic.py
python3 -m unittest tests.unit.test_data_generation
```

The generated CSVs are written to `data/generated/` and are not tracked by Git.
To validate a user-supplied Kaggle Hotel Booking Demand CSV, place it at
`data/datasets/hotel_bookings.csv` and run:

```bash
python3 -m data.kaggle_loader
```

The project does not download or redistribute the Kaggle dataset. See
[`docs/dataset_documentation.md`](docs/dataset_documentation.md) for the source
schema and synthetic-data definitions.

### Phase 1 backend tests

The FastAPI API implements customer/staff/admin auth and booking workflows,
hotel/room management, reviews, date-range overrides, and the four staff
analytics endpoints. Run the containerized FastAPI stack to exercise the API.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements-dev.txt
JWT_SECRET=local-test-secret-change-me \
  pytest -q
```

The booking lock guarantee depends on the MongoDB unique index
`(room, date)`, not an application-level availability check. Indexes are
created when the FastAPI application starts. For a live concurrent check, use
the isolated test database and instructions in
[`docs/concurrency_test_results.md`](docs/concurrency_test_results.md); the
script saves observed output under `docs/` and deliberately creates one booking.

### Google sign-in setup

Google sign-in is enabled when both `GOOGLE_CLIENT_ID` and
`GOOGLE_CLIENT_SECRET` are set in `.env`. In Google Cloud Console, configure
the OAuth consent screen and add this exact authorized redirect URI:

```text
http://localhost:8000/api/auth/google/callback
```

Set `GOOGLE_REDIRECT_URI` to the registered URI and `FRONTEND_URL` to the
frontend origin. For production, use HTTPS for both URLs and set a separate,
long random `OAUTH_SESSION_SECRET`; when omitted, the API uses `JWT_SECRET` to
sign the short-lived OAuth state session. New Google accounts are customers.
A verified Google email can link an existing account without changing its
role, hotel assignment, or password credentials.

### PostgreSQL analytics ETL

The `analytics-etl` Compose service performs an initial backfill, then polls
MongoDB for changed bookings and rooms every 15 seconds by default. Change the
interval with `ANALYTICS_SYNC_INTERVAL_SECONDS`. Updates are idempotently
upserted into PostgreSQL, and a short overlap window protects updates that
arrive while a sync is running. Booking and room writes through the API update
their MongoDB `updatedAt` timestamps so the worker can detect them. The
dashboard API reads the PostgreSQL analytics tables; booking and room
operations continue to use MongoDB.

For manual development outside Compose, start a one-shot ETL pass from the
`backend/` directory after configuring the MongoDB and PostgreSQL environment:

```bash
python -m app.etl_worker --once
```

The API creates the analytics schema during startup. The ETL worker records
per-source sync checkpoints in `analytics_etl_state`; if a sync fails, its
PostgreSQL transaction rolls back and the worker logs the failure before
retrying on the next interval.

### Phase 4 machine learning

Generate the synthetic bookings, train and evaluate all three models, and
create the EDA charts and metrics:

```bash
python3 data/generate_synthetic.py
(cd backend && python -m app.ml.training)
```

The trainer writes trusted joblib models to `backend/app/ml/models/` and
reproducible charts/metrics to `data/ml_outputs/`. Those generated artifacts
are ignored by Git; train them before building a deployment image to enable
model predictions. Without a model, price suggestions use the existing
occupancy-tier pricing and the cancellation/segmentation views show that their
models are unavailable.

See [`docs/ml_documentation.md`](docs/ml_documentation.md) for feature
definitions, leakage safeguards, measured comparison results, cluster
interpretation, limitations, and the `/api/ml/*` endpoint contract.

## Phase 7 cloud deployment

The project includes backend/frontend Dockerfiles, EC2 bootstrap and deployment
scripts, a host Nginx HTTPS example, CloudFormation templates for a private
versioned S3 bucket, S3-triggered CSV validation Lambda, CloudWatch alarms, and
an AWS Budget alert. Read [`docs/aws_documentation.md`](docs/aws_documentation.md)
before provisioning anything. Templates require account-specific values and
are only partially deployed: the data bucket and CSV validator are live, while
EC2, the application role, monitoring alarms, and the Budget are not.

Compose publishes the frontend and API only on host loopback (`127.0.0.1`),
ready for a host HTTPS reverse proxy. MongoDB/PostgreSQL are not host-published.
Use MongoDB Atlas and private networking for cloud operations; the sample
Compose stack still runs its local MongoDB service. Never place AWS access keys,
database passwords, JWT secrets, OAuth secrets, or AI provider keys in Git,
Docker build arguments, or image layers. The backend/frontend Docker build
contexts exclude `.env*` files.

S3 supports CSV validation, private hotel/room image storage, and AI-report
storage when `S3_BUCKET` and a least-privilege AWS identity are configured.
Images are returned through expiring signed URLs; report access remains behind
staff authorization. Local development may use the explicit
`VITE_LOCAL_MEDIA_FALLBACK` data-URL mode. PySpark is an optional separate ETL
over synthetic booking CSVs; it does not replace the MongoDB-to-PostgreSQL
operational analytics worker.

## Phase 8 demo script and final checks

Use synthetic data and a disposable local environment. Several steps below
require optional credentials or generated artifacts; do not present those as
live integrations unless they were configured and verified.

1. **Start the app:** copy `.env.example` to `.env`, set local secrets, and run
   `docker compose up --build`. Open the frontend at
   `http://localhost:5173`.
2. **Login:** register a customer and sign in. If Google OAuth credentials are
   configured, demonstrate the Google button separately.
3. **Role-based access:** register/sign in as staff and show staff pages. Verify
   customer-only booking pages and staff-only management/analytics routes are
   restricted by role, and that staff cannot manage another hotel's records.
4. **CRUD and booking:** create a hotel and room as staff; as a customer search,
   check availability/pricing, book, and cancel a test reservation. Show a
   review for an eligible completed stay if test data permits.
5. **Dashboard:** view revenue, occupancy, booking trends, and cancellation
   dashboards for the staff-owned hotel.
6. **CSV validation:** use the Upload Dataset staff page with a supported,
   non-sensitive CSV. Show the schema-validation result. This web upload is
   validated by the API and is not persisted as training input.
7. **ETL:** allow the analytics worker to run, then refresh a dashboard and
   explain that PostgreSQL is an incremental projection from MongoDB.
8. **PySpark:** generate synthetic data with
   `python data/generate_synthetic.py`, install optional Spark dependencies
   with `pip install -r data/requirements-spark.txt`, then run
   `python data/spark_etl.py`. Inspect the monthly hotel metrics written as
   Parquet under `data/spark_outputs/`. This is a separate batch pipeline over
   synthetic CSV data, not the live application ETL. Use `--overwrite` only
   when intentionally replacing an existing output directory.
9. **ML predictions and metrics:** generate synthetic data and train models
   using the Phase 4 commands above. Rebuild the backend image after training.
   Show price suggestion, cancellation-risk, and guest-segment pages. Present
   metrics from `data/ml_outputs/model_metrics.json` with the synthetic-data
   limitations in `docs/ml_documentation.md`. If artifacts are absent, show the
   explicit unavailable/rule-based fallback instead of claiming live model
   predictions.
10. **AI chat:** configure `AI_API_KEY` locally, then ask a question grounded
    in existing hotel/availability data. Verify the response uses retrieved
    facts. Without a provider key, demonstrate the graceful fallback only.
11. **AI report and content:** as staff, generate a date-range report and a
    hotel description/review-reply draft. Confirm the draft is human-reviewed
    and not auto-saved. With S3 configured, reports are stored privately and
    retrieved through staff-authorized API routes; without S3, local development
    keeps recent reports in this browser.
12. **AWS/S3/CloudWatch (optional cloud environment only):** the S3 bucket and
    validator Lambda are deployed; upload only a non-sensitive test CSV to
    `incoming/`, then verify its `validation/` report and Lambda logs. App
    images/reports require the app's S3 role and `S3_BUCKET`. EC2, alarms,
    budget notifications, and HTTPS are not deployed; do not claim them as
    verified until they are configured and tested.
13. **Concurrency evidence:** explain the recorded 200-request result in
    `docs/concurrency_test_results.md`; rerun only against an isolated test
    database.
14. **Closeout:** review the current limitations and complete the final report
    using [`docs/final_report_outline.md`](docs/final_report_outline.md).

The proposal, SRS, diagrams, data engineering, AWS, AI, ML, dataset, and testing
documents are linked from the `docs/` directory. The report outline is a
structure for a final report, not a claim that a final evaluation has already
been completed.

## Features

**Customers**
- Search hotels, filter by city and price range
- Check room availability for specific dates
- Book rooms (with race-condition-safe double-booking prevention)
- Cancel bookings
- Review hotels after a stay

**Hotel Staff**
- Create and manage their own hotel profile
- Add rooms, edit prices, block/unblock rooms for maintenance
- Create manual date-range price adjustments layered on top of dynamic pricing
- View and cancel bookings only for their own hotel
- View a room × date booking calendar
- Request an ML-suggested nightly price, with existing occupancy tiers as fallback
- See booking cancellation probabilities and aggregate guest segments
- 4 analytics dashboards with selectable date ranges:
  - Revenue — total revenue, average booking value, revenue by day and room type
  - Occupancy — daily occupancy % and average occupancy
  - Booking Trends — confirmed vs cancelled bookings and booking lead-time distribution
  - Cancellation Analysis — cancellation rate, lost revenue, cancellations by day and cancellation lead time

## Preventing Double Booking (the core challenge)

Naively checking "does an overlapping booking already exist?" before inserting a new
booking has a race condition: two requests can both pass the check before either writes,
letting both succeed.

This project instead models availability with a **`RoomDateLock`** collection: one document
per `(room, calendar night)` with a **unique index** on `{ room, date }`.

The FastAPI backend keeps Mongoose's existing MongoDB collection names
(`roomdatelocks` and `priceoverrides`) so pre-migration locks and overrides
remain visible. Startup reuses an existing unique room/date index and refuses
to start if it finds only a non-unique room/date index.

- Booking a room for N nights = inserting N lock documents (one per night), tagged with a
  pre-generated booking id, using an **ordered `insertMany`**.
- If any night is already locked, MongoDB's unique index throws a duplicate-key error and
  the insert stops immediately.
- The already-inserted lock documents for that attempt are then deleted (rollback), and the
  booking request is rejected with `409 Conflict`.
- Only if every night locks successfully is the `Booking` document actually created.

This guarantees atomicity at the database level and works on a **standalone MongoDB**
instance (e.g. one you're browsing with MongoDB Compass) — it does not require a replica
set or multi-document transactions, though it would also work safely inside one.

Worked example from the spec:
- Customer A books Room 101, 01 Oct → 05 Oct → locks nights 01,02,03,04 Oct. Succeeds.
- Customer B tries Room 101, 03 Oct → 06 Oct → tries to lock 03,04,05 Oct. Night 03 (and 04)
  are already locked → duplicate key error → Customer B's booking is rejected.

Cancelling a booking deletes its lock documents, freeing those nights back up.

## Dynamic Pricing

For each night of a stay, the server computes hotel occupancy for that night
(`booked rooms / total non-blocked rooms`) and applies:

| Occupancy   | Multiplier |
|-------------|------------|
| < 40%       | x1.00      |
| 40% – 70%   | x1.10      |
| 70% – 90%   | x1.25      |
| > 90%       | x1.50      |

Because occupancy can differ night to night, a multi-night stay is priced night-by-night
and then averaged/summed (`backend/app/services/pricing.py`). The quote is shown to the customer
before booking and locked in on the `Booking` document at booking time.

## Dashboards (staff only, per hotel)

- **Revenue Dashboard** — total revenue, revenue by day, revenue by room type, avg booking value
- **Occupancy Dashboard** — daily occupancy % over a date range, average occupancy
- **Booking Trends** — bookings per day (confirmed vs cancelled), booking lead-time distribution
- **Cancellation Analysis** — cancellation rate, lost revenue, cancellations per day, how far before check-in cancellations happen

The dashboard API reads PostgreSQL analytics tables populated from MongoDB by
`backend/app/services/analytics_etl.py`. Operational booking and lock data
remain in MongoDB. The dashboards are rendered with `recharts` on the frontend.

## Tech Stack

- **Frontend:** React 18 (Vite), React Router, Axios, Recharts
- **Backend:** Python 3.12+, FastAPI, PyMongo, Pydantic
- **Databases:** MongoDB for operational data and date locks; PostgreSQL for incremental analytics ETL and aggregates
- **Auth:** JWT + bcrypt password hashing and Google OpenID Connect; legacy Node bcrypt hashes and JWTs are accepted during migration
- **Local orchestration:** Docker Compose

## Project Structure

```
hotel-booking-platform/
  backend/
    app/main.py                FastAPI application and health checks
    app/database/              MongoDB and PostgreSQL connections and indexes
    app/models/                Typed MongoDB document definitions
    app/schemas/               Pydantic request validation
    app/routers/                Auth, users, hotels, rooms, media, bookings, reviews, analytics, ML, AI
    app/services/               Booking, ownership, pricing, ETL, and S3 storage
    app/ml/                      Leakage-aware training and inference pipelines
    app/etl_worker.py           Incremental MongoDB-to-PostgreSQL worker
    app/utils/                  JWT, date normalization, API errors
    requirements.txt           Runtime dependencies
  frontend/
    src/
      api/axios.js             pre-configured axios instance (adds JWT header)
      context/AuthContext.jsx  login/register/logout state
      components/              Navbar, ProtectedRoute, HotelCard
      pages/                   Search, HotelDetail, Login, Register, MyBookings,
                                StaffHome, AI/ML pages, RevenueDashboard, OccupancyDashboard,
                                BookingTrends, CancellationAnalysis
      App.jsx, main.jsx, styles.css
  data/spark_etl.py             Optional synthetic-booking PySpark batch ETL
  iam/app_s3_storage_policy.json Scoped S3 policy for app images and AI reports
```

## Setup

The local full-stack setup is documented in [Local quick start](#local-quick-start).
For manual frontend development, run `cd frontend && npm ci`, copy
`frontend/.env.example` to `frontend/.env`, and run `npm run dev`. Set
`VITE_API_URL=http://localhost:8000/api` in that frontend environment to use the
FastAPI server. The Compose setup builds the frontend with this API URL.

## Booking & Date Rules

- Search check-in/check-out dates cannot be before the current date.
- Check-out must be later than check-in.
- Dates selected on the search page are carried into the hotel detail page automatically.
- Booking is protected by a confirmation prompt before the booking request is sent.
- Cancellation is protected by a confirmation prompt before the cancellation request is sent.
- Staff accounts do not have the customer-only My Bookings page in the navigation or route access.
- Revenue is attributed to actual stay nights in the selected range; future reservations are not counted against their booking-creation date.
- Analytics date ranges are inclusive of the selected To date, including cancellations recorded on that date.
- The backend also validates dates, so invalid/past dates cannot bypass the frontend rules.

## Staff Ownership & Management

Hotel ownership is stored on `Hotel.owner`, allowing one staff account to own
multiple hotels. Staff management APIs verify ownership for each hotel, so a
staff member cannot manage another staff member's bookings, rooms, profile, or analytics.

### Manual Price Overrides

A staff member can create a hotel-wide or room-specific date-range adjustment:
- **Percentage:** e.g. `+20%`
- **Fixed:** e.g. `+₹500/night`
- The adjustment is applied **after** the normal occupancy-based dynamic price.
- A room-specific override takes precedence over a hotel-wide override for the same night.

### Room × Date Calendar

The Staff Dashboard includes a date-range calendar showing each room as a row and each selected night as a column. Cells show **Booked**, **Available**, or **Blocked**.

## Test Cases

Detailed functional test cases are maintained in `TEST_CASES.md`. They cover:
- date validation and date propagation
- booking/cancellation confirmation
- double-booking prevention
- staff hotel ownership
- hotel/room management
- manual price overrides
- room × date calendar
- all four analytics dashboards

## API Overview

| Method | Endpoint | Description |
|---|---|---|
| POST | /api/auth/register | Register (customer or staff) |
| POST | /api/auth/login | Login |
| GET  | /api/hotels | Search/filter hotels (`city`, `minPrice`, `maxPrice`, `checkIn`, `checkOut`) |
| GET  | /api/hotels/:id | Hotel detail + rooms (+availability/pricing if dates given) |
| POST | /api/hotels | Create hotel (staff) |
| POST | /api/hotels/:hotelId/rooms | Add room (staff) |
| PUT  | /api/rooms/:id/price | Change room price (staff) |
| PUT  | /api/rooms/:id/block | Block/unblock room (staff) |
| POST | /api/bookings | Create booking (double-booking safe) |
| GET  | /api/bookings/me | My bookings (customer) |
| PUT  | /api/bookings/:id/cancel | Cancel a booking |
| GET  | /api/bookings/hotel/:hotelId | All bookings for a hotel (staff owner only) |
| GET  | /api/bookings/hotel/:hotelId/calendar | Room × date booking calendar (staff owner only) |
| POST | /api/reviews | Review the customer's own completed stay |
| GET  | /api/reviews/hotel/:hotelId | Hotel reviews |
| GET  | /api/dashboard/:hotelId/revenue | Revenue dashboard data |
| GET  | /api/dashboard/:hotelId/occupancy | Occupancy dashboard data |
| GET  | /api/dashboard/:hotelId/booking-trends | Booking trends data |
| GET  | /api/dashboard/:hotelId/cancellations | Cancellation analysis data |
| POST | /api/price-overrides | Create hotel/room date-range price adjustment |
| GET  | /api/price-overrides/hotel/:hotelId | List price adjustments (staff owner only) |
| DELETE | /api/price-overrides/:id | Delete a price adjustment |

## Notes / Planned phases
- Add frontend pagination, loading, and error states across tables.
- Add image upload (currently `images` fields just accept URL strings).
- Add email notifications on booking/cancellation.
- Wrap the lock-insert + booking-create in a real MongoDB multi-document transaction if
  deploying against a replica set / Atlas, for an extra layer of safety on top of the
  unique index.


## Customer and Staff Experience Updates

- Hotel detail pages show the live star rating/review count and multi-image hotel gallery.
- Room cards show immediate availability after selecting stay dates, including booked/blocked states.
- Customer authentication preserves the hotel, dates and selected room when login/registration is required before booking.
- Customer and staff destructive actions use confirmation dialogs.
- Staff have a dedicated **Manage Bookings** page; the customer **My Bookings** page is not available to staff.
- Staff can edit multiple hotel gallery image URLs and multiple room image URLs from the dashboard.
- Stay dates are displayed in a dedicated, hotel-style date selector with night count.


## Image management
Staff can upload hotel and room photos from the Staff Dashboard or paste image URLs. With `S3_BUCKET` configured, the API stores uploads privately in S3 and returns short-lived signed display URLs; staff ownership is checked before upload. For local demos, the opt-in `VITE_LOCAL_MEDIA_FALLBACK` stores small image data URLs in MongoDB (900 KB maximum). Disable that fallback for production.
