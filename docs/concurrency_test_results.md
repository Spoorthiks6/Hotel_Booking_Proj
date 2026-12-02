# Concurrent booking verification

Run the concurrent-booking check against an isolated test database and a
dedicated room with no existing locks in the selected future date range. The
script submits 200 concurrent requests and writes the actual result to
`docs/concurrency_test_results.json`.

```bash
MONGODB_URI=mongodb://localhost:27017 \
MONGODB_DATABASE=hotel_booking_test \
CONCURRENCY_EMAIL=customer@example.com \
CONCURRENCY_PASSWORD='your-test-password' \
CONCURRENCY_ROOM_ID='<room ObjectId>' \
CONCURRENCY_CHECK_IN=2030-01-05 \
CONCURRENCY_CHECK_OUT=2030-01-07 \
python3 tests/concurrency/run_concurrency.py
```

Set `API_BASE_URL` when the API is not at `http://localhost:8000/api`, and set
`CONCURRENCY_RESULT_PATH` to write the measured result to a different file.
Use a throwaway database because one successful request intentionally creates
a real booking. The script queries MongoDB after the requests to verify the
active-overlap count, lock count, duplicate-night count, and unique index.
The FastAPI backend uses Mongoose's original `roomdatelocks` collection.

## Measured result

**Passed against a live local MongoDB instance on 2026-12-01** using an isolated
test database and a dedicated room:

- Requests: 200 concurrent requests for the same room and dates
- Successful bookings: 1
- HTTP 409 conflicts: 199
- Unexpected responses: 0
- Active overlapping bookings in MongoDB: 1
- Date locks for the 2-night stay: 2
- Duplicate locked nights: 0
- Unique `(room, date)` MongoDB index present: yes

The raw measured output is in [`concurrency_test_results.json`](./concurrency_test_results.json).
