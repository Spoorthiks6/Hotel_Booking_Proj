# Data Engineering

## Sources and processing

The project has two separate data paths:

1. **Operational booking path:** FastAPI reads/writes MongoDB collections for
   users, hotels, rooms, bookings, date locks, reviews, and price overrides.
2. **Analytics path:** a polling worker incrementally projects bookings and
   rooms from MongoDB into PostgreSQL tables used by staff dashboards.

Synthetic CSV generation is available through
`python3 data/generate_synthetic.py`. Optional Kaggle Hotel Booking Demand CSV
input is user-supplied and schema-checked by `data/kaggle_loader.py`. Inputs are
not implicitly mixed; provenance must be retained for any future combined
training dataset.

## Incremental ETL

- Initial run backfills bookings and rooms if a source checkpoint is absent.
- Subsequent runs poll MongoDB using `updatedAt` with a 60-second overlap. Legacy
  documents without an update timestamp use `createdAt`.
- MongoDB compound indexes support update-time/id and creation-time access.
- PostgreSQL upserts make repeated changes idempotent. Booking rows are
  expanded into one row per stay night using saved nightly prices when present.
- An advisory transaction lock serializes worker instances.
- Data changes and checkpoint changes are transactionally committed; a failed
  transaction does not advance the checkpoint.
- Default polling interval is 15 seconds and is configurable with
  `ANALYTICS_SYNC_INTERVAL_SECONDS`.

The system does not use a message broker or MongoDB change streams. The
optional PySpark batch job reads synthetic `bookings.csv`, validates booking
IDs, hotel IDs, stay dates, amounts, and statuses, then writes monthly
hotel-level Parquet aggregates. It excludes cancelled revenue and does not
include guest identifiers or review text in output. Install it separately with
`pip install -r data/requirements-spark.txt`; run
`python data/spark_etl.py --input data/generated/bookings.csv`.

This Spark job is a reproducible dataset demonstration, not part of the live
MongoDB-to-PostgreSQL application ETL. It does not ingest Kaggle rows,
operational MongoDB data, or invoke model training. The S3 Lambda remains a
separate schema/count validator and does not ingest rows.

## Analytics data contracts

`analytics_bookings` stores booking identifiers, property/room keys, status,
creation/stay dates, nights, total price, and cancellation time.
`analytics_booking_nights` stores date-level revenue, keyed by booking and
stay date. `analytics_rooms` stores room/property keys, room type, and block
state. `analytics_etl_state` stores source checkpoints.

No guest names, emails, phone numbers, passwords, or review text are copied to
the analytics schema. Staff dashboard access is still authorized by checking
hotel ownership against MongoDB before returning analytics.

## Validation and quality

- Synthetic generator unit tests validate deterministic schema and key booking
  invariants.
- Kaggle reader checks required source columns and streams rows.
- Web and Lambda CSV validators enforce expected columns, UTF-8 input, and
  upload size limits; Lambda writes a JSON report to S3.
- ETL tests cover overlap query behavior, nightly expansion, and repeatable
  upserts through a test connection.
- Live cloud execution and production data quality thresholds must be
  established by the operator.

## Operations and recovery

Monitor the ETL worker logs and health state. A worker restart retries from the
last committed checkpoint. For a full rebuild, use a controlled maintenance
procedure to back up and clear the analytics projection/checkpoints before
restarting the backfill; do not casually delete production tables. Reconcile
sample dashboard totals against source bookings before release.

## Future data engineering work

Production Spark deployment would still need a managed execution target,
versioned Parquet output and retention policy, source manifests, job-level
metrics, and recovery tests. The local ETL refuses to replace an existing
output directory unless `--overwrite` is explicitly supplied; it should not be
pointed at shared or production storage.
