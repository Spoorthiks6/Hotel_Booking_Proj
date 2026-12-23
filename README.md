# Hotel Booking & Dynamic Pricing Platform

A full-stack hotel discovery and booking application with customer, hotel-staff, admin, and head-admin workflows. The frontend is built with React/Vite; the API uses FastAPI; MongoDB stores operational records and PostgreSQL stores analytics projections.

## Features

- **Hotel booking:** search hotels, check room availability and prices, create or cancel bookings, and review completed stays.
- **Role-based access:** public registration creates customers only; administrators create staff and assign hotels; head admins manage administrator roles and global staff access, with changes recorded in an audit log.
- **Staff operations:** manage assigned hotels, rooms, inventory blocks, bookings, price overrides, and review content.
- **Booking integrity:** unique MongoDB `(room, date)` locks prevent overlapping reservations for the same room-night under concurrent requests.
- **Analytics:** a polling ETL worker incrementally projects booking and room data from MongoDB into PostgreSQL for staff dashboards.
- **Machine learning:** staff-facing ADR price suggestions, cancellation-risk estimates, and exploratory guest segments. The documented experiment uses synthetic data and is not production evidence.
- **AI assistance:** optional database-grounded chat, analytics reports, and content drafts. Drafts require human review; the assistant cannot create or cancel bookings.
- **Data and AWS examples:** synthetic CSV generation, optional CSV validation, a separate PySpark batch job, and an S3-triggered CSV validation Lambda.

## Technology overview

| Area | Technologies |
|---|---|
| Web application | React 18, Vite, React Router, Recharts |
| API | Python, FastAPI |
| Operational database | MongoDB |
| Analytics database | PostgreSQL, populated by the incremental ETL worker |
| ML and data | scikit-learn, pandas, optional PySpark |
| Cloud examples | AWS S3, Lambda, CloudFormation, IAM, CloudWatch |

## Run locally with Docker Compose

### Requirements

- Docker Engine or Docker Desktop with the Compose v2 plugin.
- Git, if cloning the repository.

### Start

From the repository root:

```bash
cp .env.example .env
```

Edit `.env` and replace `POSTGRES_PASSWORD` and `JWT_SECRET` with unique local values. Keep `.env` private and never commit it. AI-provider and Google OAuth settings are optional.

```bash
docker compose up --build
```

The Compose stack starts the FastAPI API, React frontend, MongoDB, PostgreSQL, and analytics ETL worker. The published ports bind to loopback.

| Service | Local URL |
|---|---|
| Web application | http://localhost:5173 |
| API | http://localhost:8000 |
| Interactive API docs | http://localhost:8000/docs |
| API readiness | http://localhost:8000/api/health/ready |

Stop the stack with `docker compose down`. Named database volumes are retained. For configuration and deployment details, see [AWS deployment and operations](docs/aws_documentation.md).

## Development and verification

The project verification report lists the exact environment and boundaries. The documented local checks are:

```bash
pip install -r backend/requirements-dev.txt -r data/requirements-spark.txt
JWT_SECRET=local-test-secret-change-me python -m pytest -q
(cd frontend && npm ci && npm run build)
```

Generate deterministic synthetic CSVs with `python3 data/generate_synthetic.py`. To train the demonstration models after generating data, run `(cd backend && python -m app.ml.training)`. See [dataset documentation](docs/dataset_documentation.md), [ML documentation](docs/ml_documentation.md), and [data engineering](docs/data_engineering_documentation.md) before interpreting generated results.

## Documentation

Start with the [documentation index](docs/README.md). Key guides:

- [Project proposal](docs/project_proposal.md) and [software requirements](docs/software_requirements_specification.md)
- [System architecture](docs/system_architecture.md) and [database design](docs/database_design.md)
- [Role-based access management](docs/access_management.md)
- [Data engineering](docs/data_engineering_documentation.md) and [dataset documentation](docs/dataset_documentation.md)
- [Machine learning](docs/ml_documentation.md) and [AI / responsible AI](docs/ai_documentation.md)
- [AWS deployment and operations](docs/aws_documentation.md)
- [Testing report](docs/testing_report.md) and [concurrent booking results](docs/concurrency_test_results.md)
- [Final report outline](docs/final_report_outline.md)

## Verification status and limitations

The latest RBAC validation reports 57 Python tests passed and 1 skipped (with 2 dependency deprecation warnings), plus a successful frontend production build. A separate recorded booking test completed 200 concurrent requests with 1 booking success, 199 HTTP 409 conflicts, and no duplicate locked nights. These are local test results, not a production capacity guarantee.

Only the private S3 data bucket and CSV-validation Lambda slice is documented as deployed and verified in AWS. EC2, MongoDB Atlas, application IAM, HTTPS, CloudWatch alarms, and budget notifications are not deployed. Live AI-provider calls, Google OAuth, and the PostgreSQL/Compose live integration were not verified in the recorded test environment. See the [testing report](docs/testing_report.md) and [AWS guide](docs/aws_documentation.md) for the full scope.

Synthetic data and model metrics are demonstrations, not real guest data or evidence of real-world performance. Review the [ML limitations](docs/ml_documentation.md) before using any model output.
