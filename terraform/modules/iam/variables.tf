variable "project_name" {
  description = "Resource name prefix."
  type        = string
}

variable "account_id" {
  description = "AWS account ID (from the caller identity)."
  type        = string
}

variable "region" {
  description = "AWS region."
  type        = string
}

variable "stream_name" {
  description = "Kinesis Data Stream name (deterministic, derived from project_name)."
  type        = string
}

variable "firehose_name" {
  description = "Firehose delivery stream name (deterministic, derived from project_name)."
  type        = string
}

variable "bucket_arn" {
  description = "ARN of the data bucket."
  type        = string
}
