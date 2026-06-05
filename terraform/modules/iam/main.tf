# Least-privilege execution roles. ARNs are constructed deterministically from
# the project name + account/region so this module has no dependency on the
# kinesis module (avoids an iam <-> kinesis cycle).

locals {
  stream_arn   = "arn:aws:kinesis:${var.region}:${var.account_id}:stream/${var.stream_name}"
  firehose_arn = "arn:aws:firehose:${var.region}:${var.account_id}:deliverystream/${var.firehose_name}"
  log_arn      = "arn:aws:logs:${var.region}:${var.account_id}:log-group:/aws/lambda/${var.project_name}-*"
}

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "firehose_assume" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["firehose.amazonaws.com"]
    }
  }
}

# Shared CloudWatch Logs statement for the Lambda roles.
data "aws_iam_policy_document" "logs" {
  statement {
    sid       = "Logs"
    effect    = "Allow"
    actions   = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${local.log_arn}:*"]
  }
}

# ---------------------------------------------------------------------------
# Producer role: PutRecords to the stream only.
# ---------------------------------------------------------------------------
resource "aws_iam_role" "producer" {
  name               = "${var.project_name}-producer-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

data "aws_iam_policy_document" "producer" {
  source_policy_documents = [data.aws_iam_policy_document.logs.json]

  statement {
    sid       = "KinesisPut"
    effect    = "Allow"
    actions   = ["kinesis:PutRecords", "kinesis:PutRecord"]
    resources = [local.stream_arn]
  }
}

resource "aws_iam_role_policy" "producer" {
  name   = "${var.project_name}-producer-policy"
  role   = aws_iam_role.producer.id
  policy = data.aws_iam_policy_document.producer.json
}

# ---------------------------------------------------------------------------
# Processor role: read the stream, write to Firehose.
# ---------------------------------------------------------------------------
resource "aws_iam_role" "processor" {
  name               = "${var.project_name}-processor-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

data "aws_iam_policy_document" "processor" {
  source_policy_documents = [data.aws_iam_policy_document.logs.json]

  statement {
    sid    = "KinesisRead"
    effect = "Allow"
    actions = [
      "kinesis:GetRecords",
      "kinesis:GetShardIterator",
      "kinesis:DescribeStream",
      "kinesis:DescribeStreamSummary",
      "kinesis:ListShards",
    ]
    resources = [local.stream_arn]
  }

  statement {
    sid       = "FirehosePut"
    effect    = "Allow"
    actions   = ["firehose:PutRecord", "firehose:PutRecordBatch"]
    resources = [local.firehose_arn]
  }
}

resource "aws_iam_role_policy" "processor" {
  name   = "${var.project_name}-processor-policy"
  role   = aws_iam_role.processor.id
  policy = data.aws_iam_policy_document.processor.json
}

# ---------------------------------------------------------------------------
# Summary role: read air-quality/*, write public/*.
# ---------------------------------------------------------------------------
resource "aws_iam_role" "summary" {
  name               = "${var.project_name}-summary-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

data "aws_iam_policy_document" "summary" {
  source_policy_documents = [data.aws_iam_policy_document.logs.json]

  statement {
    sid       = "ListBucket"
    effect    = "Allow"
    actions   = ["s3:ListBucket"]
    resources = [var.bucket_arn]
    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["air-quality/*"]
    }
  }

  statement {
    sid       = "ReadRaw"
    effect    = "Allow"
    actions   = ["s3:GetObject"]
    resources = ["${var.bucket_arn}/air-quality/*"]
  }

  statement {
    sid       = "WritePublic"
    effect    = "Allow"
    actions   = ["s3:PutObject"]
    resources = ["${var.bucket_arn}/public/*"]
  }
}

resource "aws_iam_role_policy" "summary" {
  name   = "${var.project_name}-summary-policy"
  role   = aws_iam_role.summary.id
  policy = data.aws_iam_policy_document.summary.json
}

# ---------------------------------------------------------------------------
# Firehose delivery role: write objects to the bucket's air-quality/* prefix.
# ---------------------------------------------------------------------------
resource "aws_iam_role" "firehose" {
  name               = "${var.project_name}-firehose-role"
  assume_role_policy = data.aws_iam_policy_document.firehose_assume.json
}

data "aws_iam_policy_document" "firehose" {
  statement {
    sid       = "BucketLevel"
    effect    = "Allow"
    actions   = ["s3:GetBucketLocation", "s3:ListBucket"]
    resources = [var.bucket_arn]
  }

  statement {
    sid    = "ObjectLevel"
    effect = "Allow"
    actions = [
      "s3:AbortMultipartUpload",
      "s3:GetObject",
      "s3:PutObject",
    ]
    resources = ["${var.bucket_arn}/air-quality/*", "${var.bucket_arn}/errors/*"]
  }
}

resource "aws_iam_role_policy" "firehose" {
  name   = "${var.project_name}-firehose-policy"
  role   = aws_iam_role.firehose.id
  policy = data.aws_iam_policy_document.firehose.json
}
