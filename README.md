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
- **Destroy gate:** `terraform destroy` runs only via the `Deploy` workflow's
  manual `destroy` dispatch, gated by the `destroy-gate` GitHub Environment. That
  protection is only real if you configure required reviewers on the
  `destroy-gate` environment in repo settings — otherwise it runs unattended.
- **Branch protection:** set `main` to require PRs + the four status checks
  (`terraform-checks`, `security-scan`, `lint-and-test`, `terraform-plan`),
  linear history, and 0 required approvals (solo developer).
