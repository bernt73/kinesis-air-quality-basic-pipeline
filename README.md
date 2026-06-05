# kinesis-air-quality-basic-pipeline

Serverless AWS streaming pipeline that ingests real-time air quality measurements
from the [OpenAQ API v3](https://docs.openaq.org/), transforms them, and stores them
in S3 — provisioned via modular Terraform and gated by a GitHub Actions CI/CD pipeline.

Portfolio showcase of GitHub CI/CD, Terraform IaC, and AWS streaming services
(Kinesis Data Stream → Lambda → Kinesis Firehose → S3).
