data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  account_id    = data.aws_caller_identity.current.account_id
  region        = data.aws_region.current.name
  bucket_name   = var.data_bucket_name != "" ? var.data_bucket_name : "${var.project_name}-data-${local.account_id}"
  stream_name   = "${var.project_name}-stream"
  firehose_name = "${var.project_name}-firehose"
}

module "s3" {
  source = "./modules/s3"

  bucket_name  = local.bucket_name
  pages_origin = var.pages_origin
}

module "iam" {
  source = "./modules/iam"

  project_name  = var.project_name
  account_id    = local.account_id
  region        = local.region
  stream_name   = local.stream_name
  firehose_name = local.firehose_name
  bucket_arn    = module.s3.bucket_arn
}

module "kinesis" {
  source = "./modules/kinesis"

  stream_name       = local.stream_name
  firehose_name     = local.firehose_name
  shard_count       = var.kinesis_shard_count
  retention_hours   = var.kinesis_retention_hours
  firehose_role_arn = module.iam.firehose_role_arn
  bucket_arn        = module.s3.bucket_arn
  buffer_mb         = var.firehose_buffer_mb
  buffer_seconds    = var.firehose_buffer_seconds
}

module "lambda" {
  source = "./modules/lambda"

  project_name      = var.project_name
  account_id        = local.account_id
  lambda_source_dir = "${path.root}/../lambdas"
  build_dir         = "${path.root}/.build"
  runtime           = var.lambda_runtime

  producer_role_arn  = module.iam.producer_role_arn
  processor_role_arn = module.iam.processor_role_arn
  summary_role_arn   = module.iam.summary_role_arn

  stream_arn    = module.kinesis.stream_arn
  stream_name   = module.kinesis.stream_name
  firehose_name = module.kinesis.firehose_name
  bucket_name   = module.s3.bucket_name
  bucket_arn    = module.s3.bucket_arn

  city_location_map            = var.city_location_map
  openaq_api_key               = var.openaq_api_key
  openaq_base_url              = var.openaq_base_url
  pipeline_version             = var.pipeline_version
  producer_schedule            = var.producer_schedule
  processor_batch_size         = var.processor_batch_size
  summary_reserved_concurrency = var.summary_reserved_concurrency
}

module "cloudfront" {
  source = "./modules/cloudfront"

  project_name                = var.project_name
  bucket_regional_domain_name = module.s3.bucket_regional_domain_name
  pages_origin                = var.pages_origin
}
