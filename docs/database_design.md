# Database Design

## Operational MongoDB model

MongoDB is the operational source of truth. Entity references use MongoDB
ObjectIds. The following Mermaid diagram shows principal relationships; it is
logical rather than a generated physical schema.

```mermaid
erDiagram
    USERS {
        ObjectId _id PK
        string name
        string email UK
        string passwordHash
        string role "customer, staff, admin, head_admin"
        ObjectId hotel FK
        boolean allHotelsAccess
        boolean isActive
    }
    HOTELS {
        ObjectId _id PK
        string name
        Object location
        array amenities
        array images
        ObjectId owner FK
        float avgRating
    }
    ROOMS {
        ObjectId _id PK
        ObjectId hotel FK
        string roomNumber
        string type
        decimal basePrice
        boolean isBlocked
    }
    BOOKINGS {
        ObjectId _id PK
        ObjectId room FK
        ObjectId hotel FK
        ObjectId customer FK
        date checkIn
        date checkOut
        decimal totalPrice
        string status
    }
    ROOM_DATE_LOCKS {
        ObjectId _id PK
        ObjectId room FK
        date date UK
        ObjectId booking FK
    }
    REVIEWS {
        ObjectId _id PK
        ObjectId hotel FK
        ObjectId customer FK
        ObjectId booking FK
        int rating
        string comment
    }
    PRICE_OVERRIDES {
        ObjectId _id PK
        ObjectId hotel FK
        ObjectId room FK
        date startDate
        date endDate
        string adjustmentType
        decimal value
    }
    STAFF_HOTEL_ASSIGNMENTS {
        ObjectId _id PK
        ObjectId staffUserId FK
        ObjectId hotelId FK
        ObjectId assignedByUserId FK
        datetime createdAt
        boolean isActive
        datetime revokedAt
        ObjectId revokedByUserId FK
    }
    ACCESS_AUDIT {
        ObjectId _id PK
        ObjectId actorUserId FK "nullable for bootstrap"
        ObjectId subjectUserId FK
        string action
        object changes
        datetime createdAt
    }
    USERS ||--o{ HOTELS : owns
    HOTELS ||--o{ ROOMS : contains
    HOTELS ||--o{ BOOKINGS : records
    ROOMS ||--o{ BOOKINGS : reserved_for
    USERS ||--o{ BOOKINGS : customer
    ROOMS ||--o{ ROOM_DATE_LOCKS : locks
    BOOKINGS ||--o{ ROOM_DATE_LOCKS : reserves
    BOOKINGS ||--o| REVIEWS : reviewed_by
    USERS ||--o{ REVIEWS : writes
    HOTELS ||--o{ REVIEWS : receives
    HOTELS ||--o{ PRICE_OVERRIDES : adjusts
    ROOMS ||--o{ PRICE_OVERRIDES : optional_room_scope
    USERS ||--o{ STAFF_HOTEL_ASSIGNMENTS : assigned_staff
    HOTELS ||--o{ STAFF_HOTEL_ASSIGNMENTS : assigned_hotel
    USERS ||--o{ ACCESS_AUDIT : access_actor
    USERS ||--o{ ACCESS_AUDIT : access_subject
```

### Constraints and indexes

- `users.email` is unique; `googleId` is unique when present.
- `rooms` has a unique `(hotel, roomNumber)` index.
- `roomdatelocks` has a unique `(room, date)` index. Startup refuses to use an
  existing non-unique room/date lock index because that would weaken booking
  safety.
- Reviews are unique by booking.
- Booking/room timestamps and creation dates support ETL polling and query
  paths; additional indexes support booking ownership, status, and date lookup.
- `priceoverrides` keeps the legacy Mongoose collection name.
- `staff_hotel_assignments` has a unique `(staffUserId, hotelId)` index. Startup
  idempotently backfills assignments for existing staff-owned hotels; the
  original `hotels.owner` data is retained. Revoked assignment rows are marked
  inactive instead of deleted, so startup backfill cannot restore revoked access.
- `access_audit` indexes creation time and subject/time for recent audit views.
  User activity and global access are stored on `users.isActive` and
  `users.allHotelsAccess`; admin roles have global hotel access by role.

## PostgreSQL analytics projection

PostgreSQL contains an intentionally limited, non-PII analytics projection.
It is not the booking write store.

```mermaid
erDiagram
    ANALYTICS_BOOKINGS {
        string booking_id PK
        string hotel_id
        string room_id
        string status
        timestamptz created_at
        date check_in
        date check_out
        int nights
        decimal total_price
        timestamptz cancelled_at
    }
    ANALYTICS_BOOKING_NIGHTS {
        string booking_id PK, FK
        date stay_date PK
        decimal revenue
    }
    ANALYTICS_ROOMS {
        string room_id PK
        string hotel_id
        string room_type
        boolean is_blocked
    }
    ANALYTICS_ETL_STATE {
        string source_collection PK
        timestamptz last_synced_at
    }
    ANALYTICS_BOOKINGS ||--o{ ANALYTICS_BOOKING_NIGHTS : expands_to
```

`analytics_booking_nights` uses `(booking_id, stay_date)` as its primary key
and cascades deletion from `analytics_bookings`. Dashboard indexes cover hotel
and booking creation time, room/date ranges, stay date, and hotel/room status.
Per-collection sync checkpoints are stored in `analytics_etl_state`.

## Data ownership and lifecycle

MongoDB mutations remain authoritative. ETL updates are idempotent; if a source
record changes, its nightly analytics rows are replaced in the same PostgreSQL
transaction. The analytics projection does not contain customer email, name, or
password data. Production retention, backup, deletion, and data-subject request
policies must be set by the deploying organization.
