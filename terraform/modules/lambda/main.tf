locals {
  functions = ["producer", "processor", "summary"]
}

# Package each Lambda's source directory into a zip.
data "archive_file" "fn" {
  for_each    = toset(local.functions)
  type        = "zip"
  source_dir  = "${var.lambda_source_dir}/${each.key}"
  output_path = "${var.build_dir}/${each.key}.zip"
}

# ---------------------------------------------------------------------------
# Producer: scheduled by EventBridge, writes to Kinesis.
# ---------------------------------------------------------------------------
resource "aws_lambda_function" "producer" {
  function_name    = "${var.project_name}-producer"
  role             = var.producer_role_arn
  runtime          = var.runtime
  handler          = "handler.lambda_handler"
  filename         = data.archive_file.fn["producer"].output_path
  source_code_hash = data.archive_file.fn["producer"].output_base64sha256
  timeout          = 60
  memory_size      = 256

  environment {
    variables = {
      CITY_LOCATION_MAP = jsonencode(var.city_location_map)
      OPENAQ_API_KEY    = var.openaq_api_key
      OPENAQ_BASE_URL   = var.openaq_base_url
      KINESIS_STREAM    = var.stream_name
      PIPELINE_VERSION  = var.pipeline_version
    }
  }
}

resource "aws_cloudwatch_event_rule" "producer_schedule" {
  name                = "${var.project_name}-producer-schedule"
  schedule_expression = var.producer_schedule
}

resource "aws_cloudwatch_event_target" "producer" {
  rule      = aws_cloudwatch_event_rule.producer_schedule.name
  target_id = "producer-lambda"
  arn       = aws_lambda_function.producer.arn
}

resource "aws_lambda_permission" "allow_eventbridge" {
  statement_id  = "AllowEventBridgeInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.producer.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.producer_schedule.arn
}

# ---------------------------------------------------------------------------
# Processor: event source mapping from Kinesis, writes to Firehose.
# ---------------------------------------------------------------------------
resource "aws_lambda_function" "processor" {
  function_name    = "${var.project_name}-processor"
  role             = var.processor_role_arn
  runtime          = var.runtime
  handler          = "handler.lambda_handler"
  filename         = data.archive_file.fn["processor"].output_path
  source_code_hash = data.archive_file.fn["processor"].output_base64sha256
  timeout          = 60
  memory_size      = 256

  environment {
    variables = {
      FIREHOSE_STREAM  = var.firehose_name
      PIPELINE_VERSION = var.pipeline_version
    }
  }
}

resource "aws_lambda_event_source_mapping" "kinesis_to_processor" {
  event_source_arn                   = var.stream_arn
  function_name                      = aws_lambda_function.processor.arn
  starting_position                  = "LATEST"
  batch_size                         = var.processor_batch_size
  maximum_batching_window_in_seconds = 10
  bisect_batch_on_function_error     = true
  maximum_retry_attempts             = 5

  # The processor returns {"batchItemFailures": [...]} so only records that
  # failed to reach Firehose are retried (no duplicate redelivery of the rest).
  function_response_types = ["ReportBatchItemFailures"]
}

# ---------------------------------------------------------------------------
# Summary: triggered by S3 ObjectCreated under air-quality/, writes latest.json.
# ---------------------------------------------------------------------------
resource "aws_lambda_function" "summary" {
  function_name                  = "${var.project_name}-summary"
  role                           = var.summary_role_arn
  runtime                        = var.runtime
  handler                        = "handler.lambda_handler"
  filename                       = data.archive_file.fn["summary"].output_path
  source_code_hash               = data.archive_file.fn["summary"].output_base64sha256
  timeout                        = 60
  memory_size                    = 256
  reserved_concurrent_executions = var.summary_reserved_concurrency

  environment {
    variables = {
      DATA_BUCKET     = var.bucket_name
      PUBLIC_FEED_KEY = var.public_feed_key
      RAW_PREFIX      = var.raw_prefix
    }
  }
}

resource "aws_lambda_permission" "allow_s3" {
  statement_id  = "AllowS3Invoke"
  action        = "lambda:InvokeFunction"
  function_name  = aws_lambda_function.summary.function_name
  principal      = "s3.amazonaws.com"
  source_arn     = var.bucket_arn
  source_account = var.account_id
}

resource "aws_s3_bucket_notification" "raw_object_created" {
  bucket = var.bucket_name

  lambda_function {
    lambda_function_arn = aws_lambda_function.summary.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = var.raw_prefix
  }

  depends_on = [aws_lambda_permission.allow_s3]
}
