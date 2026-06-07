# kinesis-air-quality-basic-pipeline

Serverless AWS streaming pipeline that ingests real-time air quality measurements
from the [OpenAQ API v3](https://docs.openaq.org/), transforms them, and stores them
in S3 — provisioned via modular Terraform and gated by a GitHub Actions CI/CD pipeline.

Portfolio showcase of GitHub CI/CD, Terraform IaC, and AWS streaming services
(Kinesis Data Stream → Lambda → Kinesis Firehose → S3).

## Deployment prerequisites & notes

- **State bucket:** run `scripts/bootstrap.sh` once per account, then
  `terraform -chdir=terraform init -backend-config="bucket=..." -backend-config="region=..."`.
- **OIDC:** the GitHub OIDC provider and `github-actions` IAM role are created
  out-of-band (not by this stack). Set repo secrets `AWS_ROLE_ARN`, `AWS_REGION`,
  and `OPENAQ_API_KEY` (consumed as `TF_VAR_openaq_api_key`).
- **Public feed access:** the data bucket exposes a public-read `public/*` prefix
  for the dashboard feed. If the AWS **account** has Block Public Access enabled at
  the account level, the bucket policy will be rejected at apply — either allow it
  for this bucket or switch the `cloudfront` module to Origin Access Control.
- **Known limitation:** the processor's Kinesis event-source mapping uses
  bisect-on-error with 5 retries but no dead-letter destination; exhausted poison
  batches are dropped (acceptable for this demo; add an on-failure SQS destination
  to harden).
- **Lambda handlers** under `lambdas/` are stubs at this stage and are implemented
  in a later subsystem.
