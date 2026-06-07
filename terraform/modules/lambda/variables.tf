variable "project_name" {
  description = "Resource name prefix."
  type        = string
}

variable "account_id" {
  description = "AWS account ID, used to scope the S3 invoke permission (confused-deputy hardening)."
  type        = string
}

variable "lambda_source_dir" {
  description = "Absolute/relative path to the lambdas/ directory containing producer/processor/summary."
  type        = string
}

variable "build_dir" {
  description = "Directory where Lambda zip artifacts are written."
  type        = string
}

variable "runtime" {
  description = "Python runtime."
  type        = string
  default     = "python3.12"
}

variable "producer_role_arn" {
  type = string
}

variable "processor_role_arn" {
  type = string
}

variable "summary_role_arn" {
  type = string
}

variable "stream_arn" {
  type = string
}

variable "stream_name" {
  type = string
}

variable "firehose_name" {
  type = string
}

variable "bucket_name" {
  type = string
}

variable "bucket_arn" {
  type = string
}

variable "city_location_map" {
  type = map(string)
}

variable "openaq_api_key" {
  type      = string
  sensitive = true
}

variable "openaq_base_url" {
  type = string
}

variable "pipeline_version" {
  type = string
}

variable "producer_schedule" {
  type = string
}

variable "processor_batch_size" {
  type = number
}

variable "summary_reserved_concurrency" {
  type = number
}

variable "public_feed_key" {
  description = "S3 key for the public dashboard feed."
  type        = string
  default     = "public/latest.json"
}

variable "raw_prefix" {
  description = "S3 prefix where raw records land."
  type        = string
  default     = "air-quality/"
}
