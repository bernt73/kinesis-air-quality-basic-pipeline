# Single bucket serving both the private raw data (air-quality/*) and the
# public dashboard feed (public/*). Versioning is intentionally disabled.

# checkov:skip=CKV_AWS_18: access logging omitted — portfolio scope, no audit requirement
# checkov:skip=CKV_AWS_21: versioning intentionally disabled — latest.json is an ephemeral, regenerated feed and raw objects use unique keys
# checkov:skip=CKV2_AWS_6: public access block intentionally omitted — the public/* prefix must be world-readable for the dashboard
# checkov:skip=CKV2_AWS_62: event notifications are configured in the lambda module, not here
resource "aws_s3_bucket" "data" {
  bucket = var.bucket_name
}

resource "aws_s3_bucket_server_side_encryption_configuration" "data" {
  bucket = aws_s3_bucket.data.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "data" {
  bucket = aws_s3_bucket.data.id

  rule {
    id     = "raw-data-ia-transition"
    status = "Enabled"

    filter {
      prefix = "air-quality/"
    }

    transition {
      days          = var.ia_transition_days
      storage_class = "STANDARD_IA"
    }
  }
}

# Public read on the dashboard feed prefix only; air-quality/* stays private.
data "aws_iam_policy_document" "public_read" {
  statement {
    sid    = "PublicReadPublicPrefix"
    effect = "Allow"

    principals {
      type        = "*"
      identifiers = ["*"]
    }

    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.data.arn}/public/*"]
  }
}

resource "aws_s3_bucket_policy" "public_read" {
  bucket = aws_s3_bucket.data.id
  policy = data.aws_iam_policy_document.public_read.json
}

resource "aws_s3_bucket_cors_configuration" "data" {
  bucket = aws_s3_bucket.data.id

  cors_rule {
    allowed_methods = ["GET", "HEAD"]
    allowed_origins = var.pages_origin != "" ? [var.pages_origin] : ["*"]
    allowed_headers = ["*"]
    max_age_seconds = 3600
  }
}
