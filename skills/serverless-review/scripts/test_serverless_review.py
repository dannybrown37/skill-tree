"""Rule tests for the serverless-review checker."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from serverless_review_cli import (
    EXIT_FINDINGS,
    EXIT_OK,
    EXIT_UNUSABLE,
    PILLAR_URLS,
    RULES,
    main,
    scan_paths,
    scan_text,
)

if TYPE_CHECKING:
    from pathlib import Path

# Assembled from pieces so this repo's own secret scanner skips the fixtures.
FAKE_SECRET = 'hunter2' + 'Xy9Qp4'


def rules_hit(filename: str, text: str) -> set[str]:
    return {finding.rule for finding in scan_text(filename, text)}


def lines_hit(filename: str, text: str, rule: str) -> list[int]:
    return [f.line for f in scan_text(filename, text) if f.rule == rule]


# -- client created inside the handler ------------------------------------

PY_CLIENT_IN_HANDLER = """\
import boto3


def handler(event, context):
    s3 = boto3.client("s3")
    return s3.list_buckets()
"""

PY_CLIENT_AT_MODULE = """\
import boto3

S3 = boto3.client("s3")


def handler(event, context):
    return S3.list_buckets()
"""

PY_CLIENT_IN_HELPER = """\
import boto3


def make_client():
    return boto3.client("s3")


def handler(event, context):
    return make_client()
"""

TS_CLIENT_IN_HANDLER = """\
import { DynamoDBClient } from '@aws-sdk/client-dynamodb';

export const handler = async (event: unknown) => {
  const client = new DynamoDBClient({});
  return client.config;
};
"""

TS_CLIENT_AT_MODULE = """\
import { DynamoDBClient } from '@aws-sdk/client-dynamodb';

const client = new DynamoDBClient({});

export const handler = async (event: unknown) => {
  return client.config;
};
"""

TS_FUNCTION_HANDLER_DOC_CLIENT = """\
export async function handler(event, context) {
  const doc = DynamoDBDocumentClient.from(new DynamoDBClient({}));
  return doc;
}
"""


@pytest.mark.parametrize(
    ('filename', 'text', 'expected_lines'),
    [
        ('app.py', PY_CLIENT_IN_HANDLER, [5]),
        ('app.py', PY_CLIENT_AT_MODULE, []),
        ('app.py', PY_CLIENT_IN_HELPER, []),
        ('index.ts', TS_CLIENT_IN_HANDLER, [4]),
        ('index.ts', TS_CLIENT_AT_MODULE, []),
        ('index.mjs', TS_FUNCTION_HANDLER_DOC_CLIENT, [2]),
    ],
)
def test_client_in_handler(
    filename: str,
    text: str,
    expected_lines: list[int],
) -> None:
    assert lines_hit(filename, text, 'CLIENT-IN-HANDLER') == expected_lines


# -- print / console.log instead of a structured logger -------------------


@pytest.mark.parametrize(
    ('filename', 'text', 'expected_lines'),
    [
        (
            'app.py',
            (
                'def handler(event, context):\n'
                '    print("got", event)\n'
                '    print("done")\n'
            ),
            [2],
        ),
        (
            'index.ts',
            (
                'export const handler = async (event) => {\n'
                '  console.log(event);\n'
                '};\n'
            ),
            [2],
        ),
        (
            'app.py',
            (
                'from aws_lambda_powertools import Logger\n'
                'logger = Logger()\n'
                'def handler(event, context):\n'
                '    logger.info("got event")\n'
            ),
            [],
        ),
        # Not a handler file: a CLI script may print.
        ('tool.py', 'def main():\n    print("hi")\n', []),
    ],
)
def test_print_logging(
    filename: str,
    text: str,
    expected_lines: list[int],
) -> None:
    assert lines_hit(filename, text, 'PRINT-LOGGING') == expected_lines


def test_print_logging_reports_the_count_once() -> None:
    text = 'def handler(event, context):\n    print(1)\n    print(2)\n'

    [finding] = [
        f for f in scan_text('app.py', text) if f.rule == 'PRINT-LOGGING'
    ]

    assert '2 ' in finding.message


# -- S3 recursion in code ---------------------------------------------------

PY_S3_SAME_BUCKET = """\
import boto3

S3 = boto3.client("s3")


def handler(event, context):
    record = event["Records"][0]
    bucket = record["s3"]["bucket"]["name"]
    key = record["s3"]["object"]["key"]
    S3.put_object(Bucket=bucket, Key=f"thumbs/{key}", Body=b"")
"""

PY_S3_OTHER_BUCKET = """\
import os

import boto3

S3 = boto3.client("s3")


def handler(event, context):
    bucket = event["Records"][0]["s3"]["bucket"]["name"]
    S3.put_object(Bucket=os.environ["OUT_BUCKET"], Key="x", Body=b"")
"""

TS_S3_SAME_BUCKET = """\
const s3 = new S3Client({});

export const handler = async (event: S3Event) => {
  for (const record of event.Records) {
    const bucket = record.s3.bucket.name;
    await s3.send(
      new PutObjectCommand({ Bucket: bucket, Key: 'out/x', Body: '' }),
    );
  }
};
"""


@pytest.mark.parametrize(
    ('filename', 'text', 'expected_lines'),
    [
        ('app.py', PY_S3_SAME_BUCKET, [10]),
        ('app.py', PY_S3_OTHER_BUCKET, []),
        ('index.ts', TS_S3_SAME_BUCKET, [7]),
    ],
)
def test_s3_recursion_in_code(
    filename: str,
    text: str,
    expected_lines: list[int],
) -> None:
    assert lines_hit(filename, text, 'S3-RECURSION') == expected_lines


# -- SAM / CloudFormation ---------------------------------------------------

SAM_SQS = """\
AWSTemplateFormatVersion: '2010-09-09'
Transform: AWS::Serverless-2016-10-31
Globals:
  Function:
    Timeout: {timeout}
Resources:
  Jobs:
    Type: AWS::SQS::Queue
    Properties:
      VisibilityTimeout: {visibility}
{redrive}
  Worker:
    Type: AWS::Serverless::Function
    Properties:
      Handler: app.handler
      Runtime: python3.12
      Events:
        FromQueue:
          Type: SQS
          Properties:
            Queue: !GetAtt Jobs.Arn
{response_types}
"""

REDRIVE = """\
      RedrivePolicy:
        deadLetterTargetArn: !GetAtt JobsDlq.Arn
        maxReceiveCount: 5"""
PARTIAL = """\
            FunctionResponseTypes:
              - ReportBatchItemFailures"""


def sam_sqs(
    *,
    timeout: int = 30,
    visibility: int = 180,
    redrive: bool = True,
    partial: bool = True,
) -> str:
    return SAM_SQS.format(
        timeout=timeout,
        visibility=visibility,
        redrive=REDRIVE if redrive else '',
        response_types=PARTIAL if partial else '',
    )


@pytest.mark.parametrize(
    ('template', 'present', 'absent'),
    [
        (sam_sqs(), set(), {'ESM-NO-PARTIAL-BATCH', 'TIMEOUT-GE-VISIBILITY'}),
        (sam_sqs(partial=False), {'ESM-NO-PARTIAL-BATCH'}, set()),
        (sam_sqs(timeout=60, visibility=60), {'TIMEOUT-GE-VISIBILITY'}, set()),
        (
            sam_sqs(timeout=60, visibility=120),
            {'VISIBILITY-UNDER-6X'},
            {'TIMEOUT-GE-VISIBILITY'},
        ),
        (sam_sqs(redrive=False), {'SQS-NO-DLQ'}, set()),
        (
            sam_sqs(),
            set(),
            {'SQS-NO-DLQ', 'VISIBILITY-UNDER-6X'},
        ),
    ],
)
def test_sam_sqs_mapping(
    template: str,
    present: set[str],
    absent: set[str],
) -> None:
    hits = rules_hit('template.yaml', template)

    assert present <= hits
    assert not (absent & hits)


def test_sam_default_visibility_is_30_seconds() -> None:
    template = sam_sqs(timeout=30).replace(
        '      VisibilityTimeout: 180\n',
        '',
    )

    assert 'TIMEOUT-GE-VISIBILITY' in rules_hit('template.yaml', template)


SAM_KINESIS = """\
Transform: AWS::Serverless-2016-10-31
Resources:
  Reader:
    Type: AWS::Serverless::Function
    Properties:
      Handler: app.handler
      Events:
        Stream:
          Type: Kinesis
          Properties:
            Stream: !GetAtt Clicks.Arn
            StartingPosition: LATEST
{extra}
"""

KINESIS_SAFE = """\
            FunctionResponseTypes: [ReportBatchItemFailures]
            BisectBatchOnFunctionError: true
            MaximumRetryAttempts: 3
            DestinationConfig:
              OnFailure:
                Destination: !GetAtt StreamDlq.Arn"""


@pytest.mark.parametrize(
    ('extra', 'present'),
    [
        ('', {'ESM-NO-PARTIAL-BATCH', 'STREAM-NO-FAILURE-DEST'}),
        (KINESIS_SAFE, set()),
    ],
)
def test_sam_kinesis_mapping(extra: str, present: set[str]) -> None:
    hits = rules_hit('template.yaml', SAM_KINESIS.format(extra=extra))

    assert hits & {'ESM-NO-PARTIAL-BATCH', 'STREAM-NO-FAILURE-DEST'} == present


SAM_S3_ASYNC = """\
Transform: AWS::Serverless-2016-10-31
Resources:
  Uploads:
    Type: AWS::S3::Bucket
  Thumbnailer:
    Type: AWS::Serverless::Function
    Properties:
      Handler: app.handler
{dlq}
      Policies:
        - S3CrudPolicy:
            BucketName: !Ref {write_bucket}
      Events:
        Upload:
          Type: S3
          Properties:
            Bucket: !Ref Uploads
            Events: s3:ObjectCreated:*
{filter}
"""

S3_DLQ = """\
      EventInvokeConfig:
        DestinationConfig:
          OnFailure:
            Type: SQS
            Destination: !GetAtt Failed.Arn"""
S3_FILTER = """\
            Filter:
              S3Key:
                Rules:
                  - Name: prefix
                    Value: uploads/"""


def sam_s3(
    *,
    dlq: bool = False,
    write_bucket: str = 'Uploads',
    filtered: bool = False,
) -> str:
    return SAM_S3_ASYNC.format(
        dlq=S3_DLQ if dlq else '',
        write_bucket=write_bucket,
        filter=S3_FILTER if filtered else '',
    )


def test_sam_async_trigger_without_failure_destination() -> None:
    assert 'ASYNC-NO-FAILURE-DEST' in rules_hit('template.yaml', sam_s3())
    assert 'ASYNC-NO-FAILURE-DEST' not in rules_hit(
        'template.yaml',
        sam_s3(dlq=True),
    )


def test_sam_globals_dead_letter_queue_covers_every_function() -> None:
    template = sam_s3().replace(
        'Resources:',
        'Globals:\n  Function:\n    DeadLetterQueue:\n      Type: SQS\n'
        '      TargetArn: !GetAtt Dlq.Arn\nResources:',
    )

    assert 'ASYNC-NO-FAILURE-DEST' not in rules_hit('template.yaml', template)


@pytest.mark.parametrize(
    ('template', 'severity'),
    [
        (sam_s3(), 'high'),
        (sam_s3(filtered=True), 'medium'),
        (sam_s3(write_bucket='Thumbs'), None),
    ],
)
def test_sam_s3_recursion(template: str, severity: str | None) -> None:
    found = [
        f
        for f in scan_text('template.yaml', template)
        if f.rule == 'S3-RECURSION'
    ]

    assert [f.severity for f in found] == ([severity] if severity else [])


CFN_ESM = """\
AWSTemplateFormatVersion: '2010-09-09'
Resources:
  Jobs:
    Type: AWS::SQS::Queue
    Properties:
      VisibilityTimeout: 30
  Fn:
    Type: AWS::Lambda::Function
    Properties:
      Timeout: 30
      Role: !GetAtt FnRole.Arn
  Mapping:
    Type: AWS::Lambda::EventSourceMapping
    Properties:
      EventSourceArn: !GetAtt Jobs.Arn
      FunctionName: !Ref Fn
"""


def test_cfn_event_source_mapping_resource() -> None:
    hits = rules_hit('stack.yaml', CFN_ESM)

    assert {
        'ESM-NO-PARTIAL-BATCH',
        'TIMEOUT-GE-VISIBILITY',
        'SQS-NO-DLQ',
    } <= hits


CFN_JSON = """\
{
  "AWSTemplateFormatVersion": "2010-09-09",
  "Resources": {
    "Jobs": {
      "Type": "AWS::SQS::Queue",
      "Properties": { "VisibilityTimeout": 10 }
    },
    "Fn": {
      "Type": "AWS::Lambda::Function",
      "Properties": { "Timeout": 30 }
    },
    "Mapping": {
      "Type": "AWS::Lambda::EventSourceMapping",
      "Properties": {
        "EventSourceArn": { "Fn::GetAtt": ["Jobs", "Arn"] },
        "FunctionName": { "Ref": "Fn" }
      }
    }
  }
}
"""


def test_cfn_json_template() -> None:
    hits = rules_hit('stack.template.json', CFN_JSON)

    assert {'ESM-NO-PARTIAL-BATCH', 'TIMEOUT-GE-VISIBILITY'} <= hits


def test_shared_execution_role() -> None:
    template = CFN_ESM + (
        '  Other:\n'
        '    Type: AWS::Lambda::Function\n'
        '    Properties:\n'
        '      Role: !GetAtt FnRole.Arn\n'
    )

    assert 'IAM-SHARED-ROLE' in rules_hit('stack.yaml', template)
    assert 'IAM-SHARED-ROLE' not in rules_hit('stack.yaml', CFN_ESM)


# -- IAM wildcards (all IaC flavours) ---------------------------------------


@pytest.mark.parametrize(
    ('filename', 'text', 'rule'),
    [
        (
            'template.yaml',
            "Resources:\n  P:\n    Action: '*'\n",
            'IAM-WILDCARD-ACTION',
        ),
        (
            'template.yaml',
            'Resources:\n  P:\n    Action:\n      - "*"\n',
            'IAM-WILDCARD-ACTION',
        ),
        (
            'template.yaml',
            "Resources:\n  P:\n    Action: 'dynamodb:*'\n",
            'IAM-SERVICE-WILDCARD',
        ),
        (
            'template.yaml',
            "Resources:\n  P:\n    Resource: '*'\n",
            'IAM-WILDCARD-RESOURCE',
        ),
        ('main.tf', 'actions = ["*"]\n', 'IAM-WILDCARD-ACTION'),
        ('main.tf', 'resources = ["*"]\n', 'IAM-WILDCARD-RESOURCE'),
        ('main.tf', 'Action = "s3:*"\n', 'IAM-SERVICE-WILDCARD'),
        (
            'stack.ts',
            (
                "import * as cdk from 'aws-cdk-lib';\n"
                'new iam.PolicyStatement({\n'
                "  actions: ['*'], resources: ['*'] });\n"
            ),
            'IAM-WILDCARD-ACTION',
        ),
        (
            'stack.py',
            (
                'import aws_cdk\n'
                'iam.PolicyStatement(\n'
                '    actions=["sqs:*"], resources=[q.queue_arn])\n'
            ),
            'IAM-SERVICE-WILDCARD',
        ),
        (
            'template.yaml',
            (
                'Resources:\n  F:\n    Policies:\n'
                '      - AmazonDynamoDBFullAccess\n'
            ),
            'IAM-FULL-ACCESS',
        ),
        (
            'stack.ts',
            (
                "import * as cdk from 'aws-cdk-lib';\n"
                'table.grantFullAccess(fn);\n'
            ),
            'IAM-FULL-ACCESS',
        ),
    ],
)
def test_iam_rules(filename: str, text: str, rule: str) -> None:
    assert rule in rules_hit(filename, text)


@pytest.mark.parametrize(
    ('filename', 'text'),
    [
        (
            'template.yaml',
            "Resources:\n  P:\n    Action: 'dynamodb:GetItem'\n",
        ),
        ('main.tf', 'actions = ["sqs:ReceiveMessage"]\n'),
        # Plain app code is not IaC.
        ('app.py', 'ACTIONS = ["*"]\n'),
    ],
)
def test_iam_rules_quiet(filename: str, text: str) -> None:
    assert not {r for r in rules_hit(filename, text) if r.startswith('IAM')}


# -- secrets in environment variables ----------------------------------------


@pytest.mark.parametrize(
    ('filename', 'text', 'rule'),
    [
        (
            'template.yaml',
            (
                'Resources:\n  F:\n    Properties:\n      Environment:\n'
                f'        Variables:\n          DB_PASSWORD: {FAKE_SECRET}\n'
            ),
            'SECRET-ENV-LITERAL',
        ),
        (
            'template.yaml',
            (
                'Resources:\n  F:\n    Properties:\n      Environment:\n'
                '        Variables:\n'
                '          API_KEY:'
                " '{{resolve:secretsmanager:prod/api:SecretString}}'\n"
            ),
            'SECRET-ENV-PLAINTEXT',
        ),
        (
            'main.tf',
            (
                'resource "aws_lambda_function" "f" {\n  environment {\n'
                '    variables = {\n'
                f'      STRIPE_SECRET = "{FAKE_SECRET}"\n    }}\n'
                '  }\n}\n'
            ),
            'SECRET-ENV-LITERAL',
        ),
        (
            'main.tf',
            (
                'resource "aws_lambda_function" "f" {\n  environment {\n'
                '    variables = {\n'
                '      DB_PASSWORD = var.db_password\n    }\n'
                '  }\n}\n'
            ),
            'SECRET-ENV-PLAINTEXT',
        ),
        (
            'stack.ts',
            (
                "import * as cdk from 'aws-cdk-lib';\n"
                'new lambda.Function(this, "F", {\n  environment: {\n'
                '    API_TOKEN: secret.secretValue.unsafeUnwrap(),\n'
                '  },\n});\n'
            ),
            'SECRET-ENV-PLAINTEXT',
        ),
    ],
)
def test_secret_env(filename: str, text: str, rule: str) -> None:
    assert rule in rules_hit(filename, text)


@pytest.mark.parametrize(
    ('filename', 'text'),
    [
        (
            'template.yaml',
            (
                'Resources:\n  F:\n    Properties:\n      Environment:\n'
                '        Variables:\n          DB_SECRET_ARN: !Ref DbSecret\n'
                '          TABLE_NAME: !Ref Table\n'
            ),
        ),
        (
            'main.tf',
            (
                'resource "aws_lambda_function" "f" {\n  environment {\n'
                '    variables = {\n'
                '      API_KEY_PARAM = "/prod/api-key"\n    }\n  }\n}\n'
            ),
        ),
    ],
)
def test_secret_env_quiet(filename: str, text: str) -> None:
    assert not {r for r in rules_hit(filename, text) if r.startswith('SECRET')}


def test_secret_value_is_masked() -> None:
    template = (
        'Resources:\n  F:\n    Properties:\n      Environment:\n'
        f'        Variables:\n          DB_PASSWORD: "{FAKE_SECRET}"\n'
    )

    [finding] = scan_text('template.yaml', template)

    assert FAKE_SECRET not in finding.snippet


# -- Terraform ----------------------------------------------------------------

TF_SQS = """\
resource "aws_sqs_queue" "jobs" {{
  name                       = "jobs"
  visibility_timeout_seconds = {visibility}
{redrive}}}

resource "aws_lambda_function" "worker" {{
  function_name = "worker"
  role          = aws_iam_role.worker.arn
  timeout       = {timeout}
}}

resource "aws_lambda_event_source_mapping" "jobs" {{
  event_source_arn = aws_sqs_queue.jobs.arn
  function_name    = aws_lambda_function.worker.arn
{partial}}}
"""


def tf_sqs(
    *,
    timeout: int = 30,
    visibility: int = 180,
    redrive: bool = True,
    partial: bool = True,
) -> str:
    return TF_SQS.format(
        timeout=timeout,
        visibility=visibility,
        redrive='  redrive_policy = jsonencode({ maxReceiveCount = 5 })\n'
        if redrive
        else '',
        partial='  function_response_types = ["ReportBatchItemFailures"]\n'
        if partial
        else '',
    )


@pytest.mark.parametrize(
    ('text', 'present', 'absent'),
    [
        (
            tf_sqs(),
            set(),
            {'ESM-NO-PARTIAL-BATCH', 'TIMEOUT-GE-VISIBILITY', 'SQS-NO-DLQ'},
        ),
        (tf_sqs(partial=False), {'ESM-NO-PARTIAL-BATCH'}, set()),
        (
            tf_sqs(timeout=900, visibility=300),
            {'TIMEOUT-GE-VISIBILITY'},
            set(),
        ),
        (tf_sqs(redrive=False), {'SQS-NO-DLQ'}, set()),
    ],
)
def test_terraform_sqs_mapping(
    text: str,
    present: set[str],
    absent: set[str],
) -> None:
    hits = rules_hit('main.tf', text)

    assert present <= hits
    assert not (absent & hits)


def test_terraform_redrive_policy_resource_counts_as_dlq() -> None:
    text = tf_sqs(redrive=False) + (
        '\nresource "aws_sqs_queue_redrive_policy" "jobs" {\n'
        '  queue_url = aws_sqs_queue.jobs.id\n}\n'
    )

    assert 'SQS-NO-DLQ' not in rules_hit('main.tf', text)


def test_terraform_resources_split_across_files(tmp_path: Path) -> None:
    text = tf_sqs(timeout=60, visibility=30)
    queue, function, mapping = text.split('\n\n')
    (tmp_path / 'sqs.tf').write_text(queue + '\n')
    (tmp_path / 'lambda.tf').write_text(function + '\n')
    (tmp_path / 'esm.tf').write_text(mapping)

    report = scan_paths([tmp_path])

    [finding] = [
        f for f in report.findings if f.rule == 'TIMEOUT-GE-VISIBILITY'
    ]
    assert finding.path.endswith('sqs.tf')


TF_S3 = """\
resource "aws_s3_bucket" "uploads" {
  bucket = "uploads"
}

resource "aws_lambda_function" "thumb" {
  function_name = "thumb"
%(dlq)s}

resource "aws_lambda_permission" "s3" {
  function_name = aws_lambda_function.thumb.function_name
  principal     = "s3.amazonaws.com"
}

resource "aws_s3_bucket_notification" "uploads" {
  bucket = aws_s3_bucket.uploads.id
  lambda_function {
    lambda_function_arn = aws_lambda_function.thumb.arn
    events              = ["s3:ObjectCreated:*"]
  }
}

data "aws_iam_policy_document" "thumb" {
  statement {
    actions   = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.%(write)s.arn}/*"]
  }
}
"""


@pytest.mark.parametrize(
    ('dlq', 'write', 'present', 'absent'),
    [
        ('', 'uploads', {'S3-RECURSION', 'ASYNC-NO-FAILURE-DEST'}, set()),
        (
            (
                '  dead_letter_config {\n'
                '    target_arn = aws_sqs_queue.dlq.arn\n  }\n'
            ),
            'thumbs',
            set(),
            {'S3-RECURSION', 'ASYNC-NO-FAILURE-DEST'},
        ),
    ],
)
def test_terraform_s3_trigger(
    dlq: str,
    write: str,
    present: set[str],
    absent: set[str],
) -> None:
    hits = rules_hit('main.tf', TF_S3 % {'dlq': dlq, 'write': write})

    assert present <= hits
    assert not (absent & hits)


def test_terraform_event_invoke_config_counts_as_failure_destination() -> None:
    text = TF_S3 % {'dlq': '', 'write': 'thumbs'} + (
        'resource "aws_lambda_function_event_invoke_config" "thumb" {\n'
        '  function_name = aws_lambda_function.thumb.function_name\n'
        '  destination_config {\n    on_failure {\n'
        '      destination = aws_sqs_queue.failed.arn\n    }\n  }\n}\n'
    )

    assert 'ASYNC-NO-FAILURE-DEST' not in rules_hit('main.tf', text)


# -- CDK ----------------------------------------------------------------------

CDK_TS = """\
import { Duration, Stack } from 'aws-cdk-lib';
import { SqsEventSource } from 'aws-cdk-lib/aws-lambda-event-sources';

export class Jobs extends Stack {
  constructor(scope, id) {
    super(scope, id);
    const queue = new sqs.Queue(this, 'Jobs', {
      visibilityTimeout: Duration.seconds(%(visibility)s),
%(dlq)s    });
    const worker = new lambda.Function(this, 'Worker', {
      runtime: lambda.Runtime.NODEJS_22_X,
      timeout: Duration.minutes(%(timeout)s),
    });
    worker.addEventSource(new SqsEventSource(queue, {
      batchSize: 10,
%(partial)s    }));
  }
}
"""


def cdk_ts(
    *,
    visibility: int = 600,
    timeout: int = 1,
    dlq: bool = True,
    partial: bool = True,
) -> str:
    return CDK_TS % {
        'visibility': visibility,
        'timeout': timeout,
        'dlq': '      deadLetterQueue: { queue: dlq, maxReceiveCount: 5 },\n'
        if dlq
        else '',
        'partial': '      reportBatchItemFailures: true,\n' if partial else '',
    }


@pytest.mark.parametrize(
    ('text', 'present', 'absent'),
    [
        (
            cdk_ts(),
            set(),
            {'ESM-NO-PARTIAL-BATCH', 'TIMEOUT-GE-VISIBILITY', 'SQS-NO-DLQ'},
        ),
        (cdk_ts(partial=False), {'ESM-NO-PARTIAL-BATCH'}, set()),
        (cdk_ts(visibility=60), {'TIMEOUT-GE-VISIBILITY'}, set()),
        (cdk_ts(dlq=False), {'SQS-NO-DLQ'}, set()),
    ],
)
def test_cdk_ts_sqs_mapping(
    text: str,
    present: set[str],
    absent: set[str],
) -> None:
    hits = rules_hit('stack.ts', text)

    assert present <= hits
    assert not (absent & hits)


CDK_PY = """\
from aws_cdk import Duration, Stack
from aws_cdk import aws_lambda_event_sources as sources


class Jobs(Stack):
    def __init__(self, scope, id):
        super().__init__(scope, id)
        queue = sqs.Queue(
            self, "Jobs", visibility_timeout=Duration.seconds(30)
        )
        worker = _lambda.Function(
            self,
            "Worker",
            timeout=Duration.seconds(45),
        )
        worker.add_event_source(sources.SqsEventSource(queue))
"""


def test_cdk_python_sqs_mapping() -> None:
    hits = rules_hit('stack.py', CDK_PY)

    assert {
        'ESM-NO-PARTIAL-BATCH',
        'TIMEOUT-GE-VISIBILITY',
        'SQS-NO-DLQ',
    } <= hits


CDK_S3 = """\
import * as cdk from 'aws-cdk-lib';

const uploads = new s3.Bucket(this, 'Uploads');
const thumb = new lambda.Function(this, 'Thumb', {
  runtime: lambda.Runtime.NODEJS_22_X,
%(dlq)s});
uploads.addEventNotification(
  s3.EventType.OBJECT_CREATED,
  new s3n.LambdaDestination(thumb),
);
uploads.%(grant)s(thumb);
"""


@pytest.mark.parametrize(
    ('dlq', 'grant', 'present', 'absent'),
    [
        (
            '',
            'grantReadWrite',
            {'S3-RECURSION', 'ASYNC-NO-FAILURE-DEST'},
            set(),
        ),
        (
            '  onFailure: new SqsDestination(failed),\n',
            'grantRead',
            set(),
            {'S3-RECURSION', 'ASYNC-NO-FAILURE-DEST'},
        ),
    ],
)
def test_cdk_s3_trigger(
    dlq: str,
    grant: str,
    present: set[str],
    absent: set[str],
) -> None:
    hits = rules_hit('stack.ts', CDK_S3 % {'dlq': dlq, 'grant': grant})

    assert present <= hits
    assert not (absent & hits)


# -- suppression, metadata, CLI ----------------------------------------------


def test_ignore_comment_suppresses_a_line() -> None:
    text = (
        'def handler(event, context):\n'
        '    s3 = boto3.client("s3")  # serverless-review: ignore\n'
    )

    assert 'CLIENT-IN-HANDLER' not in rules_hit('app.py', text)


@pytest.mark.parametrize('rule', sorted(RULES))
def test_every_rule_links_an_aws_doc_and_a_pillar(rule: str) -> None:
    spec = RULES[rule]

    assert spec.ref.startswith('https://docs.aws.amazon.com/')
    assert spec.pillar in PILLAR_URLS
    assert spec.severity in {'high', 'medium', 'low'}
    assert spec.fix


@pytest.mark.parametrize(
    ('files', 'code'),
    [
        ({'app.py': PY_CLIENT_IN_HANDLER}, EXIT_FINDINGS),
        ({'app.py': PY_CLIENT_AT_MODULE}, EXIT_OK),
        ({'notes.txt': 'hello'}, EXIT_UNUSABLE),
    ],
)
def test_exit_codes(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    files: dict[str, str],
    code: int,
) -> None:
    for name, text in files.items():
        (tmp_path / name).write_text(text)

    assert main([str(tmp_path)]) == code
    capsys.readouterr()


def test_missing_path_is_unusable(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main([str(tmp_path / 'nope')]) == EXIT_UNUSABLE
    assert 'serverless-review:' in capsys.readouterr().err


def test_render_has_summary_line_and_fix(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / 'app.py').write_text(PY_CLIENT_IN_HANDLER)

    main([str(tmp_path)])
    out = capsys.readouterr().out

    assert 'app.py:5' in out
    assert 'fix: ' in out
    assert 'ref: https://docs.aws.amazon.com/' in out
    assert '1 finding(s) (0 high, 1 medium, 0 low)' in out


def test_json_output(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / 'app.py').write_text(PY_CLIENT_IN_HANDLER)

    main([str(tmp_path), '--json'])
    data = json.loads(capsys.readouterr().out)

    assert data['findings'][0]['rule'] == 'CLIENT-IN-HANDLER'
    assert data['findings'][0]['line'] == 5


def test_min_severity_filters(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / 'app.py').write_text(PY_CLIENT_IN_HANDLER)

    assert main([str(tmp_path), '--min-severity', 'high']) == EXIT_OK
    capsys.readouterr()


# -- regressions from code review ---------------------------------------------

SAM_READ_ONLY_TRIGGER = """\
Transform: AWS::Serverless-2016-10-31
Resources:
  Uploads:
    Type: AWS::S3::Bucket
  Reader:
    Type: AWS::Serverless::Function
    Properties:
      Handler: app.handler
      Environment:
        Variables:
          FAILED_URL: !Ref DeadLetterQueue
      Policies:
        - S3ReadPolicy:
            BucketName: !Ref Uploads
        - Statement:
            - Effect: Allow
              Action: xray:PutTraceSegments
              Resource: '*'
      Events:
        Upload:
          Type: S3
          Properties:
            Bucket: !Ref Uploads
            Events: s3:ObjectCreated:*
"""


def test_read_only_function_on_its_trigger_bucket_is_not_recursion() -> None:
    assert 'S3-RECURSION' not in rules_hit(
        'template.yaml',
        SAM_READ_ONLY_TRIGGER,
    )


def test_resource_named_dead_letter_queue_is_not_a_failure_destination() -> (
    None
):
    assert 'ASYNC-NO-FAILURE-DEST' in rules_hit(
        'template.yaml',
        SAM_READ_ONLY_TRIGGER,
    )


TF_TWO_BUCKETS = """\
resource "aws_s3_bucket_notification" "uploads" {
  bucket = aws_s3_bucket.uploads.id
  lambda_function {
    lambda_function_arn = aws_lambda_function.thumb.arn
  }
}

data "aws_iam_policy_document" "thumb" {
  statement {
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.uploads.arn}/*"]
  }
  statement {
    actions   = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.thumbs.arn}/*"]
  }
}
"""


def test_terraform_write_is_tied_to_its_own_statement() -> None:
    assert 'S3-RECURSION' not in rules_hit('main.tf', TF_TWO_BUCKETS)


@pytest.mark.parametrize(
    ('value', 'rule'),
    [
        ('random_password.db.result', 'SECRET-ENV-PLAINTEXT'),
        ('aws_ssm_parameter.k.value', 'SECRET-ENV-PLAINTEXT'),
        (f'"{FAKE_SECRET}"', 'SECRET-ENV-LITERAL'),
        ('12', None),
        ('true', None),
    ],
)
def test_terraform_env_values_are_expressions(
    value: str,
    rule: str | None,
) -> None:
    text = (
        'resource "aws_lambda_function" "f" {\n  environment {\n'
        f'    variables = {{\n      DB_PASSWORD = {value}\n    }}\n'
        '  }\n}\n'
    )

    hits = {r for r in rules_hit('main.tf', text) if r.startswith('SECRET')}

    assert hits == ({rule} if rule else set())


@pytest.mark.parametrize(
    'entry',
    [
        'PASSWORD_MIN_LENGTH: 12',
        'API_KEYS_TABLE: api-keys',
        'ENABLE_TOKEN_CACHE: true',
        'TOKEN_BUCKET: uploads-bucket',
    ],
)
def test_secret_word_in_a_settings_name_is_not_a_secret(entry: str) -> None:
    template = (
        'Resources:\n  F:\n    Properties:\n      Environment:\n'
        f'        Variables:\n          {entry}\n'
    )

    assert not rules_hit('template.yaml', template)


@pytest.mark.parametrize(
    'value',
    ['abc', '"correct horse battery staple"', FAKE_SECRET],
)
def test_masking_hides_short_and_multi_word_secrets(value: str) -> None:
    template = (
        'Resources:\n  F:\n    Properties:\n      Environment:\n'
        f'        Variables:\n          API_TOKEN: {value}\n'
    )

    [finding] = scan_text('template.yaml', template)

    for word in value.strip('"').split():
        assert word not in finding.snippet


@pytest.mark.parametrize(
    ('visibility', 'expected'),
    [
        ('Duration.hours(1)', set()),
        ('fn.timeout.plus(Duration.seconds(30))', set()),
        ('Duration.seconds(30)', {'TIMEOUT-GE-VISIBILITY'}),
    ],
)
def test_cdk_unreadable_visibility_is_not_the_default(
    visibility: str,
    expected: set[str],
) -> None:
    text = cdk_ts(timeout=1).replace('Duration.seconds(600)', visibility)

    assert rules_hit('stack.ts', text) & {'TIMEOUT-GE-VISIBILITY'} == expected


@pytest.mark.parametrize(
    ('call', 'expected_lines'),
    [
        (
            (
                'S3.copy_object(Bucket="archive", '
                'CopySource={"Bucket": bucket, "Key": key})'
            ),
            [],
        ),
        ('S3.copy(source, "archive", key)', []),
        ('S3.upload_file("/tmp/out", bucket, key)', [5]),
    ],
)
def test_s3_recursion_only_on_the_destination_bucket(
    call: str,
    expected_lines: list[int],
) -> None:
    text = (
        'def handler(event, context):\n'
        '    record = event["Records"][0]\n'
        '    bucket = record["s3"]["bucket"]["name"]\n'
        '    key = record["s3"]["object"]["key"]\n'
        f'    {call}\n'
    )

    assert lines_hit('app.py', text, 'S3-RECURSION') == expected_lines


@pytest.mark.parametrize(
    ('action', 'rule'),
    [
        ('- dynamodb:*', 'IAM-SERVICE-WILDCARD'),
        ('- s3:ObjectCreated:*', None),
    ],
)
def test_unquoted_yaml_service_wildcard(action: str, rule: str | None) -> None:
    template = f'Resources:\n  P:\n    Action:\n      {action}\n'

    hits = {
        r for r in rules_hit('template.yaml', template) if r.startswith('IAM')
    }

    assert hits == ({rule} if rule else set())


@pytest.mark.parametrize(
    ('extra', 'expected'),
    [
        ('            MaximumRetryAttempts: -1', {'STREAM-NO-FAILURE-DEST'}),
        ('            MaximumRetryAttempts: 3', set()),
    ],
)
def test_unlimited_stream_retries_are_unbounded(
    extra: str,
    expected: set[str],
) -> None:
    hits = rules_hit('template.yaml', SAM_KINESIS.format(extra=extra))

    assert hits & {'STREAM-NO-FAILURE-DEST'} == expected


CFN_PERMISSION_LITERAL_NAME = """\
AWSTemplateFormatVersion: '2010-09-09'
Resources:
  Fn:
    Type: AWS::Lambda::Function
    Properties:
      FunctionName: my-fn
  Invoke:
    Type: AWS::Lambda::Permission
    Properties:
      FunctionName: my-fn
      Principal: s3.amazonaws.com
      SourceArn: !GetAtt Bucket.Arn
"""


def test_literal_function_name_does_not_borrow_the_next_lines_ref() -> None:
    findings = [
        f
        for f in scan_text('stack.yaml', CFN_PERMISSION_LITERAL_NAME)
        if f.rule == 'ASYNC-NO-FAILURE-DEST'
    ]

    assert findings == []


def test_commented_out_report_batch_item_failures_does_not_count() -> None:
    text = sam_sqs(partial=False).replace(
        '            Queue: !GetAtt Jobs.Arn',
        '            Queue: !GetAtt Jobs.Arn\n'
        '            # FunctionResponseTypes: [ReportBatchItemFailures]',
    )

    assert 'ESM-NO-PARTIAL-BATCH' in rules_hit('template.yaml', text)
