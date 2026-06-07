output "cloudfront_url" {
  description = "HTTPS base URL of the CloudFront distribution."
  value       = "https://${aws_cloudfront_distribution.this.domain_name}"
}

output "distribution_id" {
  description = "CloudFront distribution ID."
  value       = aws_cloudfront_distribution.this.id
}
