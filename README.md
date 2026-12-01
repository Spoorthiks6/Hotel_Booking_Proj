# Hotel Booking & Dynamic Pricing Platform

A Booking.com-style hotel booking system built with **React (Vite) + Node.js/Express + MongoDB**.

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
and then averaged/summed (`backend/utils/pricing.js`). The quote is shown to the customer
before booking and locked in on the `Booking` document at booking time.

## Dashboards (staff only, per hotel)

- **Revenue Dashboard** — total revenue, revenue by day, revenue by room type, avg booking value
- **Occupancy Dashboard** — daily occupancy % over a date range, average occupancy
- **Booking Trends** — bookings per day (confirmed vs cancelled), booking lead-time distribution
- **Cancellation Analysis** — cancellation rate, lost revenue, cancellations per day, how far before check-in cancellations happen

All are backed by MongoDB aggregation pipelines (`backend/controllers/dashboardController.js`)
and rendered with `recharts` on the frontend.

## Tech Stack

- **Frontend:** React 18 (Vite), React Router, Axios, Recharts
- **Backend:** Node.js, Express, Mongoose
- **Database:** MongoDB (view/manage with MongoDB Compass)
- **Auth:** JWT + bcrypt password hashing

## Project Structure

```
hotel-booking-platform/
  backend/
    config/db.js              MongoDB connection
    models/                   User, Hotel, Room, Booking, RoomDateLock, Review
    controllers/               business logic (auth, hotel, room, booking, review, dashboard)
    routes/                    Express routers
    middleware/                JWT auth, role guard, error handler
    utils/                     dynamic pricing, date helpers, JWT signing
    seed.js                    demo data seeder
    server.js                  app entry point
  frontend/
    src/
      api/axios.js             pre-configured axios instance (adds JWT header)
      context/AuthContext.jsx  login/register/logout state
      components/              Navbar, ProtectedRoute, HotelCard
      pages/                   Search, HotelDetail, Login, Register, MyBookings,
                                StaffHome, RevenueDashboard, OccupancyDashboard,
                                BookingTrends, CancellationAnalysis
      App.jsx, main.jsx, styles.css
```

## Setup

### 1. MongoDB
Install MongoDB Community Server and have it running locally (default `mongodb://localhost:27017`).
Open **MongoDB Compass** and connect to the same URI to browse the `hotel_booking` database
once the app has created data.

### 2. Backend
```bash
cd backend
npm install
cp .env.example .env      # edit JWT_SECRET if you like
npm run seed               # optional: creates a demo hotel, rooms, staff & customer login
npm run dev                 # starts on http://localhost:5000
```

Demo logins created by `npm run seed`:
- Grand Palace staff: `staff.grandpalace@demo.com` / `password123`
- Seaside staff: `staff.seaside@demo.com` / `password123`
- Alpine staff: `staff.alpine@demo.com` / `password123`
- Tokyo staff: `staff.tokyo@demo.com` / `password123`
- Customer: `customer@demo.com` / `password123`

### 3. Frontend
```bash
cd frontend
npm install
cp .env.example .env       # VITE_API_URL defaults to http://localhost:5000/api
npm run dev                 # starts on http://localhost:5173
```

Open http://localhost:5173 — search hotels as a guest, or log in as the demo customer to
book, or the demo staff account to manage rooms/bookings and view dashboards.

### 4. Testing the double-booking guarantee
1. Log in as staff, note the hotel's Room 101 (seeded).
2. As the customer, book Room 101 for 01 Oct → 05 Oct. It succeeds.
3. Try booking Room 101 again for 03 Oct → 06 Oct (same or a second browser tab/customer).
   It will be rejected with `409 Conflict — Room is not available for the selected dates`.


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

Staff accounts are linked to one hotel through `User.hotel` and `Hotel.owner`.
Staff management APIs verify ownership, so a staff member cannot manage another staff member's hotel bookings, rooms, profile, or analytics.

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
| POST | /api/reviews | Review a completed/confirmed booking |
| GET  | /api/reviews/hotel/:hotelId | Hotel reviews |
| GET  | /api/dashboard/:hotelId/revenue | Revenue dashboard data |
| GET  | /api/dashboard/:hotelId/occupancy | Occupancy dashboard data |
| GET  | /api/dashboard/:hotelId/booking-trends | Booking trends data |
| GET  | /api/dashboard/:hotelId/cancellations | Cancellation analysis data |
| POST | /api/price-overrides | Create hotel/room date-range price adjustment |
| GET  | /api/price-overrides/hotel/:hotelId | List price adjustments (staff owner only) |
| DELETE | /api/price-overrides/:id | Delete a price adjustment |

## Notes / Possible Extensions
- Add pagination controls in the UI for large hotel lists (API already supports `page`/`limit`).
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
Staff can upload hotel and room photos directly from the Staff Dashboard or paste image URLs. Uploaded images are stored with the hotel/room record so the customer-facing hotel page can display them without requiring a separate image-storage service. For the demo, direct uploads are limited to 900 KB per image.
