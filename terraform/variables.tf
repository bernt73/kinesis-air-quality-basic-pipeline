variable "aws_region" {
  description = "AWS region to deploy into."
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Name prefix applied to all resources and used as the `project` tag value."
  type        = string
  default     = "kinesis-aq"
}

variable "data_bucket_name" {
  description = "Name of the data/feed S3 bucket. Empty string => computed as <project_name>-data-<account_id>."
  type        = string
  default     = ""
}

variable "kinesis_shard_count" {
  description = "Number of shards for the Kinesis Data Stream."
  type        = number
  default     = 1
}

variable "kinesis_retention_hours" {
  description = "Kinesis Data Stream retention period, in hours."
  type        = number
  default     = 24
}

variable "firehose_buffer_mb" {
  description = "Firehose S3 buffer size, in MB."
  type        = number
  default     = 5
}

variable "firehose_buffer_seconds" {
  description = "Firehose S3 buffer interval, in seconds."
  type        = number
  default     = 60
}

variable "lambda_runtime" {
  description = "Python runtime for all Lambda functions."
  type        = string
  default     = "python3.12"
}

variable "producer_schedule" {
  description = "EventBridge schedule expression that triggers the producer Lambda."
  type        = string
  default     = "rate(5 minutes)"
}

variable "processor_batch_size" {
  description = "Kinesis event source mapping batch size for the processor Lambda."
  type        = number
  default     = 100
}

variable "summary_reserved_concurrency" {
  description = "Reserved concurrency for the summary Lambda (1 serializes writes to latest.json)."
  type        = number
  default     = 1
}

variable "city_location_map" {
  description = <<-EOT
    Map of city_key => OpenAQ v3 location_id (as string). Serialized into the
    producer Lambda env var CITY_LOCATION_MAP. Tokyo is a real, active station;
    the other four are TODO placeholders that MUST be replaced before deploy.
  EOT
  type        = map(string)
  default = {
    Tokyo = "1214510" # 中央区新川 (Chuo-ku, central Tokyo) — PM2.5 + NO2, active

    # TODO: replace the placeholders below with real OpenAQ v3 location IDs
    # reporting PM2.5 before deploying. See docs spec §2 "Cities & OpenAQ Location IDs".
    Singapore    = "TODO"
    London       = "TODO"
    NewYork      = "TODO"
    SanFrancisco = "TODO"
  }
}

variable "openaq_api_key" {
  description = "OpenAQ v3 API key (X-API-Key). Supplied via TF_VAR_openaq_api_key in CI."
  type        = string
  sensitive   = true
}

variable "openaq_base_url" {
  description = "Base URL for the OpenAQ v3 API."
  type        = string
  default     = "https://api.openaq.org/v3"
}

variable "pages_origin" {
  description = "GitHub Pages origin allowed by CORS (e.g. https://<username>.github.io). Empty => '*'."
  type        = string
  default     = ""
}

variable "pipeline_version" {
  description = "Pipeline version stamped onto processed records."
  type        = string
  default     = "1.0.0"
}

variable "tags" {
  description = "Tags merged onto all resources via the provider default_tags."
  type        = map(string)
  default = {
    project = "kinesis-aq"
  }
}
