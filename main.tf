terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

provider "aws" {
  region = "ap-southeast-2"
}

variable "regno" {
  type    = string
  default = "2462504"
}

variable "force_destroy" {
  type    = bool
  default = false
}

resource "aws_s3_bucket" "attendance" {
  for_each = toset(["in", "out"])

  bucket        = "attendance-${each.key}-${var.regno}"
  force_destroy = var.force_destroy
}

resource "aws_s3_bucket_public_access_block" "private" {
  for_each = aws_s3_bucket.attendance

  bucket                  = each.value.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets  = true
}

resource "aws_s3_bucket_versioning" "output" {
  bucket = aws_s3_bucket.attendance["out"].id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "input" {
  bucket = aws_s3_bucket.attendance["in"].id

  rule {
    id     = "delete-after-7-days"
    status = "Enabled"

    filter {}

    expiration {
      days = 7
    }
  }
}

output "aws_buckets" {
  value = {
    for direction, bucket in aws_s3_bucket.attendance :
    direction => bucket.id
  }
}