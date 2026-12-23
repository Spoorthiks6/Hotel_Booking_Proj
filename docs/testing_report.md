# Testing Report

## Scope

This report distinguishes automated local checks from integrations that need
external services or credentials. Local results below were run against the
current worktree; only the limited S3/CSV-validator slice is deployed in AWS.

## Verification run

| Area | Result |
|---|---|
| Complete Python suite for this RBAC update (Python 3.14) | 57 passed, 1 skipped; 2 dependency deprecation warnings |
| Frontend production build for this RBAC update | Passed; Vite reports the existing large-chunk advisory |
| Private S3 media/report unit tests (mock S3) | Passed as part of the Python suite |
| PySpark monthly ETL | A prior Python 3.12 run reported 4 tests passed; the optional Spark dependency was not installed in the current validation environment |
| Shell syntax, IAM/CloudWatch JSON, Lambda Python compile, YAML syntax, and Markdown local links | Passed in the prior infrastructure validation |
| `git diff --check` | Passed for this RBAC update |
| Compose CLI validation | Not run; Docker CLI unavailable in this environment |
| Concurrent booking (previously recorded) | 200 concurrent requests: 1 success, 199 HTTP 409, 0 unexpected; one active booking, two date locks, no duplicate nights, unique index present |
| AI external provider | Not run; no live provider call was made |
| Google OAuth live round trip | Not run; credentials unavailable |
| PostgreSQL/Compose live integration | Not run |
| AWS private data bucket and CSV validator | Deployed in `ap-south-2`; synthetic CSV S3 trigger and validation report were verified |
| Application S3 role, EC2/Atlas/HTTPS, CloudWatch delivery/alarm, and budget email | Not deployed or verified |

The concurrency measurement is preserved in
[`concurrency_test_results.json`](./concurrency_test_results.json), with its
procedure in [`concurrency_test_results.md`](./concurrency_test_results.md).
It is an observed test run, not a production capacity benchmark.

## Reproducible local checks

From the repository root, install the development dependencies in a dedicated
Python environment and run:

```bash
pip install -r backend/requirements-dev.txt -r data/requirements-spark.txt
JWT_SECRET=local-test-secret-change-me python -m pytest -q
(cd frontend && npm ci && npm run build)
```

For booking contention, follow the isolated-database instructions in
[`concurrency_test_results.md`](./concurrency_test_results.md). It intentionally
creates one booking and must not target a production database.

## Phase 7 validation requirements

Before calling a full cloud deployment accepted, also:

1. Recheck the deployed S3 validator trigger and report behavior after changes.
2. Verify public S3 access is blocked and insecure transport is denied.
3. Confirm EC2 security groups expose only intended ingress and MongoDB/
   PostgreSQL have no public listeners.
4. Verify CloudWatch log delivery, alarm notifications, and budget email
   subscription.
5. Test backup/restore and rollback procedures.

These checks are not marked passed because they require additional AWS resources
or account-specific verification.

## Known limitations

The synthetic ML metrics are not production benchmarks. AI outputs, live
external authentication, cloud monitoring, real Atlas connectivity, HTTPS, and
AWS costs have not been independently validated in this local test record.
