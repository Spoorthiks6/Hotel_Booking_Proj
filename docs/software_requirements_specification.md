# Software Requirements Specification

## 1. Purpose

Specify the behavior and operational expectations for the Hotel Booking and
Dynamic Pricing Platform. This document describes the current repository
implementation; it is not a certification of a live cloud deployment.

## 2. System context

The React/Vite single-page application calls a FastAPI JSON API. MongoDB stores
operational entities and booking date locks. A polling ETL worker writes
analytics facts to PostgreSQL. Optional ML artifacts are loaded by the API.
Optional AI requests go from the API to a configured OpenAI-compatible provider.
An independent AWS S3-triggered Lambda validates uploaded CSVs and writes JSON
validation summaries to S3.

## 3. User classes

| Class | Permissions |
|---|---|
| Customer | Register/sign in, search, inspect prices/availability, manage only own bookings and reviews, ask supported AI questions |
| Staff | Manage only assigned hotels, including their rooms, bookings, pricing, analytics, uploads, ML, reports, and hotel-scoped AI tools |
| Staff with all-hotels access | Staff capabilities across all hotels; cannot manage user accounts |
| Admin | Manage all hotels and create, assign, and deactivate staff accounts |
| Head admin | Admin capabilities plus create admins, change roles, grant/revoke staff all-hotels access, and deactivate admins |
| Operator | Deploy/configure infrastructure and runtime secrets; not an application role |

## 4. Functional requirements

### Identity and access

- **FR-01:** Users can authenticate with password-based sign-in; Google OIDC
  sign-in is optional when configured.
- **FR-02:** The API enforces authenticated roles and property ownership on
  protected operations; frontend route guards are supplemental only. The
  current role and account status are reloaded from MongoDB for each request.
- **FR-02a:** Public password and Google registration create customers only;
  role assignment is restricted to the access-management API.
- **FR-02b:** Staff hotel access is granted through explicit assignments, with
  existing staff-owned hotels backfilled on startup. A head-admin-only flag
  grants staff access to every hotel.
- **FR-02c:** Only head admins can create admins, change roles, or grant/revoke
  all-hotels access. Actors cannot change their own role, and the last active
  head admin cannot be changed to another role or deactivated.
- **FR-02d:** Access changes are audited with actor, subject, action, changed
  values, and timestamp. The first head admin is created by a CLI bootstrap,
  never a public endpoint.
- **FR-02e:** Hotel assignments are enforced consistently across management,
  booking operations, analytics, media/dataset uploads, ML, reports, and
  hotel-scoped AI features.

### Booking and hotel operations

- **FR-03:** Customers can search hotels, inspect rooms and prices, and check
  availability for a valid date range.
- **FR-04:** Customers can create and cancel their own reservations and review
  eligible stays.
- **FR-05:** Staff can manage their hotel, rooms, inventory blocks, booking
  operations, date-range price overrides, and review content.
- **FR-06:** A unique MongoDB `(room, date)` lock prevents overlapping
  reservations for the same room-night under concurrent requests.
- **FR-07:** The booking price is computed server-side and stored with the
  booking.

### Analytics, ETL, and ML

- **FR-08:** Staff can view revenue, occupancy, booking trends, and
  cancellation analytics for properties they own.
- **FR-09:** A polling worker backfills and incrementally upserts booking and
  room data into PostgreSQL; dashboards query the analytics schema.
- **FR-10:** Staff can request a rule-based or available ML price suggestion,
  cancellation-risk estimate, and aggregate guest segment summary.
- **FR-11:** Missing model artifacts are reported as unavailable or use the
  documented rule-based price fallback; the application must not claim model
  inference when no artifact is loaded.

### AI and CSV validation

- **FR-12:** The chat assistant can invoke narrow database-backed searches for
  hotels, availability, prices, a customer's bookings, and staff occupancy.
- **FR-13:** Chat does not execute booking or cancellation mutations; normal
  booking UX remains responsible for confirming those actions.
- **FR-14:** Staff can request analytics reports and hotel/review content drafts.
  Drafts require human review and are not automatically saved.
- **FR-15:** AI endpoints apply role/ownership checks, rate limits, timeouts,
  caching, privacy filtering, and a graceful failure response.
- **FR-16:** The web CSV validator checks supported schemas without using the
  upload as training data.
- **FR-17:** The AWS Lambda validates S3 CSV objects under `incoming/` up to
  25 MiB and writes summaries under `validation/`; it does not persist rows
  into the application databases.
- **FR-18:** Admins and head admins can create staff accounts, assign or remove
  hotel access, and deactivate staff; head admins can additionally create
  admins and manage roles/global staff access.

## 5. Non-functional requirements

- **NFR-01 Security:** Secrets are supplied at runtime, never baked into the
  image or committed. Production database access is private; only HTTPS ingress
  is public. IAM policies are scoped to required resources and actions.
- **NFR-02 Privacy:** Guest names, email addresses, and phone numbers are not
  intentionally sent to the AI provider. Uploaded reviews are treated as
  untrusted content.
- **NFR-03 Reliability:** Booking locks are enforced by a MongoDB unique index.
  ETL updates use idempotent upserts, transaction boundaries, and a time overlap.
- **NFR-04 Availability:** Health endpoints and container health checks expose
  service readiness. A single EC2 instance remains a single point of failure.
- **NFR-05 Performance:** Analytics reads use PostgreSQL indexes; AI calls have
  configured timeouts and per-user rate limits.
- **NFR-06 Maintainability:** Services are containerized; tests and setup
  commands are documented; cloud resources are parameterized.
- **NFR-07 Accessibility/usability:** React pages provide loading/error states
  and role-aware navigation; usability and accessibility still require manual
  verification.

## 6. Data and constraints

MongoDB is the operational source of truth. PostgreSQL holds analytics
projections, not user credentials or raw guest identity. Synthetic datasets are
artificial. Optional Kaggle data is user-supplied and is not downloaded by the
application. ML joblib files must only come from trusted training runs.

## 7. External interfaces

- Browser to API: JSON over HTTP locally and HTTPS in deployment.
- API to MongoDB and PostgreSQL: private database connections.
- API to AI provider: HTTPS, optional, configured by server-side environment.
- S3 to Lambda: object-created event for CSV uploads under `incoming/`.
- Operators to AWS: CloudFormation, AWS CLI, IAM roles, CloudWatch, Budgets.

## 8. Acceptance and verification

Run the backend test suite, frontend production build, Python compile checks,
Compose/template parsing, and shell syntax checks. The measured booking
concurrency result is recorded in
[`concurrency_test_results.md`](./concurrency_test_results.md). AWS, Google
OAuth, and live AI-provider acceptance require external credentials and are not
claimed as locally verified.
