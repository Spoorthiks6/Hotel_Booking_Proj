# AWS Deployment and Operations

## Status and architecture

The repository includes Dockerfiles, a Compose production override, EC2
bootstrap/deploy scripts, an Nginx example, CloudFormation templates for a
private S3 bucket, CSV validation Lambda, CloudWatch alarms, and an AWS Budget.
The following limited AWS slice is deployed in `ap-south-2`:

- Stack `hotel-booking-data`: private, versioned, AES-256 encrypted data bucket
  named `hotel-booking-csv-data-20261202-1845-a9f3`.
- Stack `hotel-booking-csv-validator`: Lambda validator with an S3 event for
  `incoming/*.csv`, scoped IAM, and retained Lambda logs.
- A synthetic CSV triggered validation and produced
  `validation/incoming/validator-trigger-recheck-20261202.csv.validation.json`.
  The trigger was verified after reapplying the notification configuration.
- Synthetic test uploads and their validation reports remain in the bucket;
  remove them only through an explicitly approved cleanup.

EC2, MongoDB Atlas, application instance roles, DNS/HTTPS, EC2 CloudWatch
shipping/alarms, and the AWS Budget have not been deployed. The monitoring
template requires an EC2 instance, SNS topic, alert email, and a user-approved
monthly budget. The project is not yet a production cloud deployment.

Recommended demonstration topology:

- **EC2 / Docker Compose:** React frontend, FastAPI API, PostgreSQL analytics
  database, and ETL worker.
- **MongoDB Atlas:** operational MongoDB reachable only through private,
  restricted network access where feasible.
- **S3:** encrypted, versioned private object bucket for dataset files and
  Lambda validation reports.
- **Lambda:** triggered on `incoming/*.csv`, validates the schema, and writes
  JSON summaries under `validation/`.
- **CloudWatch:** EC2 system/container logs, memory/disk metrics, Lambda logs,
  EC2 CPU and Lambda error alarms.
- **AWS Budgets:** monthly actual-cost notification at 80% of the configured
  budget. A budget notification is not a spending cap.

When `S3_BUCKET` is configured, the API writes hotel/room photos under
`media/hotels/` and AI report JSON under `reports/hotels/`. Hotel and room
records retain object keys; the API issues 15-minute signed GET URLs. Staff
ownership is checked before image uploads and report retrieval. Without a
bucket, reports remain in browser local storage; local image data-URL fallback
is controlled by `VITE_LOCAL_MEDIA_FALLBACK` and must be disabled in production.
The app must use an EC2 instance role or another short-lived AWS identity; do
not add access keys to application configuration.

## Prerequisites

- An AWS account with billing alerts enabled, a supported AWS Region, AWS CLI
  credentials for an operator, and CloudFormation permissions.
- A unique S3 bucket name and an existing notification SNS topic ARN.
- An EC2 instance ID, an email address for budget alerts, and a DNS name.
- A MongoDB Atlas cluster/network allow-list and database user.
- HTTPS certificate and Google/AI credentials only if those integrations are
  enabled.
- An instance profile for EC2 with the necessary CloudWatch agent permissions
  and, if used, the scoped SSM/KMS permissions in `iam/`.
- The app S3 access policy in `iam/app_s3_storage_policy.json`, with the bucket
  placeholder replaced and attached to the application runtime role.
- A private same-region S3 artifact bucket for Lambda deployment packages.

Do not place AWS access keys in `.env`, source, shell history, image layers, or
user data. Use the operator's short-lived AWS identity for provisioning and an
instance role for EC2 runtime operations. Store app secrets in SSM Parameter
Store SecureString or Secrets Manager; restrict decryption to the exact key.

## 1. Create the private data bucket

From the repository root, choose a globally unique bucket name and deploy:

```bash
aws cloudformation deploy \
  --template-file aws/templates/data_bucket.yml \
  --stack-name hotel-booking-data \
  --parameter-overrides BucketName=REPLACE_WITH_UNIQUE_BUCKET_NAME \
  --region REPLACE_WITH_REGION
```

The template enables S3-managed encryption, versioning, all four public-access
blocks, bucket-owner-enforced ownership, a TLS-only bucket policy, and
abort-incomplete-multipart-upload cleanup. It does not configure object
expiration because datasets and validation evidence may need retention.
Define a retention policy and version-expiration rules appropriate to the
organization before production.

Create a separate private, encrypted artifact bucket in the same region (or
use a separately governed artifact store). Restrict the deployment identity to
upload Lambda packages and the Lambda service to read only the package it
needs. Do not use the incoming/validation prefixes for code artifacts.

For uploads, use `incoming/` as the prefix. A `validation/` report is generated
for each CSV. The function limits each object to 25 MiB, accepts UTF-8 CSVs
matching the synthetic-bookings or Kaggle hotel-demand required columns, and
does not write CSV rows into its report. Restrict who can read uploaded files
and validation reports; these objects may still contain sensitive information.

## 2. Deploy the CSV validator

Set the deployment environment in the shell, not a committed file:

```bash
export AWS_REGION=REPLACE_WITH_REGION
export DATA_BUCKET_NAME=REPLACE_WITH_DATA_BUCKET
export ARTIFACT_BUCKET_NAME=REPLACE_WITH_PRIVATE_ARTIFACT_BUCKET
bash lambda/validate_csv/deploy.sh
```

The script packages Python 3.12 dependencies, uploads a uniquely named ZIP,
and deploys `aws/templates/csv_validator.yml`. The template creates a
resource-scoped Lambda role, log retention, invocation permission, and an S3
notification for `incoming/*.csv`. Its notification custom resource preserves
other Lambda, SNS, SQS, and EventBridge notification settings while adding or
removing its own rule. Deploy this against a bucket in the Lambda's Region.

Upload a small non-sensitive test fixture and confirm a report appears under
`validation/`. Confirm malformed CSVs return a failed validation report. Do not
upload real guest datasets until the organization's data handling and retention
requirements are approved.

## 3. EC2, Docker, and HTTPS ingress

1. Provision an Amazon Linux 2023 EC2 instance in a private subnet where
   possible. Attach a role before running the bootstrap script.
2. Security group inbound rules:
   - TCP 22 only from a named administrator IP/CIDR or use Systems Manager
     Session Manager and remove SSH ingress.
   - TCP 80/443 only as needed for public HTTP redirect and HTTPS.
   - Never allow public ingress to TCP 8000, 5173, 27017, or 5432.
3. Egress should be restricted to required package/repository, Atlas, AI
   provider (if enabled), and AWS endpoints where practical.
4. Bootstrap Docker, Nginx, and CloudWatch Agent:

   ```bash
   sudo bash aws/ec2/bootstrap_amazon_linux_2023.sh
   docker compose version
   ```

   If `docker compose` is unavailable in the base image, install the supported
   Compose v2 plugin from the approved package source before deployment.
5. Clone/sync the application at `/opt/hotel-booking/app`. Provision
   `/etc/hotel-booking/runtime.env` through the selected secret-management
   process, owned by root with mode `600`. Set production values, including:
   `APP_ENV=production`, `MONGODB_URI` (Atlas), `POSTGRES_PASSWORD`,
   `JWT_SECRET`, `OAUTH_SESSION_SECRET`, `FRONTEND_URL`,
   `GOOGLE_REDIRECT_URI`, `CORS_ORIGINS`, `AWS_REGION`, `S3_BUCKET`, and
   `VITE_API_URL`. Set `VITE_LOCAL_MEDIA_FALLBACK=false` for production builds.
6. `VITE_API_URL` is embedded during the frontend image build; set it to
   `https://REPLACE_WITH_DOMAIN/api` before building. Configure Google OAuth
   callback as `https://REPLACE_WITH_DOMAIN/api/auth/google/callback` if used.
7. Obtain and install a valid certificate at the paths in
   `aws/ec2/nginx.conf`, replace every `REPLACE_WITH_DOMAIN`, install the file
   under `/etc/nginx/conf.d/`, and validate/reload Nginx:

   ```bash
   sudo nginx -t
   sudo systemctl enable --now nginx
   ```
8. Deploy the containers:

   ```bash
   sudo APP_DIR=/opt/hotel-booking/app \
     DEPLOY_ENV_FILE=/etc/hotel-booking/runtime.env \
     bash /opt/hotel-booking/app/aws/ec2/deploy_app.sh
   ```

   The Compose file binds the frontend/API host ports to loopback; host Nginx
   proxies `/` and `/api/` to those ports. Review the proxy and certificate
   configuration before exposing the instance.

The existing Compose file still starts local MongoDB and PostgreSQL services.
Use Atlas for operational MongoDB by setting `MONGODB_URI`; the unused Compose
MongoDB service is not a managed Atlas integration. PostgreSQL remains a
container in this example. For production, prefer managed/private database
services, backups, TLS, and an explicit migration/restore process.

The backend image contains only the source and dependencies. ML joblib files
are ignored by Git; arrange a trusted training/build pipeline to include
compatible model artifacts in the backend build context if live ML prediction
is required. Do not download or load untrusted joblib objects in production.

## 4. IAM

Use an EC2 instance profile and Lambda execution role; do not use long-lived
access keys. JSON examples in `iam/` contain placeholders which must be
replaced before attachment:

- `ec2_cloudwatch_policy.json`: writes logs only to the two configured
  application log groups and publishes only the `HotelBooking/EC2` metric
  namespace.
- `ec2_runtime_policy.json`: optional exact-path SSM parameter reads and
  decrypt permission for a specific customer-managed key. It is not required
  by the supplied deploy script, which reads a root-owned env file.
- `lambda_csv_validator_policy.json`: example prefix-scoped S3 read/write and
  log actions. The CloudFormation Lambda template creates its own scoped
  execution policy; use that role rather than attaching the standalone example
  as well.
- `s3_bucket_tls_policy.json`: an example TLS-deny policy; the data bucket
  template already applies the equivalent policy.

The EC2 role may additionally need AWS-managed Systems Manager permissions if
Session Manager is enabled. Review all effective policies and organization
SCPs. Do not grant `s3:*`, `iam:*`, or wildcard KMS decryption to application
roles.

## 5. CloudWatch and budget alert

Create an SNS topic and subscription first, then deploy the monitoring stack:

```bash
aws cloudformation deploy \
  --template-file aws/templates/monitoring_and_budget.yml \
  --stack-name hotel-booking-monitoring \
  --parameter-overrides \
    AlarmTopicArn=REPLACE_WITH_SNS_TOPIC_ARN \
    Ec2InstanceId=REPLACE_WITH_EC2_INSTANCE_ID \
    LambdaFunctionName=hotel-booking-csv-validator \
    MonthlyBudgetUsd=100 \
    BudgetAlertEmail=REPLACE_WITH_ALERT_EMAIL \
  --region REPLACE_WITH_REGION
```

The template creates an EC2 CPU alarm (80% for two five-minute periods), a
Lambda error alarm, and a monthly actual-cost budget notification at 80%. SNS
email subscriptions and budget email notifications may require confirmation.
The CloudWatch Agent publishes memory/disk metrics and ships host/container
logs to `/hotel-booking/ec2/*`; the instance role must allow those exact
destinations. Verify log groups, log retention, alarm state, and SNS delivery
after deployment. Alarms and budgets do not automatically remediate or stop
resources.

## 6. Application S3 configuration, backups, and monitoring

Set `AWS_REGION` and `S3_BUCKET` for the backend. The runtime role needs only
`s3:GetObject` and `s3:PutObject` on `media/hotels/*` and `reports/hotels/*`,
as shown in `iam/app_s3_storage_policy.json`. It does not need `s3:ListBucket`
or delete access. Keep the bucket private; images are displayed through
short-lived signed URLs. The CSV validator continues to use only `incoming/`
and `validation/` under its separate role.

S3 may hold CSV datasets under `incoming/`, validator reports under
`validation/`, application images under `media/hotels/`, and AI reports under
`reports/hotels/`. Keep separate prefixes and role policies. Lifecycle/version
retention, replication, backup, and restore are operator responsibilities. Do
not assume versioning is a backup until restore is tested. Generated AI reports
contain analytics context only and must be retrieved through the role-checked
API, not public object URLs. Removing an image reference does not delete its S3
object; review and clean orphaned media through an approved retention process.

Review CloudWatch application logs for errors without logging credentials,
tokens, guest PII, or raw CSV rows. Restrict log readers and retention. Alert
thresholds are demonstration defaults; tune them with production traffic and
budget. Add database health/backup alarms and security monitoring before
handling production data.

## 7. Rollback and cost

Use CloudFormation stack updates and retained data buckets deliberately; do
not delete a stack to roll back if it owns needed data. Back up MongoDB and
PostgreSQL before schema or application changes. Keep an AMI/EBS snapshot and
known-good image tags, and practice restoring them.

EC2, EBS, S3 storage/requests, Lambda, CloudWatch ingestion, NAT, Atlas, and
external AI calls can incur charges. Set AWS Budgets and billing alerts before
creating resources, use a disposable test environment, and delete only
resources confirmed to be in scope.

## Explicitly not provided

This repository does not provision VPCs, subnets, security groups, IAM
instance profiles, Atlas, DNS, certificates, HTTPS load balancers, frontend
static hosting, automatic database backup, or production secret rotation.
The remaining templates and scripts must be reviewed and tested in a controlled
account before production use.
