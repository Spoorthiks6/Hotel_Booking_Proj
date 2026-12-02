# Hotel Booking and Dynamic Pricing Platform — Project Proposal

## Summary

This project is a full-stack hotel discovery and booking application with
customer, hotel-staff, and administrator workflows. It combines a React client,
FastAPI API, MongoDB operational store, PostgreSQL analytics store, tabular ML
demonstrations, and optional generative-AI features.

## Problem and goals

Small hotel operations need a single system for listing rooms, managing
availability and prices, handling reservations, and reviewing business
performance. A naive availability check can accept overlapping reservations
under concurrent requests. Separately, operational booking data is not shaped
for dashboard aggregations.

Project goals:

- Provide role-checked account, hotel, room, booking, pricing, review, and
  analytics workflows.
- Prevent two customers from reserving the same room-night concurrently.
- Keep operational writes in MongoDB and incrementally publish analytics
  records to PostgreSQL.
- Demonstrate staff-facing price estimates, cancellation-risk estimates, and
  exploratory guest segments without automating consequential decisions.
- Offer optional grounded AI assistance and draft generation with explicit
  privacy and human-review controls.
- Supply reproducible local setup, tests, documentation, and parameterized AWS
  deployment assets.

## Scope and boundaries

In scope are the application code and deployment examples in this repository,
synthetic datasets for reproducible demonstrations, and user-supplied optional
Kaggle CSV validation. Synthetic records are not operational or real guest data.

The repository does not provision an AWS account, custom domain, certificates,
Google OAuth credentials, AI-provider account, MongoDB Atlas cluster, EC2 host,
or production monitoring subscription. The private S3 data bucket and CSV
validation Lambda are deployed; application code can use S3 for hotel/room
images and AI reports when a least-privilege runtime identity is configured.
EC2, Atlas, HTTPS, alarms, and budget notifications remain deployment work.
The optional PySpark batch job processes synthetic booking CSVs and is separate
from the operational MongoDB-to-PostgreSQL ETL.

## Users

- **Customer:** search hotels, check availability and prices, reserve/cancel
  rooms, review completed stays, and use the read-only AI assistant.
- **Hotel staff:** manage only properties they own, inventory and pricing,
  bookings, dashboards, ML insights, AI reports, and content drafts.
- **Administrator:** use administrative workflows and oversee the platform.
- **Operator/developer:** configure local services or deploy the application
  with cloud resources, least-privilege roles, and monitoring.

## Success measures

- Unit/API suite passes and frontend production build completes.
- In the measured concurrency test, 200 simultaneous requests for one
  room/date range produce exactly one booking, 199 conflicts, and no duplicate
  date locks.
- ETL upserts are repeatable and dashboards read the PostgreSQL analytics
  schema.
- AI output uses verified supplied context, avoids sending guest PII, and
  requires human review for generated content.
- Production deployment keeps databases private and terminates HTTPS at an
  explicitly configured ingress.

## Risks and assumptions

The ML experiment is trained on synthetic data and is not evidence of
production-level forecasting. Model files are generated locally and are not
committed. LLM output can be inaccurate despite context constraints. AWS
resources incur costs and require account-level configuration. The application
must be tested with representative data and a production security review before
handling real guests.
