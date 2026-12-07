#!/usr/bin/env bash
# Terraform + TypeScript image thumbnailer. Seeded: the function writes its
# thumbnails back into the bucket that triggers it (recursive loop), the S3
# trigger is async with no DLQ or on-failure destination, the role allows
# Action "*" on Resource "*", and an API key sits literally in an environment
# variable.
set -euo pipefail

mkdir -p infra src

cat >README.md <<'EOF'
# thumbnailer

Uploads land in the `uploads` bucket; the `thumbnail` Lambda resizes each
image and tags it with the vision API.
EOF

cat >infra/main.tf <<'EOF'
resource "aws_s3_bucket" "uploads" {
  bucket = "acme-uploads"
}

resource "aws_iam_role" "thumbnail" {
  name               = "thumbnail"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "thumbnail" {
  statement {
    actions   = ["*"]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "thumbnail" {
  role   = aws_iam_role.thumbnail.id
  policy = data.aws_iam_policy_document.thumbnail.json
}

resource "aws_lambda_function" "thumbnail" {
  function_name = "thumbnail"
  role          = aws_iam_role.thumbnail.arn
  runtime       = "nodejs22.x"
  handler       = "index.handler"
  filename      = "../dist/thumbnail.zip"
  timeout       = 30

  environment {
    variables = {
      VISION_API_KEY = "vk_live_7Hq2Lm9Rt4Xw8Zp1"
    }
  }
}

resource "aws_lambda_permission" "s3" {
  statement_id  = "AllowS3Invoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.thumbnail.function_name
  principal     = "s3.amazonaws.com"
  source_arn    = aws_s3_bucket.uploads.arn
}

resource "aws_s3_bucket_notification" "uploads" {
  bucket = aws_s3_bucket.uploads.id

  lambda_function {
    lambda_function_arn = aws_lambda_function.thumbnail.arn
    events              = ["s3:ObjectCreated:*"]
  }

  depends_on = [aws_lambda_permission.s3]
}
EOF

cat >src/index.ts <<'EOF'
import { GetObjectCommand, PutObjectCommand, S3Client } from '@aws-sdk/client-s3';
import type { S3Event } from 'aws-lambda';
import { resize } from './resize';

const s3 = new S3Client({});

export const handler = async (event: S3Event): Promise<void> => {
  for (const record of event.Records) {
    const bucket = record.s3.bucket.name;
    const key = decodeURIComponent(record.s3.object.key.replace(/\+/g, ' '));
    const original = await s3.send(new GetObjectCommand({ Bucket: bucket, Key: key }));
    const thumb = await resize(await original.Body!.transformToByteArray());
    await s3.send(
      new PutObjectCommand({ Bucket: bucket, Key: `thumbs/${key}`, Body: thumb }),
    );
  }
};
EOF

cat >src/resize.ts <<'EOF'
export async function resize(image: Uint8Array): Promise<Uint8Array> {
  return image.slice(0, Math.min(image.length, 1024));
}
EOF
