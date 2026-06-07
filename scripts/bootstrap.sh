#!/usr/bin/env bash
#
# Bootstrap the Terraform remote-state S3 bucket. Idempotent: safe to re-run.
# Run once per AWS account before the first `terraform init`/`apply`.
#
# The OIDC identity provider and the `github-actions` IAM role are created
# out-of-band and are NOT managed by this script or the Terraform stack.
#
# Usage:
#   AWS_REGION=us-east-1 ./scripts/bootstrap.sh
#
# Then init Terraform with the matching backend config:
#   terraform -chdir=terraform init \
#     -backend-config="bucket=${STATE_BUCKET}" \
#     -backend-config="region=${AWS_REGION}"

set -euo pipefail

AWS_REGION="${AWS_REGION:-us-east-1}"
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
STATE_BUCKET="${STATE_BUCKET:-kinesis-aq-tfstate-${ACCOUNT_ID}}"

echo "Account:      ${ACCOUNT_ID}"
echo "Region:       ${AWS_REGION}"
echo "State bucket: ${STATE_BUCKET}"

if aws s3api head-bucket --bucket "${STATE_BUCKET}" 2>/dev/null; then
  echo "State bucket already exists — nothing to create."
else
  echo "Creating state bucket..."
  if [ "${AWS_REGION}" = "us-east-1" ]; then
    aws s3api create-bucket \
      --bucket "${STATE_BUCKET}" \
      --region "${AWS_REGION}"
  else
    aws s3api create-bucket \
      --bucket "${STATE_BUCKET}" \
      --region "${AWS_REGION}" \
      --create-bucket-configuration "LocationConstraint=${AWS_REGION}"
  fi
fi

echo "Enabling encryption + blocking public access on the state bucket..."
aws s3api put-bucket-encryption \
  --bucket "${STATE_BUCKET}" \
  --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'

aws s3api put-public-access-block \
  --bucket "${STATE_BUCKET}" \
  --public-access-block-configuration \
  "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"

echo
echo "Done. Initialise Terraform with:"
echo "  terraform -chdir=terraform init \\"
echo "    -backend-config=\"bucket=${STATE_BUCKET}\" \\"
echo "    -backend-config=\"region=${AWS_REGION}\""
