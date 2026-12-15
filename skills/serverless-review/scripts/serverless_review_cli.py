#!/usr/bin/env python3
"""Greppable half of the serverless-review checklist.

Reads Lambda handlers (Python, TypeScript/JavaScript) and the IaC that wires
them (SAM/CloudFormation YAML or JSON, Terraform, CDK in TypeScript or
Python). Each rule is a shape that is wrong on its face, or a pair of values
that disagree: a client built inside the handler, an SQS mapping with no
ReportBatchItemFailures, a function timeout at or above its queue's
visibility timeout. A hit is a lead with a file:line, a Well-Architected
pillar, a fix and an AWS doc link -- not a verdict.

Stdlib only, so it runs anywhere `python3` does, including an offline
sandbox. There is no YAML or HCL parser here: templates are read by
indentation and braces, which is enough for formatted templates and wrong
for exotic ones. The playbook does the reading.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_UNUSABLE = 2

LAMBDA = 'https://docs.aws.amazon.com/lambda/latest/dg/'
LENS = (
    'https://docs.aws.amazon.com/wellarchitected/latest/'
    'serverless-applications-lens/'
)
IAM_LEAST = (
    'https://docs.aws.amazon.com/IAM/latest/UserGuide/'
    'best-practices.html#grant-least-privilege'
)

SECURITY = 'Security'
RELIABILITY = 'Reliability'
PERFORMANCE = 'Performance efficiency'
OPERATIONS = 'Operational excellence'

PILLAR_URLS = {
    SECURITY: f'{LENS}security-pillar.html',
    RELIABILITY: f'{LENS}reliability-pillar.html',
    PERFORMANCE: f'{LENS}performance-efficiency.html',
    OPERATIONS: f'{LENS}operational-excellence-pillar.html',
}

SEVERITIES = ('high', 'medium', 'low')
SUPPRESS = 'serverless-review: ignore'
MAX_FILE_BYTES = 1_000_000
SNIPPET_CHARS = 120

DEFAULT_LAMBDA_TIMEOUT = 3
DEFAULT_VISIBILITY_TIMEOUT = 30
VISIBILITY_FACTOR = 6

SKIPPED_DIRECTORIES = frozenset(
    {
        '.git',
        '.venv',
        'venv',
        'node_modules',
        '__pycache__',
        '.terraform',
        'cdk.out',
        'dist',
        'build',
        'coverage',
        '.aws-sam',
        '.serverless',
    },
)


class ServerlessReviewError(Exception):
    """The input can't be scanned at all, as opposed to being bad."""


@dataclass(frozen=True)
class Rule:
    """One check and what to do about a hit."""

    id: str
    pillar: str
    severity: str
    message: str
    fix: str
    ref: str


@dataclass(frozen=True)
class Finding:
    """A rule hit at a place in a file."""

    rule: str
    pillar: str
    severity: str
    path: str
    line: int
    message: str
    fix: str
    ref: str
    snippet: str


@dataclass
class Report:
    """Every finding, plus the count of files read."""

    findings: list[Finding] = field(default_factory=list)
    files_scanned: int = 0


RULES: dict[str, Rule] = {
    rule.id: rule
    for rule in (
        Rule(
            'CLIENT-IN-HANDLER',
            PERFORMANCE,
            'medium',
            'SDK client or connection created inside the handler, so every '
            'invocation pays for it',
            'Create it at module scope (init phase) and reuse it across '
            'invocations; the init phase also gets a CPU boost.',
            f'{LAMBDA}best-practices.html',
        ),
        Rule(
            'PRINT-LOGGING',
            OPERATIONS,
            'low',
            'print / console.log in a handler file instead of a structured '
            'logger',
            'Use Powertools Logger (Python: `Logger()` + '
            '`@logger.inject_lambda_context`; TS: `new Logger()` from '
            '@aws-lambda-powertools/logger, created outside the handler) for '
            'JSON logs with request id, cold start and correlation id.',
            f'{LENS}opex-logging.html',
        ),
        Rule(
            'S3-RECURSION',
            RELIABILITY,
            'high',
            'function writes to the bucket that triggers it (recursive loop)',
            'Write to a different bucket, or to a prefix the trigger filter '
            'excludes. Recursive loop detection stops S3 loops after ~16 '
            'invocations, but only on recent SDKs and after the bill; set '
            'reserved concurrency to 0 to stop a live loop.',
            f'{LAMBDA}invocation-recursion.html',
        ),
        Rule(
            'ESM-NO-PARTIAL-BATCH',
            RELIABILITY,
            'medium',
            'SQS/Kinesis/DynamoDB stream mapping without '
            'ReportBatchItemFailures: one bad record retries the whole batch',
            'Set FunctionResponseTypes: [ReportBatchItemFailures] '
            '(TF function_response_types, CDK reportBatchItemFailures: true) '
            'and return {"batchItemFailures": [{"itemIdentifier": id}]}; '
            'Powertools BatchProcessor + process_partial_response / '
            'processPartialResponse builds it.',
            f'{LAMBDA}services-sqs-errorhandling.html',
        ),
        Rule(
            'STREAM-NO-FAILURE-DEST',
            RELIABILITY,
            'medium',
            'Kinesis/DynamoDB stream mapping with no on-failure destination '
            'and unbounded retries: a poison record blocks the shard until '
            'it expires',
            'Set MaximumRetryAttempts (default -1 = until expiry), '
            'BisectBatchOnFunctionError, and an OnFailure destination '
            '(SQS/SNS) for discarded records.',
            f'{LAMBDA}services-kinesis-parameters.html',
        ),
        Rule(
            'SQS-NO-DLQ',
            RELIABILITY,
            'medium',
            'queue feeding a Lambda has no redrive policy (DLQ)',
            'Configure the DLQ on the source queue (RedrivePolicy, not the '
            'function), with maxReceiveCount of at least 5.',
            f'{LAMBDA}services-sqs-configure.html',
        ),
        Rule(
            'TIMEOUT-GE-VISIBILITY',
            RELIABILITY,
            'high',
            'function timeout is at or above the source queue visibility '
            'timeout: messages reappear while still being processed',
            'Set the queue visibility timeout to at least 6x the function '
            'timeout (plus MaximumBatchingWindowInSeconds). Raise the queue '
            'first, then the function.',
            f'{LAMBDA}services-sqs-configure.html',
        ),
        Rule(
            'VISIBILITY-UNDER-6X',
            RELIABILITY,
            'low',
            'queue visibility timeout is below the recommended 6x function '
            'timeout',
            'Set the visibility timeout to at least 6x the function timeout '
            'plus MaximumBatchingWindowInSeconds, so throttled retries fit.',
            f'{LAMBDA}services-sqs-configure.html',
        ),
        Rule(
            'ASYNC-NO-FAILURE-DEST',
            RELIABILITY,
            'medium',
            'asynchronously invoked function (S3/SNS/EventBridge) with no '
            'DLQ or on-failure destination: events are dropped after 2 '
            'retries',
            'Add an on-failure destination (EventInvokeConfig / '
            'aws_lambda_function_event_invoke_config / onFailure) or a '
            'function DLQ; destinations also record the error response.',
            f'{LAMBDA}invocation-async-retain-records.html',
        ),
        Rule(
            'IAM-WILDCARD-ACTION',
            SECURITY,
            'high',
            'IAM statement allows every action ("*")',
            'Grant only the actions the function calls (e.g. '
            'dynamodb:GetItem) on specific resource ARNs; IAM Access Analyzer '
            'can generate the policy from CloudTrail activity.',
            IAM_LEAST,
        ),
        Rule(
            'IAM-SERVICE-WILDCARD',
            SECURITY,
            'medium',
            'IAM statement allows every action of a service ("svc:*")',
            'List the specific actions (sqs:ReceiveMessage, '
            'sqs:DeleteMessage, ...) or use a SAM policy template / CDK grant '
            'method scoped to one resource.',
            IAM_LEAST,
        ),
        Rule(
            'IAM-WILDCARD-RESOURCE',
            SECURITY,
            'medium',
            'IAM statement applies to every resource ("*")',
            'Scope Resource to the table/queue/bucket ARNs. A few actions '
            '(xray:PutTraceSegments, some ec2 network-interface actions) '
            'only accept "*"; leave those and say so.',
            IAM_LEAST,
        ),
        Rule(
            'IAM-FULL-ACCESS',
            SECURITY,
            'medium',
            'broad managed policy or full-access grant on a function role',
            'Replace *FullAccess / AdministratorAccess / grantFullAccess '
            'with the narrow grant (grantReadData, DynamoDBReadPolicy, ...).',
            IAM_LEAST,
        ),
        Rule(
            'IAM-SHARED-ROLE',
            SECURITY,
            'low',
            'one execution role shared by several functions',
            'Give each function its own role with only what it calls; the '
            'Serverless Lens (SEC 2) notes shared roles likely violate least '
            'privilege.',
            f'{LENS}identity-and-access-management.html',
        ),
        Rule(
            'SECRET-ENV-LITERAL',
            SECURITY,
            'high',
            'secret value written literally into a Lambda environment '
            'variable',
            'Move it to Secrets Manager (or SSM SecureString); pass only the '
            'secret ARN/name in the environment and fetch it at runtime '
            '(Powertools parameters caches it).',
            f'{LAMBDA}configuration-envvars.html',
        ),
        Rule(
            'SECRET-ENV-PLAINTEXT',
            SECURITY,
            'medium',
            'secret resolved into a Lambda environment variable: plaintext to '
            'anyone who can read the function configuration',
            'Pass the secret ARN/name instead and read it at runtime; AWS '
            'recommends Secrets Manager over environment variables for '
            'credentials and API keys.',
            f'{LAMBDA}configuration-envvars.html',
        ),
    )
}


def _c(pattern: str, flags: int = 0) -> re.Pattern[str]:
    return re.compile(pattern, flags)


PY = 'py'
JS = 'js'
YAML = 'yaml'
JSON = 'json'
TF = 'tf'

EXTENSIONS = {
    '.py': PY,
    '.ts': JS,
    '.js': JS,
    '.mjs': JS,
    '.cjs': JS,
    '.yaml': YAML,
    '.yml': YAML,
    '.json': JSON,
    '.tf': TF,
}

CFN_MARKER = _c(
    r'AWSTemplateFormatVersion|AWS::\w+::\w+|^["\']?Resources["\']?\s*:',
    re.MULTILINE,
)
CDK_MARKER = _c(r'aws-cdk-lib|\baws_cdk\b')


def file_kind(path: Path, text: str) -> str | None:
    """The scanner for a file, or None when nothing here applies to it."""
    kind = EXTENSIONS.get(path.suffix)
    if kind in {YAML, JSON} and not CFN_MARKER.search(text):
        return None
    if path.name.endswith('.d.ts'):
        return None
    return kind


# -- line helpers -------------------------------------------------------------


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(' \t'))


def _blank(line: str) -> bool:
    stripped = line.strip()
    return not stripped or stripped.startswith(('#', '//'))


CLOSER = _c(r'^\s*[\]})]')


def block_end(lines: Sequence[str], start: int) -> int:
    """Index just past the block opened at `start`, by indentation.

    A closing bracket at the opener's own indent belongs to the block, so
    this works for YAML, HCL and brace languages written with normal
    formatting.
    """
    base = _indent(lines[start])
    index = start + 1
    while index < len(lines):
        line = lines[index]
        if not _blank(line):
            depth = _indent(line)
            if depth < base:
                break
            if depth == base:
                if CLOSER.match(line):
                    index += 1
                break
        index += 1
    return index


def _children(lines: Sequence[str], start: int, end: int) -> Iterator[int]:
    """Line indexes of the direct children of the block at `start`."""
    depth = None
    for index in range(start + 1, end):
        line = lines[index]
        if _blank(line) or CLOSER.match(line):
            continue
        if depth is None:
            depth = _indent(line)
        if _indent(line) == depth:
            yield index


def _key(name: str) -> re.Pattern[str]:
    return _c(
        rf'(?:^\s*-?\s*|[{{,]\s*)["\']?{name}["\']?\s*:\s*(.*?)\s*(?:[,}}]|$)',
    )


def _find(
    lines: Sequence[str],
    start: int,
    end: int,
    pattern: re.Pattern[str],
) -> tuple[int, re.Match[str]] | None:
    for index in range(start, end):
        if lines[index].lstrip().startswith(('#', '//')):
            continue
        match = pattern.search(lines[index])
        if match:
            return index, match
    return None


def _has(lines: Sequence[str], start: int, end: int, pattern: str) -> bool:
    return _find(lines, start, end, _c(pattern)) is not None


def _int(value: str) -> int | None:
    match = re.match(r'["\']?(\d+)["\']?$', value.strip().rstrip(','))
    return int(match.group(1)) if match else None


# -- the model shared by every IaC flavour ------------------------------------


@dataclass
class Queue:
    path: str
    line: int
    visibility: int | None
    has_dlq: bool


@dataclass
class Function:
    path: str
    line: int
    timeout: int | None
    has_failure_dest: bool = False
    role: str | None = None


@dataclass
class Mapping:
    path: str
    line: int
    kind: str
    source: str | None
    function: str | None
    partial: bool
    stream_failure: bool = False
    window: int = 0


@dataclass
class AsyncTrigger:
    path: str
    line: int
    function: str | None


@dataclass
class S3Trigger:
    path: str
    line: int
    bucket: str
    function: str | None
    filtered: bool


@dataclass
class Model:
    """Resources one or more files declare, keyed by their local names."""

    queues: dict[str, Queue] = field(default_factory=dict)
    functions: dict[str, Function] = field(default_factory=dict)
    mappings: list[Mapping] = field(default_factory=list)
    async_triggers: list[AsyncTrigger] = field(default_factory=list)
    s3_triggers: list[S3Trigger] = field(default_factory=list)
    bucket_writes: set[tuple[str, str | None]] = field(default_factory=set)
    covered_functions: set[str] = field(default_factory=set)
    redriven_queues: set[str] = field(default_factory=set)
    all_functions_covered: bool = False


class Hit(NamedTuple):
    rule: str
    path: str
    line: int
    severity: str | None = None


BATCHED = frozenset({'sqs', 'kinesis', 'dynamodb'})
STREAMS = frozenset({'kinesis', 'dynamodb'})


def _mapping_hits(model: Model) -> Iterator[Hit]:
    for mapping in model.mappings:
        if mapping.kind in BATCHED and not mapping.partial:
            yield Hit('ESM-NO-PARTIAL-BATCH', mapping.path, mapping.line)
        if mapping.kind in STREAMS and not mapping.stream_failure:
            yield Hit('STREAM-NO-FAILURE-DEST', mapping.path, mapping.line)
        queue = model.queues.get(mapping.source or '')
        if mapping.kind != 'sqs' or queue is None:
            continue
        if not queue.has_dlq and mapping.source not in model.redriven_queues:
            yield Hit('SQS-NO-DLQ', queue.path, queue.line)
        yield from _timeout_hits(
            queue,
            model.functions.get(mapping.function or ''),
            mapping.window,
        )


def _timeout_hits(
    queue: Queue,
    function: Function | None,
    window: int,
) -> Iterator[Hit]:
    if function is None or function.timeout is None:
        return
    if queue.visibility is None:
        return
    if function.timeout >= queue.visibility:
        yield Hit('TIMEOUT-GE-VISIBILITY', queue.path, queue.line)
    elif queue.visibility < VISIBILITY_FACTOR * function.timeout + window:
        yield Hit('VISIBILITY-UNDER-6X', queue.path, queue.line)


def _async_hits(model: Model) -> Iterator[Hit]:
    if model.all_functions_covered:
        return
    for trigger in model.async_triggers:
        name = trigger.function
        function = model.functions.get(name or '')
        covered = name in model.covered_functions or (
            function is not None and function.has_failure_dest
        )
        if name is not None and not covered:
            yield Hit('ASYNC-NO-FAILURE-DEST', trigger.path, trigger.line)


def _recursion_hits(model: Model) -> Iterator[Hit]:
    for trigger in model.s3_triggers:
        writers = (trigger.function, None)
        if any((trigger.bucket, w) in model.bucket_writes for w in writers):
            yield Hit(
                'S3-RECURSION',
                trigger.path,
                trigger.line,
                'medium' if trigger.filtered else None,
            )


def _shared_role_hits(model: Model) -> Iterator[Hit]:
    roles: dict[str, list[Function]] = {}
    for function in model.functions.values():
        if function.role is not None and function.role:
            roles.setdefault(function.role, []).append(function)
    for shared in roles.values():
        for function in shared[1:]:
            yield Hit('IAM-SHARED-ROLE', function.path, function.line)


def model_hits(model: Model) -> list[Hit]:
    """Rule hits from the relations between resources."""
    return [
        *_mapping_hits(model),
        *_async_hits(model),
        *_recursion_hits(model),
        *_shared_role_hits(model),
    ]


def _dedupe(model: Model) -> Model:
    seen: set[tuple[str, int]] = set()
    unique: list[AsyncTrigger] = []
    for trigger in model.async_triggers:
        if (trigger.path, trigger.line) not in seen:
            seen.add((trigger.path, trigger.line))
            unique.append(trigger)
    model.async_triggers = unique
    return model


# -- SAM / CloudFormation -----------------------------------------------------

REF = _c(
    r'!Ref\s+["\']?(\w+)'
    r'|!GetAtt\s+["\']?(\w+)\.'
    r'|["\']?Ref["\']?\s*:\s*["\'](\w+)'
    r'|Fn::GetAtt["\']?\s*:\s*\[\s*["\']?(\w+)'
    r'|\$\{(\w+)(?:\.\w+)?\}',
)
CFN_TYPE = _key(r'Type')
ASYNC_SAM_EVENTS = {
    'S3',
    'SNS',
    'EventBridgeRule',
    'CloudWatchEvent',
    'Schedule',
    'CloudWatchLogs',
    'IoTRule',
}
STREAM_SAM_EVENTS = {
    'SQS': 'sqs',
    'Kinesis': 'kinesis',
    'DynamoDB': 'dynamodb',
}
ASYNC_PRINCIPALS = _c(r'(s3|sns|events)\.amazonaws\.com')
S3_WRITE_TEMPLATE = _c(
    r'\b(?:S3CrudPolicy|S3WritePolicy|S3FullAccessPolicy)\b',
)
S3_WRITE_ACTION = _c(r's3:(?:PutObject|Put\*|\*)')
FAILURE_KEYS = r'DeadLetterQueue|DeadLetterConfig|OnFailure'
FAILURE_KEY = _key(rf'(?:{FAILURE_KEYS})')


def _ref(text: str) -> str | None:
    match = REF.search(text)
    if not match:
        return None
    return str(next(group for group in match.groups() if group))


def _ref_near(lines: Sequence[str], index: int) -> str | None:
    """A ref on the key's line, or below it when the value opens there.

    A key whose value is a literal (`FunctionName: my-fn`) has no ref, and
    must not borrow one from the next property.
    """
    name = _ref(lines[index])
    if name is not None and name:
        return name
    _, _, value = lines[index].partition(':')
    if value.strip() not in {'', '{', '['}:
        return None
    for row in range(index + 1, min(len(lines), index + 3)):
        name = _ref(lines[row])
        if name is not None and name:
            return name
    return None


@dataclass
class CfnResource:
    name: str
    type: str
    start: int
    end: int


def _cfn_resources(lines: Sequence[str]) -> list[CfnResource]:
    found = _find(lines, 0, len(lines), _key('Resources'))
    if not found:
        return []
    start = found[0]
    end = block_end(lines, start)
    resources = []
    for index in _children(lines, start, end):
        name = re.match(r'\s*["\']?([\w-]+)["\']?\s*:', lines[index])
        if not name:
            continue
        stop = block_end(lines, index)
        typed = _find(
            lines,
            index,
            stop,
            _c(r'["\']?Type["\']?\s*:\s*["\']?(AWS::[\w:-]+)'),
        )
        if typed:
            resources.append(
                CfnResource(name.group(1), typed[1].group(1), index, stop),
            )
    return resources


def _globals_function(lines: Sequence[str]) -> tuple[int, int] | None:
    found = _find(lines, 0, len(lines), _c(r'^["\']?Globals["\']?\s*:'))
    if not found:
        return None
    end = block_end(lines, found[0])
    function = _find(lines, found[0], end, _key('Function'))
    if not function:
        return None
    return function[0], block_end(lines, function[0])


@dataclass(frozen=True)
class Block:
    """A slice of one file's lines: a resource, an event, a call."""

    path: str
    lines: Sequence[str]
    start: int
    end: int

    @property
    def line_no(self) -> int:
        return self.start + 1

    @property
    def text(self) -> str:
        return '\n'.join(self.lines[self.start : self.end])

    def find(
        self,
        pattern: re.Pattern[str],
    ) -> tuple[int, re.Match[str]] | None:
        return _find(self.lines, self.start, self.end, pattern)

    def has(self, pattern: str) -> bool:
        return _has(self.lines, self.start, self.end, pattern)

    def number(self, key: re.Pattern[str]) -> int | None:
        found = self.find(key)
        return _int(found[1].group(1)) if found else None

    def ref(self, key: re.Pattern[str]) -> str | None:
        found = self.find(key)
        return _ref_near(self.lines, found[0]) if found else None

    def sub(self, start: int) -> Block:
        return Block(
            self.path,
            self.lines,
            start,
            block_end(self.lines, start),
        )


@dataclass
class CfnContext:
    model: Model
    types: dict[str, str]
    default_timeout: int


BATCH_WINDOW = _key('MaximumBatchingWindowInSeconds')


def _cfn_stream_bounded(block: Block) -> bool:
    """An on-failure destination, or a retry cap; -1 means retry forever."""
    return block.find(_key('OnFailure')) is not None or (
        block.number(_key('MaximumRetryAttempts')) is not None
    )


def _cfn_queue(res: Block, name: str, ctx: CfnContext) -> None:
    visibility = res.find(_key('VisibilityTimeout'))
    ctx.model.queues[name] = Queue(
        res.path,
        (visibility[0] if visibility else res.start) + 1,
        _int(visibility[1].group(1))
        if visibility
        else DEFAULT_VISIBILITY_TIMEOUT,
        res.has(r'\bRedrivePolicy\b'),
    )


def _cfn_invoke_config(res: Block, _name: str, ctx: CfnContext) -> None:
    target = res.ref(_key('FunctionName'))
    if target is not None and target and res.has(r'\bOnFailure\b'):
        ctx.model.covered_functions.add(target)


def _cfn_permission(res: Block, _name: str, ctx: CfnContext) -> None:
    principal = res.find(ASYNC_PRINCIPALS)
    target = res.ref(_key('FunctionName'))
    if principal and target is not None and target:
        ctx.model.async_triggers.append(
            AsyncTrigger(res.path, principal[0] + 1, target),
        )


def _cfn_function(res: Block, name: str, ctx: CfnContext) -> None:
    events = res.find(_key('Events'))
    events_block = res.sub(events[0]) if events else None
    skip = range(events_block.start, events_block.end) if events_block else ()
    own = [
        i
        for i in range(res.start, res.end)
        if i not in skip and not _blank(res.lines[i])
    ]
    role = res.find(_key('Role'))
    ctx.model.functions[name] = Function(
        res.path,
        res.line_no,
        res.number(_key('Timeout')) or ctx.default_timeout,
        any(FAILURE_KEY.search(res.lines[i]) for i in own),
        _ref(role[1].group(1)) if role else None,
    )
    if not events_block:
        return
    writes = _s3_write_entries(res.lines, own)
    for event in _children(res.lines, events_block.start, events_block.end):
        _sam_event(res.sub(event), name, writes, ctx)


def _s3_write_entries(lines: Sequence[str], own: list[int]) -> list[str]:
    """Text of each policy entry that grants an S3 write.

    A policy template is its own entry; an `s3:PutObject` action belongs to
    the statement (the enclosing `- ` item), so its Resource is in the text.
    """
    entries = []
    for index in own:
        line = lines[index]
        if S3_WRITE_TEMPLATE.search(line):
            start = index
        elif S3_WRITE_ACTION.search(line):
            start = next(
                (
                    row
                    for row in range(index - 1, -1, -1)
                    if lines[row].lstrip().startswith('- ')
                    and _indent(lines[row]) < _indent(line)
                ),
                index,
            )
        else:
            continue
        entries.append('\n'.join(lines[start : block_end(lines, start)]))
    return entries


def _sam_event(
    event: Block,
    function: str,
    write_entries: list[str],
    ctx: CfnContext,
) -> None:
    typed = event.find(CFN_TYPE)
    if not typed:
        return
    kind = typed[1].group(1).strip('"\'')
    type_line = typed[0] + 1
    if kind in STREAM_SAM_EVENTS:
        mapped = STREAM_SAM_EVENTS[kind]
        ctx.model.mappings.append(
            Mapping(
                event.path,
                type_line,
                mapped,
                event.ref(_key('Queue' if mapped == 'sqs' else 'Stream')),
                function,
                event.has('ReportBatchItemFailures'),
                _cfn_stream_bounded(event),
                event.number(BATCH_WINDOW) or 0,
            ),
        )
    elif kind in ASYNC_SAM_EVENTS:
        ctx.model.async_triggers.append(
            AsyncTrigger(event.path, type_line, function),
        )
    bucket = event.find(_key('Bucket')) if kind == 'S3' else None
    name = _ref_near(event.lines, bucket[0]) if bucket else None
    if bucket and name is not None and name:
        ctx.model.s3_triggers.append(
            S3Trigger(
                event.path,
                bucket[0] + 1,
                name,
                function,
                event.has(r'\bFilter\b'),
            ),
        )
        named = re.compile(rf'\b{re.escape(name)}\b')
        if any(named.search(entry) for entry in write_entries):
            ctx.model.bucket_writes.add((name, function))


CFN_SOURCE_KINDS = {
    'AWS::SQS::Queue': 'sqs',
    'AWS::Kinesis::Stream': 'kinesis',
    'AWS::DynamoDB::Table': 'dynamodb',
}


def _source_kind(source_type: str, raw_arn: str) -> str:
    if source_type in CFN_SOURCE_KINDS:
        return CFN_SOURCE_KINDS[source_type]
    for kind in ('sqs', 'kinesis', 'dynamodb'):
        if f':{kind}:' in raw_arn:
            return kind
    return 'unknown'


def _cfn_mapping(res: Block, _name: str, ctx: CfnContext) -> None:
    source_line = res.find(_key('EventSourceArn'))
    source = res.ref(_key('EventSourceArn'))
    raw = source_line[1].group(1) if source_line else ''
    ctx.model.mappings.append(
        Mapping(
            res.path,
            res.line_no,
            _source_kind(ctx.types.get(source or '', ''), raw),
            source,
            res.ref(_key('FunctionName')),
            res.has('ReportBatchItemFailures'),
            _cfn_stream_bounded(res),
            res.number(BATCH_WINDOW) or 0,
        ),
    )


CFN_HANDLERS = {
    'AWS::SQS::Queue': _cfn_queue,
    'AWS::Serverless::Function': _cfn_function,
    'AWS::Lambda::Function': _cfn_function,
    'AWS::Lambda::EventSourceMapping': _cfn_mapping,
    'AWS::Lambda::EventInvokeConfig': _cfn_invoke_config,
    'AWS::Lambda::Permission': _cfn_permission,
}


def _cfn_model(path: str, lines: list[str], model: Model) -> None:
    resources = _cfn_resources(lines)
    ctx = CfnContext(
        model,
        {r.name: r.type for r in resources},
        DEFAULT_LAMBDA_TIMEOUT,
    )
    globals_block = _globals_function(lines)
    if globals_block:
        block = Block(path, lines, *globals_block)
        ctx.default_timeout = (
            block.number(_key('Timeout')) or DEFAULT_LAMBDA_TIMEOUT
        )
        model.all_functions_covered = (
            block.find(FAILURE_KEY) is not None
            or block.find(_key('EventInvokeConfig')) is not None
        )
    for res in resources:
        handler = CFN_HANDLERS.get(res.type)
        if handler:
            handler(Block(path, lines, res.start, res.end), res.name, ctx)


# -- Terraform ----------------------------------------------------------------

TF_BLOCK = _c(r'^(resource|data)\s+"(\w+)"\s+"([\w-]+)"\s*\{')
TF_FUNCTION_REF = r'aws_lambda_function\.([\w-]+)'
TF_SOURCE_KINDS = {
    'aws_sqs_queue': 'sqs',
    'aws_kinesis_stream': 'kinesis',
    'aws_dynamodb_table': 'dynamodb',
}
TF_S3_WRITE = r's3:(?:PutObject|Put\*|\*)'


def _tf_attr(name: str) -> re.Pattern[str]:
    return _c(rf'^\s*{name}\s*=\s*(.+?)\s*$')


def _tf_ref(block: Block, attribute: str, target: str) -> str | None:
    match = re.search(rf'{attribute}\s*=\s*{target}', block.text, re.MULTILINE)
    return str(match.group(1)) if match else None


def _tf_queue(block: Block, name: str, model: Model) -> None:
    visibility = block.find(_tf_attr('visibility_timeout_seconds'))
    model.queues[name] = Queue(
        block.path,
        (visibility[0] if visibility else block.start) + 1,
        _int(visibility[1].group(1))
        if visibility
        else DEFAULT_VISIBILITY_TIMEOUT,
        'redrive_policy' in block.text,
    )


def _tf_redrive(block: Block, _name: str, model: Model) -> None:
    queue = _tf_ref(block, 'queue_url', r'aws_sqs_queue\.([\w-]+)')
    if queue is not None and queue:
        model.redriven_queues.add(queue)


def _tf_function(block: Block, name: str, model: Model) -> None:
    model.functions[name] = Function(
        block.path,
        block.line_no,
        block.number(_tf_attr('timeout')) or DEFAULT_LAMBDA_TIMEOUT,
        'dead_letter_config' in block.text,
        _tf_ref(block, r'^\s*role', r'aws_iam_role\.([\w-]+)'),
    )


def _tf_mapping(block: Block, _name: str, model: Model) -> None:
    source = re.search(
        r'event_source_arn\s*=\s*(aws_\w+)\.([\w-]+)',
        block.text,
    )
    model.mappings.append(
        Mapping(
            block.path,
            block.line_no,
            TF_SOURCE_KINDS.get(source.group(1), 'unknown')
            if source
            else 'unknown',
            source.group(2) if source else None,
            _tf_ref(block, 'function_name', TF_FUNCTION_REF),
            'ReportBatchItemFailures' in block.text,
            block.has(r'\bon_failure\b')
            or block.number(_tf_attr('maximum_retry_attempts')) is not None,
            block.number(_tf_attr('maximum_batching_window_in_seconds')) or 0,
        ),
    )


def _tf_invoke_config(block: Block, _name: str, model: Model) -> None:
    target = _tf_ref(block, 'function_name', TF_FUNCTION_REF)
    if target is not None and target and block.has(r'\bon_failure\b'):
        model.covered_functions.add(target)


def _tf_permission(block: Block, _name: str, model: Model) -> None:
    principal = block.find(ASYNC_PRINCIPALS)
    target = _tf_ref(block, 'function_name', TF_FUNCTION_REF)
    if principal and target is not None and target:
        model.async_triggers.append(
            AsyncTrigger(block.path, principal[0] + 1, target),
        )


def _tf_notification(block: Block, _name: str, model: Model) -> None:
    bucket = _tf_ref(block, r'^\s*bucket', r'aws_s3_bucket\.([\w-]+)')
    if bucket is None or not bucket:
        return
    filtered = block.has(r'\bfilter_(?:prefix|suffix)\b')
    for match in re.finditer(
        rf'lambda_function_arn\s*=\s*{TF_FUNCTION_REF}',
        block.text,
    ):
        model.s3_triggers.append(
            S3Trigger(
                block.path,
                block.line_no,
                bucket,
                match.group(1),
                filtered,
            ),
        )


def _tf_policy(block: Block, _name: str, model: Model) -> None:
    statements = [
        block.sub(index).text
        for index in range(block.start, block.end)
        if re.match(r'\s*statement\s*\{', block.lines[index])
    ] or [block.text]
    for statement in statements:
        if re.search(TF_S3_WRITE, statement):
            for bucket in re.findall(r'aws_s3_bucket\.([\w-]+)', statement):
                model.bucket_writes.add((bucket, None))


TF_HANDLERS = {
    'aws_sqs_queue': _tf_queue,
    'aws_sqs_queue_redrive_policy': _tf_redrive,
    'aws_lambda_function': _tf_function,
    'aws_lambda_event_source_mapping': _tf_mapping,
    'aws_lambda_function_event_invoke_config': _tf_invoke_config,
    'aws_lambda_permission': _tf_permission,
    'aws_s3_bucket_notification': _tf_notification,
    'aws_iam_policy_document': _tf_policy,
    'aws_iam_policy': _tf_policy,
    'aws_iam_role_policy': _tf_policy,
}


def _tf_model(path: str, lines: list[str], model: Model) -> None:
    for index, line in enumerate(lines):
        block = TF_BLOCK.match(line)
        handler = TF_HANDLERS.get(block.group(2)) if block else None
        if block and handler:
            handler(
                Block(path, lines, index, block_end(lines, index)),
                block.group(3),
                model,
            )


# -- CDK (TypeScript and Python) ----------------------------------------------

CDK_ASSIGN = (
    r'(?:(?:const|let|var)\s+|this\.|self\.)?(\w+)'
    r'\s*(?::\s*[\w.<>]+\s*)?=\s*(?:new\s+)?(?:\w+\.)*'
)
CDK_QUEUE = _c(rf'{CDK_ASSIGN}Queue\(')
CDK_FUNCTION = _c(
    rf'{CDK_ASSIGN}'
    r'(?:Function|NodejsFunction|PythonFunction|DockerImageFunction)\(',
)
CDK_ESM = _c(
    r'(?:new\s+)?(?:\w+\.)*'
    r'(SqsEventSource|KinesisEventSource|DynamoEventSource)\(',
)
CDK_ADD_SOURCE = _c(
    r'(?:this\.|self\.)?(\w+)\.(?:addEventSource|add_event_source)\(',
)
CDK_DURATION = r'Duration\.(seconds|minutes|hours)\(\s*(\d+)\s*\)'
DURATION_UNITS = {'seconds': 1, 'minutes': 60, 'hours': 3600}
CDK_FAILURE = r'onFailure|on_failure|deadLetterQueue|dead_letter_queue'
CDK_VAR = r'\(\s*(?:this\.|self\.)?(\w+)'
CDK_S3_NOTIFY = _c(
    r'(?:this\.|self\.)?(\w+)\.(?:addEventNotification|add_event_notification)\(',
)
CDK_GRANT_WRITE = _c(
    r'(?:this\.|self\.)?(\w+)\.(?:grantWrite|grantReadWrite|grantPut'
    r'|grant_write|grant_read_write|grant_put)\(\s*(?:this\.|self\.)?(\w+)',
)
CDK_ASYNC_SOURCE = _c(
    r'(?:SnsEventSource|S3EventSource|LambdaSubscription'
    r'|targets\.LambdaFunction|events_targets\.LambdaFunction)\(',
)


def _call(lines: Sequence[str], index: int, column: int) -> tuple[str, int]:
    """Text of the call whose `(` is at lines[index][column], and its end."""
    depth = 0
    parts: list[str] = []
    for row in range(index, min(len(lines), index + 80)):
        chunk = lines[row][column:] if row == index else lines[row]
        for offset, char in enumerate(chunk):
            depth += {'(': 1, ')': -1}.get(char, 0)
            if depth == 0 and char == ')':
                parts.append(chunk[: offset + 1])
                return '\n'.join(parts), row
        parts.append(chunk)
    return '\n'.join(parts), index


def _seconds(text: str, key: str, default: int | None = None) -> int | None:
    """A literal Duration in seconds, the default if the key is absent.

    A computed value (`fn.timeout.plus(...)`) is unknown, not the default.
    """
    if not re.search(rf'\b(?:{key})\s*[:=]', text):
        return default
    match = re.search(rf'\b(?:{key})\s*[:=]\s*(?:cdk\.)?{CDK_DURATION}', text)
    if not match:
        return None
    unit, value = match.groups()
    return int(value) * DURATION_UNITS[unit]


def _cdk_model(path: str, lines: list[str], model: Model) -> None:
    spans: list[tuple[str, int, int]] = []
    for index, line in enumerate(lines):
        for pattern, kind in (
            (CDK_QUEUE, 'queue'),
            (CDK_FUNCTION, 'function'),
        ):
            match = pattern.search(line)
            if not match:
                continue
            text, end = _call(lines, index, match.end() - 1)
            name = match.group(1)
            if kind == 'queue':
                model.queues[name] = Queue(
                    path,
                    index + 1,
                    _seconds(
                        text,
                        r'visibilityTimeout|visibility_timeout',
                        DEFAULT_VISIBILITY_TIMEOUT,
                    ),
                    bool(
                        re.search(r'deadLetterQueue|dead_letter_queue', text),
                    ),
                )
            else:
                timeout = _seconds(text, 'timeout', DEFAULT_LAMBDA_TIMEOUT)
                role = re.search(
                    r'\brole\s*[:=]\s*(?:this\.|self\.)?(\w+)',
                    text,
                )
                model.functions[name] = Function(
                    path,
                    index + 1,
                    timeout,
                    bool(re.search(CDK_FAILURE, text)),
                    role.group(1) if role else None,
                )
                spans.append((name, index, end))
    for index, line in enumerate(lines):
        configured = re.search(
            r'(?:this\.|self\.)?(\w+)\.(?:configureAsyncInvoke|configure_async_invoke)\(',
            line,
        )
        if configured and re.search(
            CDK_FAILURE,
            _call(lines, index, configured.end() - 1)[0],
        ):
            model.covered_functions.add(configured.group(1))
        _cdk_sources(path, lines, index, spans, model)
        _cdk_s3(path, lines, index, model)
        grant = CDK_GRANT_WRITE.search(line)
        if grant:
            model.bucket_writes.add((grant.group(1), grant.group(2)))


def _enclosing(spans: list[tuple[str, int, int]], index: int) -> str | None:
    for name, start, end in spans:
        if start < index <= end:
            return name
    return None


def _cdk_sources(
    path: str,
    lines: list[str],
    index: int,
    spans: list[tuple[str, int, int]],
    model: Model,
) -> None:
    line = lines[index]
    match = CDK_ESM.search(line)
    if not match:
        return
    text, _ = _call(lines, index, match.end() - 1)
    adder = CDK_ADD_SOURCE.search(line)
    function = adder.group(1) if adder else _enclosing(spans, index)
    source = re.match(CDK_VAR, text)
    window = _seconds(text, r'maxBatchingWindow|max_batching_window')
    model.mappings.append(
        Mapping(
            path,
            index + 1,
            {'SqsEventSource': 'sqs', 'KinesisEventSource': 'kinesis'}.get(
                match.group(1),
                'dynamodb',
            ),
            source.group(1) if source else None,
            function,
            bool(
                re.search(
                    r'reportBatchItemFailures\s*:\s*true|report_batch_item_failures\s*=\s*True',
                    text,
                ),
            ),
            bool(
                re.search(
                    r'onFailure|on_failure'
                    r'|(?:retryAttempts|retry_attempts)\s*[:=]\s*\d',
                    text,
                ),
            ),
            window or 0,
        ),
    )


def _cdk_s3(path: str, lines: list[str], index: int, model: Model) -> None:
    line = lines[index]
    notify = CDK_S3_NOTIFY.search(line)
    if notify:
        text, _ = _call(lines, index, notify.end() - 1)
        target = re.search(rf'LambdaDestination{CDK_VAR}', text)
        if target:
            filtered = bool(re.search(r'\bprefix\b|\bsuffix\b', text))
            model.s3_triggers.append(
                S3Trigger(
                    path,
                    index + 1,
                    notify.group(1),
                    target.group(1),
                    filtered,
                ),
            )
            model.async_triggers.append(
                AsyncTrigger(path, index + 1, target.group(1)),
            )
        return
    s3_source = re.search(rf'S3EventSource{CDK_VAR}', line)
    adder = CDK_ADD_SOURCE.search(line)
    if s3_source and adder:
        text, _ = _call(lines, index, adder.end() - 1)
        model.s3_triggers.append(
            S3Trigger(
                path,
                index + 1,
                s3_source.group(1),
                adder.group(1),
                'filters' in text,
            ),
        )
    if CDK_ASYNC_SOURCE.search(line):
        function = adder.group(1) if adder else None
        target = re.search(
            rf'(?:LambdaSubscription|LambdaFunction){CDK_VAR}',
            line,
        )
        model.async_triggers.append(
            AsyncTrigger(
                path,
                index + 1,
                function or (target.group(1) if target else None),
            ),
        )


# -- line rules: IAM and secrets ----------------------------------------------

ACTION_KEY = r'["\']?(?:Action|actions|NotAction|not_actions)["\']?'
RESOURCE_KEY = r'["\']?(?:Resource|resources)["\']?'
STAR = r'["\']\*["\']'
SERVICE_STAR = r'(?<![\w:])[a-z0-9-]+:\*(?![\w*])'
FULL_ACCESS = _c(
    r'\b(?:AdministratorAccess|PowerUserAccess|\w+FullAccess)\b'
    r'|\bS3FullAccessPolicy\b|\.(?:grantFullAccess|grant_full_access)\(',
)


IAM_KEYS = (
    (
        _c(rf'(?:^\s*-?\s*|[{{(,]\s*){ACTION_KEY}\s*[:=]\s*'),
        (
            ('IAM-WILDCARD-ACTION', STAR),
            ('IAM-SERVICE-WILDCARD', SERVICE_STAR),
        ),
    ),
    (
        _c(rf'(?:^\s*-?\s*|[{{(,]\s*){RESOURCE_KEY}\s*[:=]\s*'),
        (('IAM-WILDCARD-RESOURCE', STAR),),
    ),
)


def _key_values(
    lines: Sequence[str],
    index: int,
    rest: str,
) -> Iterator[tuple[int, str]]:
    """A key's value: inline scalar, inline list, or a list on later lines."""
    rest = rest.strip()
    if rest.startswith('[') and ']' in rest:
        yield index, rest[: rest.index(']') + 1]
    elif rest and rest != '[':
        yield index, str(re.split(r'[,}]', rest, maxsplit=1)[0])
    else:
        for row in range(index + 1, block_end(lines, index)):
            yield row, lines[row]


def _iam_hits(lines: Sequence[str]) -> Iterator[tuple[str, int]]:
    for index, line in enumerate(lines):
        if FULL_ACCESS.search(line):
            yield 'IAM-FULL-ACCESS', index
        for key, rules in IAM_KEYS:
            for match in key.finditer(line):
                for row, value in _key_values(
                    lines,
                    index,
                    line[match.end() :],
                ):
                    for rule, pattern in rules:
                        if re.search(pattern, value):
                            yield rule, row


SECRET_NAME = _c(
    r'PASSWORD|PASSWD|SECRET|TOKEN|API_?KEY|PRIVATE_KEY|CREDENTIAL|ACCESS_KEY',
    re.IGNORECASE,
)
SAFE_NAME_SUFFIX = _c(
    r'_(?:ARN|NAME|ID|PATH|PARAM|PARAMETER|REGION|TTL|URL|ENDPOINT'
    r'|NAMESPACE|TABLE|BUCKET|QUEUE|TOPIC|LENGTH|COUNT|SIZE|ENABLED)$',
    re.IGNORECASE,
)
ENV_OPENER = _c(
    r'^\s*["\']?Variables["\']?\s*:\s*\{?\s*$'
    r'|^\s*variables\s*=\s*\{\s*$'
    r'|^\s*environment\s*[:=]\s*\{\s*$',
)
ENV_ENTRY = _c(
    r'^\s*["\']?([A-Za-z_][A-Za-z0-9_]*)["\']?\s*[:=]\s*(.+?)\s*,?\s*$',
)
SECRET_REFERENCE = _c(
    r'\{\{resolve:|unsafeUnwrap|secretValue|secret_string|SecretString|\$\{'
    r'|^!(?:Ref|GetAtt|Sub|ImportValue|FindInMap)\b'
    r'|^\{\s*["\']?(?:Ref|Fn::)|^(?:var|data|local|module)\.',
)
QUOTED = _c(r'(["\'])(.*)\1')
YAML_SCALAR = _c(r'[^\s{}\[\]]+')
NON_SECRET_SCALAR = _c(
    r'["\']?(?:\d+(?:\.\d+)?|true|false|yes|no|on|off)["\']?',
    re.IGNORECASE,
)


def _secret_rule(value: str, *, code: bool) -> str | None:
    """LITERAL for a value in the file, PLAINTEXT for one resolved into it.

    In CDK code and HCL an unquoted value is an expression, so it is
    resolved; in YAML an unquoted value is the literal itself. Numbers and
    booleans are settings (`PASSWORD_MIN_LENGTH: 12`), not secrets.
    """
    if NON_SECRET_SCALAR.fullmatch(value):
        return None
    if SECRET_REFERENCE.search(value):
        return 'SECRET-ENV-PLAINTEXT'
    quoted = QUOTED.fullmatch(value)
    if quoted:
        return 'SECRET-ENV-LITERAL' if quoted.group(2) else None
    if code:
        return 'SECRET-ENV-PLAINTEXT'
    return 'SECRET-ENV-LITERAL' if YAML_SCALAR.fullmatch(value) else None


def _secret_hits(
    lines: Sequence[str],
    *,
    code: bool,
) -> Iterator[tuple[str, int]]:
    for index, line in enumerate(lines):
        if not ENV_OPENER.match(line):
            continue
        for row in range(index + 1, block_end(lines, index)):
            entry = ENV_ENTRY.match(lines[row])
            if not entry:
                continue
            name, value = entry.groups()
            if not SECRET_NAME.search(name) or SAFE_NAME_SUFFIX.search(name):
                continue
            rule = _secret_rule(value, code=code)
            if rule is not None and rule:
                yield rule, row


MASKED_VALUE = _c(r'([:=]\s*)(["\']?)(.+?)(\2\s*,?\s*)$')
MASK_PREFIX_MIN_LENGTH = 12


def _mask(snippet: str) -> str:
    """Hide the whole value; keep a 4-char prefix only for long values."""

    def hide(match: re.Match[str]) -> str:
        lead, quote, value, tail = match.groups()
        prefix = value[:4] if len(value) >= MASK_PREFIX_MIN_LENGTH else ''
        return f'{lead}{quote}{prefix}****{tail}'

    return MASKED_VALUE.sub(hide, snippet, count=1)


# -- handler code -------------------------------------------------------------

PY_HANDLER = _c(
    r'^(\s*)(?:async\s+)?def\s+\w+\(\s*_?event\b[^,)]*,\s*_?context\b',
)
JS_HANDLER = _c(
    r'^(\s*)(?:export\s+(?:const|let)\s+\w*[Hh]andler\b'
    r'|export\s+(?:async\s+)?function\s+\w*[Hh]andler\b'
    r'|(?:module\.)?exports\.\w*[Hh]andler\s*=)',
)
PY_CLIENT = _c(
    r'\bboto3\.(?:client|resource|Session|session\.Session)\('
    r'|\bsession\.(?:client|resource)\('
    r'|\b(?:psycopg2?|pymysql|pg8000)\.connect\(|\bredis\.Redis\(',
)
JS_CLIENT = _c(
    r'\bnew\s+(?:\w+\.)?\w*Client\s*\(|\bDynamoDBDocumentClient\.from\('
    r'|\bnew\s+AWS\.\w+\(|\bnew\s+Pool\(',
)
PY_PRINT = _c(r'^\s*print\(')
JS_PRINT = _c(r'\bconsole\.(?:log|info|warn|error|debug)\(')
PY_S3_SOURCE = _c(
    r"""^\s*(\w+)\s*=.*\[\s*["']s3["']\s*\]\s*\[\s*["']bucket["']\s*\]\s*\[\s*["']name["']\s*\]""",
)
JS_S3_SOURCE = _c(r'^\s*(?:const|let|var)\s+(\w+)\s*=.*\.s3\.bucket\.name\b')
PY_S3_WRITE = _c(
    r'\.(?:put_object|upload_file|upload_fileobj|copy_object)\(',
)
JS_S3_WRITE = _c(r'\bnew\s+(?:PutObjectCommand|CopyObjectCommand|Upload)\(')


def _handler_bodies(kind: str, lines: Sequence[str]) -> list[range]:
    pattern = PY_HANDLER if kind == PY else JS_HANDLER
    return [
        range(index + (kind == PY), block_end(lines, index))
        for index, line in enumerate(lines)
        if pattern.match(line)
    ]


def _code_hits(kind: str, lines: list[str]) -> Iterator[tuple[str, int, str]]:
    bodies = _handler_bodies(kind, lines)
    if not bodies:
        return
    client = PY_CLIENT if kind == PY else JS_CLIENT
    for body in bodies:
        for index in body:
            if client.search(lines[index]) and not _blank(lines[index]):
                yield 'CLIENT-IN-HANDLER', index, ''
    prints = [
        index
        for index, line in enumerate(lines)
        if (PY_PRINT if kind == PY else JS_PRINT).search(line)
        and SUPPRESS not in line
    ]
    if prints:
        yield (
            'PRINT-LOGGING',
            prints[0],
            f'{len(prints)} call(s) in this file; first here',
        )
    yield from _s3_recursion_hits(kind, lines)


S3_EVENT_BUCKET = (
    r"""[\w.]*\[\s*["']s3["']\s*\]\s*\[\s*["']bucket["']\s*\]"""
    r"""\s*\[\s*["']name["']\s*\]|[\w.]+\.s3\.bucket\.name\b"""
)
DESTINATION_BUCKET = r'(?<!["\'\w])Bucket\s*[:=]\s*'


def _s3_recursion_hits(
    kind: str,
    lines: list[str],
) -> Iterator[tuple[str, int, str]]:
    """Writes whose destination Bucket is the bucket from the S3 event."""
    source = PY_S3_SOURCE if kind == PY else JS_S3_SOURCE
    write = PY_S3_WRITE if kind == PY else JS_S3_WRITE
    trigger_vars = {m.group(1) for line in lines if (m := source.match(line))}
    targets = '|'.join(
        [S3_EVENT_BUCKET, *(rf'{re.escape(v)}\b' for v in trigger_vars)],
    )
    names = '|'.join(re.escape(v) for v in trigger_vars)
    for index, line in enumerate(lines):
        match = write.search(line)
        if not match:
            continue
        text, _ = _call(lines, index, match.end() - 1)
        upload = 'upload_file' in match.group(0)
        if (
            re.search(rf'{DESTINATION_BUCKET}(?:{targets})', text)
            or (
                upload
                and names
                and re.match(rf'\(\s*[^,()]+,\s*(?:{names})\b', text)
            )
            or (
                'Bucket' in trigger_vars
                and re.search(r'[{,]\s*Bucket\s*[,}]', text)
            )
        ):
            yield 'S3-RECURSION', index, ''


# -- putting it together ------------------------------------------------------


FILTERED_NOTE = (
    'the trigger has a key filter; confirm the writes fall outside it'
)


def _finding(
    rule_id: str,
    path: str,
    line_no: int,
    text: str,
    *,
    note: str = '',
    severity: str | None = None,
) -> Finding:
    rule = RULES[rule_id]
    severity = severity or rule.severity
    snippet = text.strip()[:SNIPPET_CHARS]
    if rule_id.startswith('SECRET'):
        snippet = _mask(snippet)
    message = f'{rule.message} ({note})' if note else rule.message
    return Finding(
        rule.id,
        rule.pillar,
        severity,
        path,
        line_no,
        message,
        rule.fix,
        rule.ref,
        snippet,
    )


def _suppressed(lines: Sequence[str], index: int) -> bool:
    if index >= len(lines):
        return False
    previous = lines[index - 1] if index else ''
    return SUPPRESS in lines[index] or (
        SUPPRESS in previous and _blank(previous)
    )


def _line_findings(path: str, kind: str, lines: list[str]) -> list[Finding]:
    hits: list[tuple[str, int, str]] = []
    cdk = kind in {PY, JS} and _is_cdk(lines)
    if cdk or kind in {YAML, JSON, TF}:
        hits.extend((rule, index, '') for rule, index in _iam_hits(lines))
        hits.extend(
            (rule, index, '')
            for rule, index in _secret_hits(lines, code=cdk or kind == TF)
        )
    if kind in {PY, JS}:
        hits.extend(_code_hits(kind, lines))
    findings: dict[tuple[str, int], Finding] = {}
    for rule, index, note in hits:
        if _suppressed(lines, index):
            continue
        findings.setdefault(
            (rule, index),
            _finding(rule, path, index + 1, lines[index], note=note),
        )
    return list(findings.values())


def _is_cdk(lines: Sequence[str]) -> bool:
    return any(CDK_MARKER.search(line) for line in lines)


def _build_model(kind: str, path: str, lines: list[str], model: Model) -> None:
    if kind in {YAML, JSON}:
        _cfn_model(path, lines, model)
    elif kind == TF:
        _tf_model(path, lines, model)
    elif _is_cdk(lines):
        _cdk_model(path, lines, model)


def _model_findings(
    model: Model,
    lines_by_path: dict[str, list[str]],
) -> list[Finding]:
    findings = []
    for hit in model_hits(_dedupe(model)):
        lines = lines_by_path.get(hit.path, [])
        if _suppressed(lines, hit.line - 1):
            continue
        text = lines[hit.line - 1] if hit.line <= len(lines) else ''
        findings.append(
            _finding(
                hit.rule,
                hit.path,
                hit.line,
                text,
                note=FILTERED_NOTE
                if hit.severity is not None and hit.severity
                else '',
                severity=hit.severity,
            ),
        )
    return findings


def scan_text(path: str, text: str) -> list[Finding]:
    """Every rule hit in one file, in line order."""
    kind = file_kind(Path(path), text)
    if kind is None:
        return []
    lines = text.splitlines()
    model = Model()
    _build_model(kind, path, lines, model)
    findings = _line_findings(path, kind, lines) + _model_findings(
        model,
        {path: lines},
    )
    return _sorted(findings)


def _sorted(findings: Iterable[Finding]) -> list[Finding]:
    unique = {(f.rule, f.path, f.line): f for f in findings}
    return sorted(unique.values(), key=lambda f: (f.path, f.line, f.rule))


def _git_files(root: Path) -> list[Path] | None:
    """Tracked plus untracked-but-not-ignored files, if root is in git."""
    try:
        result = subprocess.run(
            ['git', 'ls-files', '-co', '--exclude-standard', '-z'],
            cwd=root,
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    names = result.stdout.decode(errors='replace').split('\0')
    return [root / name for name in names if name]


def _walk(root: Path) -> Iterator[Path]:
    # An empty listing means git ignores the whole directory (cdk.out/);
    # the caller named it on purpose, so read it from disk.
    listed = _git_files(root)
    candidates = listed or root.rglob('*')
    for path in candidates:
        relative = path.relative_to(root).parts
        if any(part in SKIPPED_DIRECTORIES for part in relative[:-1]):
            continue
        if path.is_file() and path.suffix in EXTENSIONS:
            yield path


def _read(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        return path.read_text(errors='replace')
    except OSError:
        return None


def scan_paths(paths: Sequence[Path]) -> Report:
    """Scan files and directories; Terraform is modelled per directory."""
    report = Report()
    seen: set[Path] = set()
    lines_by_path: dict[str, list[str]] = {}
    tf_models: dict[Path, Model] = {}
    for target in paths:
        if not target.exists():
            msg = f'no such path: {target}'
            raise ServerlessReviewError(msg)
        files = _walk(target) if target.is_dir() else iter([target])
        for path in files:
            resolved = path.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            text = _read(path)
            kind = file_kind(path, text) if text is not None else None
            if kind is None or text is None:
                continue
            report.files_scanned += 1
            shown = str(path)
            lines = text.splitlines()
            lines_by_path[shown] = lines
            report.findings.extend(_line_findings(shown, kind, lines))
            if kind == TF:
                model = tf_models.setdefault(resolved.parent, Model())
                _build_model(kind, shown, lines, model)
            else:
                model = Model()
                _build_model(kind, shown, lines, model)
                report.findings.extend(_model_findings(model, lines_by_path))
    for model in tf_models.values():
        report.findings.extend(_model_findings(model, lines_by_path))
    report.findings = _sorted(report.findings)
    return report


def _severity_rank(severity: str) -> int:
    return SEVERITIES.index(severity)


def filter_report(report: Report, min_severity: str) -> Report:
    """Drop findings below a severity floor."""
    floor = _severity_rank(min_severity)
    return Report(
        findings=[
            f for f in report.findings if _severity_rank(f.severity) <= floor
        ],
        files_scanned=report.files_scanned,
    )


def render(report: Report) -> str:
    """Human-readable report, grouped by Well-Architected pillar."""
    lines: list[str] = []
    for pillar, url in PILLAR_URLS.items():
        found = sorted(
            (f for f in report.findings if f.pillar == pillar),
            key=lambda f: (_severity_rank(f.severity), f.path, f.line),
        )
        if not found:
            continue
        lines.append(f'{pillar} -- {url}')
        for finding in found:
            lines.append(
                f'  {finding.severity.upper():<6} '
                f'{finding.path}:{finding.line}  {finding.rule}  '
                f'{finding.message}',
            )
            if finding.snippet:
                lines.append(f'         > {finding.snippet}')
            lines.append(f'         fix: {finding.fix}')
            lines.append(f'         ref: {finding.ref}')
        lines.append('')
    counts = dict.fromkeys(SEVERITIES, 0)
    for finding in report.findings:
        counts[finding.severity] += 1
    lines.append(
        f'{len(report.findings)} finding(s) '
        f'({counts["high"]} high, {counts["medium"]} medium, '
        f'{counts["low"]} low) in {report.files_scanned} file(s) scanned. '
        'These are leads: confirm each by reading the code around it.',
    )
    return '\n'.join(lines) + '\n'


def as_json(report: Report) -> str:
    """The same report, machine-readable."""
    return json.dumps(
        {
            'findings': [asdict(f) for f in report.findings],
            'files_scanned': report.files_scanned,
        },
        indent=2,
    )


def version() -> str:
    """This checkout's plugin version, or `unknown` outside one."""
    manifest = (
        Path(__file__).resolve().parents[3] / '.claude-plugin' / 'plugin.json'
    )
    try:
        return str(json.loads(manifest.read_text())['version'])
    except (OSError, ValueError, KeyError):
        return 'unknown'


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point. 0 nothing found, 1 findings, 2 nothing to scan."""
    parser = argparse.ArgumentParser(
        prog='serverless-review',
        description=(
            'Greppable AWS Lambda checks over handlers (Python, TS/JS) and '
            'IaC (SAM/CloudFormation, Terraform, CDK). Hits are leads with a '
            'pillar, file:line, fix and AWS doc link; the serverless-review '
            'playbook does the reading.'
        ),
        epilog=(
            'Diff only: git diff --name-only --diff-filter=d main... | '
            'xargs -r serverless-review   (scan the directory for '
            'cross-file Terraform checks)'
        ),
    )
    parser.add_argument(
        '--version',
        action='version',
        version=f'serverless-review {version()}',
    )
    parser.add_argument(
        'paths',
        nargs='*',
        type=Path,
        default=[Path()],
        help='files or directories (default: cwd; directories honour '
        '.gitignore)',
    )
    parser.add_argument(
        '--json',
        action='store_true',
        dest='as_json',
        help='machine-readable output',
    )
    parser.add_argument(
        '--min-severity',
        choices=SEVERITIES,
        default='low',
        help='hide findings below this severity (default: low, show all)',
    )
    args = parser.parse_args(argv)

    try:
        report = filter_report(scan_paths(args.paths), args.min_severity)
    except ServerlessReviewError as error:
        print(f'serverless-review: {error}', file=sys.stderr)
        return EXIT_UNUSABLE

    print(as_json(report) if args.as_json else render(report), end='')
    if report.files_scanned == 0:
        print(
            'serverless-review: nothing scannable (no .py/.ts/.js handlers, '
            'SAM/CloudFormation templates, .tf or CDK files) under the given '
            'paths',
            file=sys.stderr,
        )
        return EXIT_UNUSABLE
    return EXIT_FINDINGS if report.findings else EXIT_OK


if __name__ == '__main__':
    sys.exit(main())
