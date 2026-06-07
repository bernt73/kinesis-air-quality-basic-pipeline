variable "project_name" {
  description = "Resource name prefix."
  type        = string
}

variable "bucket_regional_domain_name" {
  description = "Regional domain name of the origin S3 bucket."
  type        = string
}

variable "pages_origin" {
  description = "Allowed CORS origin (GitHub Pages). Empty string => '*'."
  type        = string
  default     = ""
}

variable "public_feed_path" {
  description = "Path pattern for the frequently-updated dashboard feed."
  type        = string
  default     = "/public/latest.json"
}

variable "feed_ttl_seconds" {
  description = "Cache TTL for the dashboard feed."
  type        = number
  default     = 60
}

variable "default_ttl_seconds" {
  description = "Cache TTL for all other paths."
  type        = number
  default     = 3600
}
