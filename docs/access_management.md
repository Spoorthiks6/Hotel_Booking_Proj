# Role-based access management

The API is the security boundary. Frontend navigation and route guards improve
the user experience but do not grant access. Every authenticated request reloads
the account from MongoDB, so role changes, hotel-assignment revocations, and
deactivation take effect on the next request.

## Roles

| Role | Access |
|---|---|
| `customer` | Search public hotel information and manage only their own bookings and reviews |
| `staff` | Manage assigned hotels, their rooms, bookings, pricing, analytics, uploads, ML, reports, and hotel-scoped AI tools |
| `staff` with `allHotelsAccess: true` | Same staff features across all hotels; cannot manage other users |
| `admin` | All hotels, plus create, assign, and deactivate staff accounts |
| `head_admin` | Admin capabilities, plus create admins, change account roles, grant/revoke staff all-hotels access, and deactivate admins |

Public password and Google registration create customer accounts only. Password
registration rejects an unexpected `role` field. Google sign-in preserves the
role of an existing linked account; newly created Google accounts are customers.

## Access API

All routes below require a bearer token. Admin routes also accept `head_admin`
where indicated by the role hierarchy.

| Method and path | Minimum role | Purpose |
|---|---|---|
| `GET /api/access/staff` | Admin | List staff; head admins also see admin accounts |
| `POST /api/access/staff` | Admin | Create staff and optionally assign hotel IDs |
| `POST /api/access/admins` | Head admin | Create an admin account |
| `PATCH /api/access/users/{userId}/role` | Head admin | Change a user's role; self-role changes are rejected |
| `PUT /api/access/staff/{userId}/hotels/{hotelId}` | Admin | Assign a hotel to staff |
| `DELETE /api/access/staff/{userId}/hotels/{hotelId}` | Admin | Revoke a staff hotel assignment |
| `PATCH /api/access/users/{userId}/all-hotels` | Head admin | Grant or revoke staff all-hotels access |
| `POST /api/access/users/{userId}/deactivate` | Admin | Deactivate staff; only head admins can deactivate admin accounts |
| `GET /api/access/audit` | Admin | Read recent access changes (up to 200 entries) |

Changing a role does not let the actor modify their own role. The API prevents
changing or deactivating the last active `head_admin`. Deactivation is not a
hard delete. Access changes are recorded with actor, subject, action, details,
and timestamp in the `access_audit` collection.

Hotel-specific routes use the same server-side access check for hotel and room
management, bookings, price overrides, analytics, media/dataset uploads, ML,
reports, and AI tools. Public hotel search/detail and availability remain public.
Revoked assignment records are retained as inactive rows, so the owner migration
cannot silently restore a permission after an administrator removes it. An
administrator can explicitly reassign the hotel later.

## Initial head admin

There is deliberately no public endpoint to create the first head admin. Run
the interactive bootstrap from the backend directory with MongoDB configured:

```bash
MONGODB_URI='mongodb://localhost:27017' \
MONGODB_DATABASE='hotel_booking' \
python -m app.bootstrap_head_admin
```

The command prompts for name, email, and password and refuses to create another
account while an active head admin exists. Do not put credentials in command
arguments, shell history, or source control. The bootstrap action itself is
recorded as a system-originated audit entry.

At API startup, indexes for the assignment/audit collections are created and
existing `staff` hotel owners receive idempotent hotel assignments. This keeps
legacy owner access without deleting or rewriting hotel records.

## Verification

The role, registration, assignment, immediate-revocation, and deactivation
checks are in `tests/unit/test_access.py`. Run the full backend suite with:

```bash
JWT_SECRET=local-test-secret-change-me python -m pytest -q
```

OpenAPI remains available at `/docs` when the API is running.
