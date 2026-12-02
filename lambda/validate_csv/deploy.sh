#!/usr/bin/env bash
set -euo pipefail

AWS_REGION="${AWS_REGION:?Set AWS_REGION}"
DATA_BUCKET_NAME="${DATA_BUCKET_NAME:?Set DATA_BUCKET_NAME to the private application data bucket}"
ARTIFACT_BUCKET_NAME="${ARTIFACT_BUCKET_NAME:?Set ARTIFACT_BUCKET_NAME to a private, same-region deployment bucket}"
FUNCTION_NAME="${FUNCTION_NAME:-hotel-booking-csv-validator}"
STACK_NAME="${STACK_NAME:-hotel-booking-csv-validator}"
ARTIFACT_KEY="${ARTIFACT_KEY:-hotel-booking/csv-validator-$(date -u +%Y%m%dT%H%M%SZ)-$$.zip}"
SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
PACKAGE_DIR="$(mktemp -d)"
trap 'rm -rf "$PACKAGE_DIR"' EXIT

python3 -m pip install \
  --only-binary=:all: \
  --platform manylinux2014_x86_64 \
  --implementation cp \
  --python-version 3.12 \
  --abi cp312 \
  -r "$SCRIPT_DIR/requirements.txt" \
  -t "$PACKAGE_DIR"
cp "$SCRIPT_DIR/handler.py" "$PACKAGE_DIR/handler.py"
(
  cd "$PACKAGE_DIR"
  zip -q -r function.zip .
)

aws s3 cp "$PACKAGE_DIR/function.zip" "s3://$ARTIFACT_BUCKET_NAME/$ARTIFACT_KEY" \
  --sse AES256 \
  --region "$AWS_REGION"
aws cloudformation deploy \
  --template-file "$SCRIPT_DIR/../../aws/templates/csv_validator.yml" \
  --stack-name "$STACK_NAME" \
  --capabilities CAPABILITY_IAM \
  --region "$AWS_REGION" \
  --parameter-overrides \
    "FunctionName=$FUNCTION_NAME" \
    "DataBucketName=$DATA_BUCKET_NAME" \
    "ArtifactBucketName=$ARTIFACT_BUCKET_NAME" \
    "ArtifactKey=$ARTIFACT_KEY"

echo "Deployed $FUNCTION_NAME with an incoming/*.csv S3 trigger on $DATA_BUCKET_NAME."
