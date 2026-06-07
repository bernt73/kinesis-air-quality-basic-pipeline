output "cloudfront_url" {
  description = "Base URL of the CloudFront distribution serving the dashboard feed."
  value       = module.cloudfront.cloudfront_url
}

output "dashboard_feed_url" {
  description = "Full URL of the public dashboard feed (what the frontend polls)."
  value       = "${module.cloudfront.cloudfront_url}/public/latest.json"
}

output "data_bucket_name" {
  description = "Name of the data/feed S3 bucket."
  value       = module.s3.bucket_name
}

output "kinesis_stream_name" {
  description = "Name of the Kinesis Data Stream."
  value       = module.kinesis.stream_name
}

output "firehose_name" {
  description = "Name of the Firehose delivery stream."
  value       = module.kinesis.firehose_name
}
