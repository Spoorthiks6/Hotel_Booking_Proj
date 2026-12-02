# System Architecture

## Logical architecture

```mermaid
flowchart LR
    Browser[React SPA]
    Ingress[HTTPS Nginx reverse proxy]
    API[FastAPI application]
    Mongo[(MongoDB / Atlas\noperational source of truth)]
    ETL[Incremental ETL worker]
    PG[(PostgreSQL\nanalytics projections)]
    ML[scikit-learn inference\ntrusted generated artifacts]
    LLM[Optional external AI provider]
    S3[(Private S3 bucket)]
    Lambda[CSV validation Lambda]
    CW[CloudWatch logs, metrics, alarms]
    Budget[AWS Budgets email alert]

    Browser -->|HTTPS /api and SPA| Ingress
    Ingress -->|127.0.0.1| API
    Ingress -->|127.0.0.1| Browser
    API -->|operational reads/writes| Mongo
    API -->|analytics queries| PG
    ETL -->|poll, backfill, upsert| Mongo
    ETL -->|transactional upserts| PG
    API --> ML
    API -. sanitized, optional prompts .-> LLM
    S3 -->|incoming/*.csv event| Lambda
    Lambda -->|validation/*.json| S3
    API -->|runtime and container logs| CW
    Lambda -->|function logs| CW
    CW --> Budget
```

In local development, Docker Compose runs the API, frontend, MongoDB,
PostgreSQL, and ETL worker. In the example EC2 setup, host Nginx terminates
HTTPS and proxies only to loopback-bound frontend/API ports. Production should
use MongoDB Atlas and private network access; the local Compose database
containers are for development, not a production database topology.

Deployment status: only the private S3 data bucket and CSV-validation Lambda
are live. The EC2, Atlas, Nginx/HTTPS, application IAM role, CloudWatch alarms,
and Budget elements above describe the target topology and are not deployed.

## Request and data flows

1. The browser sends an authenticated request to the API through HTTPS ingress.
2. The API validates identity, role, input, and hotel ownership before reading
   or mutating operational records.
3. Booking creation acquires unique room-night locks in MongoDB before storing
   the booking. Conflicting requests receive a conflict response.
4. The ETL worker polls source collections, applies a 60-second overlap, and
   commits PostgreSQL upserts and checkpoints transactionally.
5. Staff analytics endpoints query PostgreSQL; authorization remains checked
   against MongoDB.
6. Optional AI features pass only task context to the configured provider and
   return a fallback if the provider is unavailable.
7. S3 object events invoke the CSV validator only for `incoming/*.csv`.
   Validation reports contain schema and count metadata, not CSV rows.

## Trust boundaries

- Browser input is untrusted; API authorization and schema validation are
  authoritative.
- Review text and uploaded CSV data are untrusted. Reviews are sanitized before
  AI prompting; CSV content is parsed only by the validator.
- AI output is untrusted draft text, not an operational fact or a database
  mutation.
- AWS IAM roles, network security groups, S3 public-access blocking, and
  externally managed secrets protect cloud boundaries.

## Deployment constraints and known gaps

- Compose binds ports 8000 and 5173 to loopback; a configured Nginx certificate
  and DNS name are required for HTTPS.
- MongoDB and PostgreSQL ports are not published by the base Compose file.
- S3-backed hotel/room images and AI report persistence require `S3_BUCKET`
  and the scoped application role. Without S3, local reports remain in browser
  storage and development media may use the explicitly enabled data-URL mode.
- The optional PySpark job reads synthetic booking CSVs and writes monthly
  Parquet aggregates; it is not the live application ETL and does not ingest
  Kaggle data or MongoDB collections.
- No hosted ML artifact delivery mechanism is present.
- A single EC2 host is a demonstration deployment, not a highly available
  architecture.
