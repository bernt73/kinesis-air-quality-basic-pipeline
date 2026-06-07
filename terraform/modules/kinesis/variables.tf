variable "stream_name" {
  description = "Name of the Kinesis Data Stream."
  type        = string
}

variable "firehose_name" {
  description = "Name of the Firehose delivery stream."
  type        = string
}

variable "shard_count" {
  description = "Number of shards."
  type        = number
  default     = 1
}

variable "retention_hours" {
  description = "Stream retention period, in hours."
  type        = number
  default     = 24
}

variable "firehose_role_arn" {
  description = "ARN of the Firehose delivery role."
  type        = string
}

variable "bucket_arn" {
  description = "ARN of the destination S3 bucket."
  type        = string
}

variable "buffer_mb" {
  description = "Requested Firehose buffer size in MB. Dynamic partitioning enforces a 64 MB floor."
  type        = number
  default     = 5
}

variable "buffer_seconds" {
  description = "Firehose buffer interval in seconds."
  type        = number
  default     = 60
}
