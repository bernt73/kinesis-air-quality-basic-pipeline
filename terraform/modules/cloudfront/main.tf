locals {
  origin_id = "s3-data-origin"
}

# CORS headers so the GitHub Pages dashboard can fetch the feed cross-origin.
resource "aws_cloudfront_response_headers_policy" "cors" {
  name = "${var.project_name}-cors"

  cors_config {
    access_control_allow_credentials = false
    origin_override                  = true

    access_control_allow_headers {
      items = ["*"]
    }
    access_control_allow_methods {
      items = ["GET", "HEAD"]
    }
    access_control_allow_origins {
      items = var.pages_origin != "" ? [var.pages_origin] : ["*"]
    }
  }
}

# checkov:skip=CKV_AWS_68: WAF omitted — portfolio scope, public read-only static feed
# checkov:skip=CKV_AWS_86: access logging omitted — portfolio scope
# checkov:skip=CKV2_AWS_47: WAF/Log4j managed rules not applicable to a static JSON feed
# checkov:skip=CKV2_AWS_32: response headers policy IS attached to both behaviors
resource "aws_cloudfront_distribution" "this" {
  enabled = true
  comment = "${var.project_name} air-quality dashboard feed"

  # The S3 bucket serves public/* publicly, so we use it as an HTTPS REST origin
  # (no OAC needed for anonymous reads of the public prefix).
  origin {
    domain_name = var.bucket_regional_domain_name
    origin_id   = local.origin_id

    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "https-only"
      origin_ssl_protocols   = ["TLSv1.2"]
    }
  }

  default_cache_behavior {
    target_origin_id           = local.origin_id
    viewer_protocol_policy     = "redirect-to-https"
    allowed_methods            = ["GET", "HEAD"]
    cached_methods             = ["GET", "HEAD"]
    response_headers_policy_id = aws_cloudfront_response_headers_policy.cors.id

    min_ttl     = 0
    default_ttl = var.default_ttl_seconds
    max_ttl     = 86400

    forwarded_values {
      query_string = false
      cookies {
        forward = "none"
      }
    }
  }

  ordered_cache_behavior {
    path_pattern               = var.public_feed_path
    target_origin_id           = local.origin_id
    viewer_protocol_policy     = "redirect-to-https"
    allowed_methods            = ["GET", "HEAD"]
    cached_methods             = ["GET", "HEAD"]
    response_headers_policy_id = aws_cloudfront_response_headers_policy.cors.id

    min_ttl     = 0
    default_ttl = var.feed_ttl_seconds
    max_ttl     = var.feed_ttl_seconds

    forwarded_values {
      query_string = false
      cookies {
        forward = "none"
      }
    }
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }
}
