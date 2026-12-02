# Dataset documentation

## Sources and labels

The project uses two clearly distinguished data sources:

- **Synthetic project data:** generated locally by `data/generate_synthetic.py`.
  It is artificial and must not be presented as real customers, hotels, bookings,
  measured business performance, or model results.
- **Kaggle Hotel Booking Demand:** an optional external CSV supplied by the user.
  The project does not download or redistribute this dataset. Put the CSV at
  `data/datasets/hotel_bookings.csv` after obtaining it through the dataset's
  official Kaggle page. No download URL is embedded in this repository.

The CSV reader in `data/kaggle_loader.py` validates the source columns and
streams rows without loading the complete file into memory. The optional
PySpark job processes only the generated synthetic `bookings.csv`; it does not
ingest this Kaggle CSV. See
[`data_engineering_documentation.md`](./data_engineering_documentation.md)
for the Spark input contract and output.

## Synthetic project CSVs

Run `python3 data/generate_synthetic.py` to create the following files in
`data/generated/` (the output directory is ignored by Git):

| File | Grain | Important fields |
|---|---|---|
| `hotels.csv` | One row per synthetic hotel | `hotel_id`, `city`, `state`, `country`, `currency`, `star_rating` |
| `rooms.csv` | One row per room | `room_id`, `hotel_id`, `room_type`, `capacity`, `base_price`, `is_blocked` |
| `users.csv` | One row per synthetic user | `user_id`, `name`, `email`, `role`, `created_at` |
| `bookings.csv` | One row per reservation | IDs, stay dates, nights, lead time, guest counts, weekend/weekday nights, holiday and season flags, ADR, total price, status, cancellation timestamp |
| `reviews.csv` | One row per synthetic review | Booking/user/hotel IDs, 1-5 rating, generated review text, creation timestamp |

The default seed produces 20 hotels, 200 rooms, 1,221 users, 5,000 bookings,
and reviews for a sample of completed bookings. IDs and `.invalid` email
addresses are synthetic. No passwords, phone numbers, or real personal data are
generated. Hotel prices are denominated in INR.

Pass `--bookings N` to change the booking count, `--seed N` for reproducibility,
`--as-of YYYY-MM-DD` to control the reference date, or `--output-dir PATH` to
choose another output directory.

## Booking fields and semantics

- `check_in` is the first occupied night; `check_out` is exclusive. Both are
  serialized as ISO-8601 UTC midnight timestamps.
- `nights` equals the difference between check-out and check-in in calendar
  days. `weekend_nights` counts Saturday/Sunday nights; `weekday_nights` is the
  remainder.
- `booking_created_at` is the reservation creation date in UTC. `lead_time_days`
  is the number of calendar days from creation to check-in.
- `adr` is average daily room revenue in INR; `total_price` is the total stay
  amount in INR.
- `status` is `confirmed`, `completed`, or `cancelled`. `cancelled_at` is empty
  unless the reservation is cancelled.
- `is_holiday` marks nights on the generator's fixed synthetic holiday calendar
  (January 1, August 15, October 2, and December 25); it is an explicit
  modeling feature, not a comprehensive local holiday calendar.
- `season` uses Northern Hemisphere meteorological seasons.

The generator prevents overlapping nights for non-cancelled bookings in the
same room. Cancelled reservations do not consume room nights. All generated
records are illustrative, not evidence of real occupancy, demand, or pricing.

## Kaggle source columns

The reader checks for these Kaggle Hotel Booking Demand columns:

`hotel`, `is_canceled`, `lead_time`, `arrival_date_year`,
`arrival_date_month`, `arrival_date_day_of_month`, `stays_in_weekend_nights`,
`stays_in_week_nights`, `adults`, `children`, `babies`, and `adr`.

The reader yields original values as strings. Date normalization, type
conversion, deduplication, and derived-feature policies must be specified
before its output is used for model training or distributed aggregates.

## Limitations

Synthetic feature distributions are intentionally simple and not calibrated
against the Kaggle dataset or real hotel operations. The synthetic review text
is templated. Do not mix synthetic records with Kaggle observations without
preserving a source label.
