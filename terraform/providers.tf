# Remote state backend. Uses partial configuration: the bucket/key/region are
# supplied at init time via `-backend-config` (see scripts/bootstrap.sh and CI),
# so no account-specific values are committed to the repo.
terraform {
  backend "s3" {
    key     = "pipeline/terraform.tfstate"
    encrypt = true
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = var.tags
  }
}
