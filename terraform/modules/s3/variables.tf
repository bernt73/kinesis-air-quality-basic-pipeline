variable "bucket_name" {
  description = "Globally-unique name for the data/feed bucket."
  type        = string
}

variable "pages_origin" {
  description = "Allowed CORS origin (GitHub Pages). Empty string => '*'."
  type        = string
  default     = ""
}

variable "ia_transition_days" {
  description = "Days after which air-quality/* objects transition to STANDARD_IA."
  type        = number
  default     = 30
}
