#!/usr/bin/env python3
"""Greppable half of the owasp-review checklist.

Each rule is a pattern that is wrong (or nearly always wrong) on its face:
SQL built with an f-string, `Action: "*"`, `verify=False`, a lockfile that
isn't there. A hit is a lead with a file:line, an OWASP Top 10:2025
category and a fix -- not a verdict. Everything that needs reading the code
around it (whether an ownership check is missing, whether a route is meant
to be public) is the playbook's job, not this script's.

Stdlib only, so it runs anywhere `python3` does, including an offline
sandbox.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tomllib
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_UNUSABLE = 2

TOP10 = 'https://top10.owasp.org/2025/'
CHEATS = 'https://cheatsheetseries.owasp.org/cheatsheets/'

A01 = 'A01:2025 Broken Access Control'
A02 = 'A02:2025 Security Misconfiguration'
A03 = 'A03:2025 Software Supply Chain Failures'
A04 = 'A04:2025 Cryptographic Failures'
A05 = 'A05:2025 Injection'
A06 = 'A06:2025 Insecure Design'
A07 = 'A07:2025 Authentication Failures'
A08 = 'A08:2025 Software or Data Integrity Failures'
A09 = 'A09:2025 Security Logging and Alerting Failures'
A10 = 'A10:2025 Mishandling of Exceptional Conditions'

CATEGORY_URLS = {
    A01: f'{TOP10}A01_2025-Broken_Access_Control/',
    A02: f'{TOP10}A02_2025-Security_Misconfiguration/',
    A03: f'{TOP10}A03_2025-Software_Supply_Chain_Failures/',
    A04: f'{TOP10}A04_2025-Cryptographic_Failures/',
    A05: f'{TOP10}A05_2025-Injection/',
    A06: f'{TOP10}A06_2025-Insecure_Design/',
    A07: f'{TOP10}A07_2025-Authentication_Failures/',
    A08: f'{TOP10}A08_2025-Software_or_Data_Integrity_Failures/',
    A09: f'{TOP10}A09_2025-Security_Logging_and_Alerting_Failures/',
    A10: f'{TOP10}A10_2025-Mishandling_of_Exceptional_Conditions/',
}

API_TOP10 = 'https://owasp.org/API-Security/editions/2023/en/'
API1 = 'API1:2023 Broken Object Level Authorization'
API2 = 'API2:2023 Broken Authentication'
API3 = 'API3:2023 Broken Object Property Level Authorization'
API4 = 'API4:2023 Unrestricted Resource Consumption'
API5 = 'API5:2023 Broken Function Level Authorization'
API6 = 'API6:2023 Unrestricted Access to Sensitive Business Flows'
API7 = 'API7:2023 Server Side Request Forgery'
API8 = 'API8:2023 Security Misconfiguration'
API9 = 'API9:2023 Improper Inventory Management'
API10 = 'API10:2023 Unsafe Consumption of APIs'

API_URLS = {
    API1: f'{API_TOP10}0xa1-broken-object-level-authorization/',
    API2: f'{API_TOP10}0xa2-broken-authentication/',
    API3: f'{API_TOP10}0xa3-broken-object-property-level-authorization/',
    API4: f'{API_TOP10}0xa4-unrestricted-resource-consumption/',
    API5: f'{API_TOP10}0xa5-broken-function-level-authorization/',
    API6: f'{API_TOP10}0xa6-unrestricted-access-to-sensitive-business-flows/',
    API7: f'{API_TOP10}0xa7-server-side-request-forgery/',
    API8: f'{API_TOP10}0xa8-security-misconfiguration/',
    API9: f'{API_TOP10}0xa9-improper-inventory-management/',
    API10: f'{API_TOP10}0xaa-unsafe-consumption-of-apis/',
}
NOT_IN_API_TOP10 = 'Not in the API Top 10 (2023); 2025 category shown'

SEVERITIES = ('high', 'medium', 'low')
SUPPRESS = 'owasp-review: ignore'
MAX_FILE_BYTES = 1_000_000
SNIPPET_CHARS = 120

SKIPPED_DIRECTORIES = frozenset(
    {
        '.git',
        '.hg',
        '.venv',
        'venv',
        'node_modules',
        '__pycache__',
        '.terraform',
        'cdk.out',
        'dist',
        'build',
        'coverage',
        '.next',
        '.aws-sam',
        '.serverless',
    },
)
SKIPPED_FILES = frozenset(
    {
        'package-lock.json',
        'npm-shrinkwrap.json',
        'yarn.lock',
        'pnpm-lock.yaml',
        'bun.lock',
        'uv.lock',
        'poetry.lock',
        'pdm.lock',
        'Pipfile.lock',
    },
)
NPM_LOCKFILES = (
    'package-lock.json',
    'npm-shrinkwrap.json',
    'yarn.lock',
    'pnpm-lock.yaml',
    'bun.lockb',
    'bun.lock',
)
PYTHON_LOCKFILES = ('uv.lock', 'poetry.lock', 'pdm.lock', 'Pipfile.lock')


class OwaspReviewError(Exception):
    """The input can't be scanned at all, as opposed to being bad."""


@dataclass(frozen=True)
class Rule:
    """One greppable check and what to do about a hit."""

    id: str
    category: str
    severity: str
    cwe: str
    message: str
    fix: str
    ref: str = ''
    api: str = ''

    def __post_init__(self) -> None:
        if not self.ref:
            object.__setattr__(self, 'ref', CATEGORY_URLS[self.category])


@dataclass(frozen=True)
class Finding:
    """A rule hit at a place in a file."""

    rule: str
    category: str
    severity: str
    path: str
    line: int
    message: str
    fix: str
    ref: str
    cwe: str
    snippet: str
    api: str = ''


@dataclass
class Report:
    """Every finding, plus repo-level notes that aren't findings."""

    findings: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    files_scanned: int = 0


RULES: dict[str, Rule] = {
    rule.id: rule
    for rule in (
        Rule(
            'SSRF-USER-URL',
            A01,
            'high',
            'CWE-918',
            'request-controlled URL reaches an outbound HTTP call',
            'Never fetch a URL the caller chose. Take an id or a host from an '
            'allowlist, build the URL server-side, disable redirects, and '
            'refuse private/link-local targets (169.254.169.254 is the '
            'cloud metadata endpoint).',
            f'{CHEATS}Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html',
            api=API7,
        ),
        Rule(
            'PATH-USER-INPUT',
            A01,
            'high',
            'CWE-22',
            'request-controlled value reaches a filesystem path',
            'Map the input to a known file (id -> path), or reduce it to a '
            'basename (secure_filename / path.basename) and confirm the '
            'resolved path stays inside the base directory.',
        ),
        Rule(
            'REDIRECT-USER-INPUT',
            A01,
            'medium',
            'CWE-601',
            'request-controlled redirect target (open redirect)',
            'Redirect only to relative paths or an allowlist of hosts; '
            'otherwise fall back to a fixed page.',
        ),
        Rule(
            'IAM-WILDCARD-ACTION',
            A01,
            'high',
            'CWE-732',
            'IAM statement allows every action ("*")',
            'Grant the specific actions the function calls (e.g. '
            'dynamodb:GetItem, dynamodb:PutItem) on the specific resource '
            'ARNs; one role per function.',
            f'{CHEATS}Serverless_FaaS_Security_Cheat_Sheet.html',
            api=API8,
        ),
        Rule(
            'IAM-SERVICE-WILDCARD',
            A01,
            'medium',
            'CWE-732',
            'IAM statement allows every action of a service ("svc:*")',
            'List the actions actually used; "s3:*" includes DeleteBucket '
            'and PutBucketPolicy.',
            f'{CHEATS}Serverless_FaaS_Security_Cheat_Sheet.html',
            api=API8,
        ),
        Rule(
            'IAM-ADMIN-POLICY',
            A01,
            'high',
            'CWE-732',
            'broad AWS managed policy attached (AdministratorAccess-class)',
            'Replace with a scoped inline or customer-managed policy.',
            f'{CHEATS}Serverless_FaaS_Security_Cheat_Sheet.html',
            api=API8,
        ),
        Rule(
            'IAM-PUBLIC-PRINCIPAL',
            A01,
            'high',
            'CWE-284',
            'resource policy grants access to any principal ("*")',
            'Name the account/role/service principal, or add a Condition '
            '(aws:PrincipalOrgID, aws:SourceArn) that pins it.',
            api=API8,
        ),
        Rule(
            'S3-PUBLIC',
            A01,
            'high',
            'CWE-552',
            'S3 bucket made public (ACL or public access block disabled)',
            'Keep all four Block Public Access settings on; serve public '
            'content through CloudFront with origin access control.',
            api=API8,
        ),
        Rule(
            'IMDSV1-ALLOWED',
            A01,
            'medium',
            'CWE-918',
            'EC2 instance metadata allows IMDSv1 (turns SSRF into '
            'credential theft)',
            'Require IMDSv2: HttpTokens: required / http_tokens = "required".',
            f'{CHEATS}Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html',
            api=API8,
        ),
        Rule(
            'XXE-PARSER',
            A02,
            'medium',
            'CWE-611',
            'XML parser configured to resolve external entities or DTDs',
            'Use defusedxml for untrusted XML; never enable '
            'resolve_entities / load_dtd / noent on it.',
            f'{CHEATS}XML_External_Entity_Prevention_Cheat_Sheet.html',
            api=API8,
        ),
        Rule(
            'DEBUG-ENABLED',
            A02,
            'medium',
            'CWE-489',
            'debug mode hard-coded on',
            'Drive debug from an environment flag that defaults off; the '
            'Werkzeug debugger is remote code execution.',
            api=API8,
        ),
        Rule(
            'CORS-WILDCARD',
            A02,
            'medium',
            'CWE-942',
            'CORS allows any origin (or reflects it)',
            'List the exact front-end origins; never combine a wildcard or '
            'reflected origin with credentials.',
            api=API8,
        ),
        Rule(
            'COOKIE-FLAGS',
            A02,
            'medium',
            'CWE-1004',
            'cookie set without HttpOnly or Secure',
            'Set HttpOnly, Secure and SameSite=Lax/Strict on session cookies.',
            f'{CHEATS}Session_Management_Cheat_Sheet.html',
            api=API8,
        ),
        Rule(
            'DEPENDENCY-UNPINNED',
            A03,
            'medium',
            'CWE-1357',
            'dependency has no pinned version',
            'Pin it (== in requirements, a semver range plus a committed '
            'lockfile for npm) and install with npm ci / uv sync --locked.',
            f'{CHEATS}Software_Supply_Chain_Security_Cheat_Sheet.html',
        ),
        Rule(
            'LOCKFILE-MISSING',
            A03,
            'medium',
            'CWE-1357',
            'manifest has no committed lockfile',
            'Commit the lockfile and install from it in CI (npm ci, '
            'uv sync --locked) so transitive versions cannot drift.',
            f'{CHEATS}NPM_Security_Cheat_Sheet.html',
        ),
        Rule(
            'ACTION-UNPINNED',
            A03,
            'medium',
            'CWE-1357',
            'GitHub Action pinned to a moving branch',
            'Pin third-party actions to a release tag or, better, a full '
            'commit SHA.',
            f'{CHEATS}Software_Supply_Chain_Security_Cheat_Sheet.html',
        ),
        Rule(
            'TLS-NO-VERIFY',
            A07,
            'high',
            'CWE-295',
            'TLS certificate verification disabled',
            'Remove the override; if a private CA is involved, pass its '
            'bundle (verify="/path/ca.pem", ca: [...]) instead.',
            f'{CHEATS}Transport_Layer_Security_Cheat_Sheet.html',
            api=API10,
        ),
        Rule(
            'WEAK-HASH',
            A04,
            'medium',
            'CWE-328',
            'MD5/SHA-1 used (broken for security purposes)',
            'Passwords: Argon2id/scrypt/bcrypt. Integrity/signatures: '
            'SHA-256 or HMAC-SHA-256. Non-security checksum: say so with '
            'usedforsecurity=False.',
            f'{CHEATS}Password_Storage_Cheat_Sheet.html',
            api=API2,
        ),
        Rule(
            'WEAK-CIPHER',
            A04,
            'medium',
            'CWE-327',
            'broken cipher or mode (ECB, DES, RC4, createCipher)',
            'Use AES-GCM (or a vetted library such as cryptography.fernet) '
            'with a random nonce per message.',
            f'{CHEATS}Cryptographic_Storage_Cheat_Sheet.html',
        ),
        Rule(
            'WEAK-RANDOM',
            A04,
            'medium',
            'CWE-338',
            'non-cryptographic RNG used for a security value',
            'Use secrets.token_urlsafe() (Python) or crypto.randomBytes / '
            'crypto.randomUUID() (Node).',
            f'{CHEATS}Cryptographic_Storage_Cheat_Sheet.html',
            api=API2,
        ),
        Rule(
            'JWT-NO-VERIFY',
            A04,
            'high',
            'CWE-347',
            'JWT read without verifying its signature',
            'Verify with a pinned algorithm list and check exp, iss and aud '
            '(jwt.decode(t, key, algorithms=["RS256"], audience=..., '
            'issuer=...) / jwt.verify).',
            f'{CHEATS}JSON_Web_Token_Cheat_Sheet.html',
            api=API2,
        ),
        Rule(
            'SQL-INTERPOLATION',
            A05,
            'high',
            'CWE-89',
            'SQL/PartiQL built by string interpolation',
            'Bind values as parameters: cur.execute("... WHERE id = %s", '
            '(uid,)) / pool.query("... WHERE id = $1", [id]) / '
            'execute_statement(Statement="... WHERE pk = ?", '
            'Parameters=[...]). Identifiers come from an allowlist.',
            f'{CHEATS}SQL_Injection_Prevention_Cheat_Sheet.html',
        ),
        Rule(
            'DYNAMO-EXPRESSION-INTERPOLATION',
            A05,
            'medium',
            'CWE-74',
            'DynamoDB expression built by string interpolation',
            'Put values in ExpressionAttributeValues (:v) and names in '
            'ExpressionAttributeNames (#n), or use boto3.dynamodb.conditions '
            '(Key("pk").eq(pk)).',
            f'{CHEATS}NoSQL_Security_Cheat_Sheet.html',
        ),
        Rule(
            'COMMAND-SHELL',
            A05,
            'high',
            'CWE-78',
            'shell command built from a string',
            'Pass an argument list with no shell: subprocess.run([...]) / '
            'execFile(cmd, [args]); validate args against an allowlist.',
            f'{CHEATS}OS_Command_Injection_Defense_Cheat_Sheet.html',
        ),
        Rule(
            'CODE-EVAL',
            A05,
            'high',
            'CWE-95',
            'dynamic code evaluation',
            'Parse data instead (json.loads, ast.literal_eval, a real '
            'expression parser); never evaluate request data.',
            f'{CHEATS}Injection_Prevention_Cheat_Sheet.html',
        ),
        Rule(
            'XSS-SINK',
            A05,
            'medium',
            'CWE-79',
            'HTML rendered without escaping',
            'Let the framework escape (JSX text, Jinja autoescape); if HTML '
            'is truly needed, sanitize it first (DOMPurify.sanitize).',
            f'{CHEATS}Cross_Site_Scripting_Prevention_Cheat_Sheet.html',
        ),
        Rule(
            'ENCRYPTION-DISABLED',
            A06,
            'medium',
            'CWE-311',
            'encryption at rest explicitly disabled',
            'Turn it on (KMS-managed key); A04:2025 prevention: encrypt all '
            'sensitive data at rest.',
            f'{CHEATS}Cryptographic_Storage_Cheat_Sheet.html',
            api=API8,
        ),
        Rule(
            'SECRET-LITERAL',
            A07,
            'high',
            'CWE-798',
            'hard-coded credential',
            'Load it at runtime from Secrets Manager / SSM SecureString (or '
            'an injected env var with no literal fallback), rotate the '
            'exposed value, and purge it from history.',
            f'{CHEATS}Secrets_Management_Cheat_Sheet.html',
            api=API2,
        ),
        Rule(
            'APIGW-NO-AUTH',
            A07,
            'high',
            'CWE-306',
            'API Gateway method or Lambda function URL with no authentication',
            'Attach an authorizer (Cognito/JWT/IAM/Lambda) or AWS_IAM auth; '
            'if the route really is public (or a CORS OPTIONS preflight), '
            'say so with an ignore comment.',
            f'{CHEATS}Serverless_FaaS_Security_Cheat_Sheet.html',
            api=API2,
        ),
        Rule(
            'UNSAFE-DESERIALIZATION',
            A08,
            'high',
            'CWE-502',
            'deserializer that can build arbitrary objects',
            'Use a data-only format (json, yaml.safe_load); if native '
            'serialization is unavoidable, verify an HMAC before loading.',
            f'{CHEATS}Deserialization_Cheat_Sheet.html',
        ),
        Rule(
            'PIPE-TO-SHELL',
            A08,
            'high',
            'CWE-494',
            'remote script piped straight into a shell',
            'Download to a file, verify a pinned checksum or signature, '
            'then run it.',
            f'{CHEATS}Software_Supply_Chain_Security_Cheat_Sheet.html',
        ),
        Rule(
            'SCRIPT-NO-SRI',
            A08,
            'medium',
            'CWE-830',
            'third-party script loaded without Subresource Integrity',
            'Add integrity="sha384-..." crossorigin="anonymous", or '
            'self-host the file.',
        ),
        Rule(
            'LOG-SENSITIVE',
            A09,
            'medium',
            'CWE-532',
            'secret or whole request event written to logs',
            'Log ids and outcomes, never passwords/tokens/Authorization '
            'headers; mask fields before logging a Lambda event.',
            f'{CHEATS}Logging_Cheat_Sheet.html',
        ),
        Rule(
            'LOG-INJECTION',
            A09,
            'low',
            'CWE-117',
            'raw request data interpolated into a log line',
            'Use structured logging (JSON fields) or strip CR/LF before '
            'logging untrusted values.',
            f'{CHEATS}Logging_Cheat_Sheet.html',
        ),
        Rule(
            'SWALLOWED-ERROR',
            A10,
            'low',
            'CWE-390',
            'exception caught and silently ignored',
            'Catch the specific exception, log it, and fail closed (deny / '
            'roll back) rather than carrying on.',
            f'{CHEATS}Error_Handling_Cheat_Sheet.html',
        ),
        Rule(
            'ERROR-DETAIL-LEAK',
            A10,
            'medium',
            'CWE-209',
            'stack trace returned to the client',
            'Log the detail server-side with a correlation id; return a '
            'generic error body.',
            f'{CHEATS}Error_Handling_Cheat_Sheet.html',
            api=API8,
        ),
        Rule(
            'MASS-ASSIGNMENT',
            A08,
            'medium',
            'CWE-915',
            'request body bound wholesale onto a model or record',
            'Bind an input schema that lists only the client-writable fields '
            '(a Pydantic/Zod model with extra fields forbidden, or pick() '
            'them by name); never spread or ** the raw body into a record.',
            f'{CHEATS}Mass_Assignment_Cheat_Sheet.html',
            api=API3,
        ),
        Rule(
            'OUTBOUND-NO-TIMEOUT',
            A10,
            'medium',
            'CWE-1088',
            'outbound HTTP call with no timeout (requests/urlopen wait '
            'forever by default)',
            'Pass timeout= (connect, read), e.g. timeout=(3, 10), and keep it '
            'below the Lambda or API Gateway timeout.',
            f'{CHEATS}Web_Service_Security_Cheat_Sheet.html',
            api=API10,
        ),
        Rule(
            'HTTP-PLAINTEXT-URL',
            A04,
            'medium',
            'CWE-319',
            'outbound API endpoint over plain http://',
            'Use https:// for every API, internal ones included; if the '
            'partner has no TLS, put it behind a TLS-terminating proxy.',
            f'{CHEATS}Transport_Layer_Security_Cheat_Sheet.html',
            api=API10,
        ),
    )
}


def _c(pattern: str, flags: int = 0) -> re.Pattern[str]:
    return re.compile(pattern, flags)


PY, JS, IAC, HTML, SHELL, ENV = 'py', 'js', 'iac', 'html', 'shell', 'env'
REQUIREMENTS = 'requirements'
SUFFIX_KINDS: dict[str, frozenset[str]] = {
    '.py': frozenset({PY}),
    **dict.fromkeys(('.ts', '.js', '.mjs', '.cjs'), frozenset({JS})),
    **dict.fromkeys(('.tsx', '.jsx'), frozenset({JS, HTML})),
    **dict.fromkeys(
        ('.json', '.yaml', '.yml', '.tf', '.template'),
        frozenset({IAC}),
    ),
    **dict.fromkeys(
        ('.html', '.htm', '.jinja', '.jinja2', '.j2'),
        frozenset({HTML}),
    ),
    **dict.fromkeys(('.sh', '.bash'), frozenset({SHELL})),
}
ANY = frozenset({PY, JS, IAC, HTML, SHELL, ENV})
CODE = frozenset({PY, JS})
INFRA = frozenset({IAC, JS})

SQL_START = r'(?:SELECT|INSERT|UPDATE|DELETE|WITH|MERGE)\b'
DYNAMO_EXPRESSION = (
    r'(?:Filter|KeyCondition|Update|Condition|Projection)Expression'
)
JS_BODY = r'(?:(?:req|request|ctx\.request)\.body\b|await\s+c\.req\.json\(\))'
HOST_END = r'(?=[:/"\'`]|$)'
REMOTE_HTTP = (
    r'http://(?!(?:localhost|127\.\d+\.\d+\.\d+|0\.0\.0\.0|\[::1\]'
    r'|host\.docker\.internal|[\w.-]+\.(?:local|localhost|test|example|'
    r'invalid)|(?:www\.)?example\.(?:com|org|net)'
    r'|www\.w3\.org|schemas\.xmlsoap\.org|schemas\.microsoft\.com'
    rf'|json-schema\.org|purl\.org|xmlns\.com|ns\.adobe\.com){HOST_END})'
)


class LineRule(NamedTuple):
    """A rule decided by one line (or one line joined to the next)."""

    rule: str
    kinds: frozenset[str]
    pattern: re.Pattern[str]
    unless: re.Pattern[str] | None


LINE_RULE_SPECS: tuple[
    tuple[str, frozenset[str], re.Pattern[str], re.Pattern[str] | None],
    ...,
] = (
    (
        'SQL-INTERPOLATION',
        frozenset({PY}),
        _c(
            r'\.(?:execute|executemany|executescript|raw|execute_statement)'
            r'\(\s*(?:f["\']|["\'][^"\']*["\']\s*(?:%|\+|\.format\())'
            r'|\btext\(\s*f["\']'
            r'|\bStatement\s*=\s*f["\']'
            rf'|=\s*f(?:"""|\'\'\'|"|\')\s*{SQL_START}[^\n]*\{{',
        ),
        None,
    ),
    (
        'SQL-INTERPOLATION',
        frozenset({JS}),
        _c(
            r'\.(?:query|execute|raw|\$queryRawUnsafe|\$executeRawUnsafe|'
            r'unsafe)\(\s*`[^`]*\$\{'
            rf'|=\s*`\s*{SQL_START}[^`]*\$\{{'
            r'|\bStatement\s*:\s*`[^`]*\$\{',
        ),
        None,
    ),
    (
        'SQL-INTERPOLATION',
        CODE,
        _c(rf'["\']\s*{SQL_START}[^"\']*["\']\s*\+'),
        None,
    ),
    (
        'DYNAMO-EXPRESSION-INTERPOLATION',
        CODE,
        _c(
            rf'\b{DYNAMO_EXPRESSION}\s*[=:]\s*'
            r'(?:f["\']|`[^`]*\$\{|["\'][^"\']*["\']\s*\+)',
        ),
        None,
    ),
    (
        'COMMAND-SHELL',
        frozenset({PY}),
        _c(
            r'\bshell\s*=\s*True'
            r'|\bos\.(?:system|popen)\(\s*(?!["\'][^"\']*["\']\s*\))',
        ),
        None,
    ),
    (
        'COMMAND-SHELL',
        frozenset({JS}),
        _c(
            r'(?<![\w.])(?:exec|execSync)\(\s*(?:`[^`]*\$\{|[^,)]*\+)'
            r'|\bchild_process\.(?:exec|execSync)\(\s*(?:`[^`]*\$\{|[^,)]*\+)'
            r'|\bshell\s*:\s*true',
        ),
        None,
    ),
    (
        'CODE-EVAL',
        frozenset({PY}),
        _c(r'(?<![\w.])(?:eval|exec)\(\s*(?!["\'])'),
        None,
    ),
    (
        'CODE-EVAL',
        frozenset({JS}),
        _c(
            r'(?<![\w.])eval\(|\bnew\s+Function\('
            r'|\bset(?:Timeout|Interval)\(\s*["\'`]',
        ),
        None,
    ),
    (
        'XSS-SINK',
        frozenset({JS}),
        _c(
            r'dangerouslySetInnerHTML'
            r'|\.(?:innerHTML|outerHTML)\s*=(?!=)'
            r'|\bdocument\.write\(|\binsertAdjacentHTML\(',
        ),
        _c(r'sanitize\(|DOMPurify'),
    ),
    (
        'XSS-SINK',
        frozenset({PY}),
        _c(
            r'\brender_template_string\(\s*(?:f["\']|[a-z_]\w*\s*[,)]'
            r'|["\'][^"\']*["\']\s*(?:%|\+|\.format\())'
            r'|\bMarkup\(\s*f["\']|\bHTMLResponse\(\s*f["\']',
        ),
        _c(r'escape\('),
    ),
    (
        'XSS-SINK',
        frozenset({HTML, PY}),
        _c(r'\|\s*safe\b|\{%\s*autoescape\s+false'),
        None,
    ),
    (
        'UNSAFE-DESERIALIZATION',
        frozenset({PY}),
        _c(
            r'\b(?:c?[Pp]ickle|dill|marshal|jsonpickle)\.'
            r'(?:loads?|Unpickler|decode)\('
            r'|\byaml\.(?:unsafe_load|full_load)\('
            r'|\byaml\.load\((?!.*SafeLoader)',
        ),
        None,
    ),
    (
        'UNSAFE-DESERIALIZATION',
        frozenset({JS}),
        _c(r'["\']node-serialize["\']|\bunserialize\('),
        None,
    ),
    (
        'XXE-PARSER',
        CODE,
        _c(
            r'\bresolve_entities\s*=\s*True|\bload_dtd\s*=\s*True'
            r'|\bno_network\s*=\s*False|feature_external_ges\s*,\s*True'
            r'|\bnoent\s*:\s*true',
        ),
        None,
    ),
    (
        'TLS-NO-VERIFY',
        frozenset({PY}),
        _c(
            r'\bverify\s*=\s*False|\bssl\._create_unverified_context'
            r'|\bCERT_NONE\b|\bcheck_hostname\s*=\s*False',
        ),
        _c(r'jwt\.decode'),
    ),
    (
        'TLS-NO-VERIFY',
        frozenset({JS}),
        _c(
            r'\brejectUnauthorized\s*:\s*false'
            r'|NODE_TLS_REJECT_UNAUTHORIZED["\']?\]?\s*[:=]\s*["\']?0',
        ),
        None,
    ),
    (
        'WEAK-HASH',
        frozenset({PY}),
        _c(
            r'\bhashlib\.(?:md5|sha1)\((?!.*usedforsecurity\s*=\s*False)'
            r'|\bhashlib\.new\(\s*["\'](?:md5|sha1)["\']'
            r'(?!.*usedforsecurity\s*=\s*False)',
        ),
        None,
    ),
    (
        'WEAK-HASH',
        frozenset({JS}),
        _c(r'\bcreateHash\(\s*["\'](?:md5|sha1)["\']', re.IGNORECASE),
        None,
    ),
    (
        'WEAK-CIPHER',
        CODE,
        _c(
            r'\bMODE_ECB\b|["\']aes-\d+-ecb["\']|\bDES3?\.new\(|\bARC4\b'
            r'|\bcreateCipher\(|["\']des(?:-ede3)?(?:-cbc)?["\']|["\']rc4["\']',
            re.IGNORECASE,
        ),
        None,
    ),
    (
        'JWT-NO-VERIFY',
        CODE,
        _c(
            r'verify_signature["\']?\s*:\s*False'
            r'|\bjwt\.decode\([^)]*\bverify\s*=\s*False'
            r'|\balgorithms\s*[=:]\s*\[[^\]]*["\']none["\']'
            r'|\bignoreExpiration\s*:\s*true',
            re.IGNORECASE,
        ),
        None,
    ),
    (
        'JWT-NO-VERIFY',
        frozenset({JS}),
        _c(r'(?<![\w.])jwt\.decode\('),
        None,
    ),
    (
        'DEBUG-ENABLED',
        frozenset({PY}),
        _c(
            r'\.run\([^)]*\bdebug\s*=\s*True|^\s*DEBUG\s*=\s*True\b'
            r'|\bFastAPI\([^)]*\bdebug\s*=\s*True',
        ),
        None,
    ),
    (
        'CORS-WILDCARD',
        CODE | {IAC},
        _c(
            r'\ballow_origins\s*=\s*\[\s*["\']\*["\']'
            r'|\bCORS\([^)]*\borigins\s*=\s*["\']\*["\']'
            r'|\borigin\s*:\s*(?:["\']\*["\']|true\b)'
            r'|Access-Control-Allow-Origin["\']\s*[,:]\s*["\']\*["\']'
            r'|\bAllowOrigins?["\']?\s*:\s*\[?\s*["\']+\*'
            r'|\bCors\.ALL_ORIGINS\b',
        ),
        None,
    ),
    (
        'COOKIE-FLAGS',
        frozenset({PY}),
        _c(
            r'\b(?:httponly|secure)\s*=\s*False'
            r'|\bSESSION_COOKIE_(?:SECURE|HTTPONLY)\s*=\s*False',
        ),
        None,
    ),
    (
        'COOKIE-FLAGS',
        frozenset({JS}),
        _c(r'\b(?:httpOnly|secure)\s*:\s*false'),
        None,
    ),
    (
        'SWALLOWED-ERROR',
        frozenset({PY}),
        _c(
            r'^\s*except(?:\s+(?:Exception|BaseException)'
            r'(?:\s+as\s+\w+)?)?\s*:\s*(?:pass|\.\.\.)\s*$',
        ),
        None,
    ),
    (
        'SWALLOWED-ERROR',
        frozenset({JS}),
        _c(r'\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}'),
        None,
    ),
    (
        'ERROR-DETAIL-LEAK',
        frozenset({PY}),
        _c(
            r'(?:\breturn\b|Response\(|jsonify\(|detail\s*=|["\']body["\'])'
            r'.*\btraceback\.format_exc\(\)',
        ),
        None,
    ),
    (
        'ERROR-DETAIL-LEAK',
        frozenset({JS}),
        _c(r'\.(?:json|send)\(.*\b(?:err|error|e|ex)\.stack\b'),
        None,
    ),
    (
        'LOG-SENSITIVE',
        CODE,
        _c(
            r'\b(?:log(?:ger|ging)?|console|print)\b\.?\w*\(.*'
            r'(?:\{[^}]*\b\w*(?:password|passwd|secret|token|api_?key|'
            r'authorization)\w*[^}]*\}'
            r'|,\s*\w*(?:password|passwd|secret|token|api_?key)\w*\s*[,)])',
            re.IGNORECASE,
        ),
        None,
    ),
    (
        'LOG-SENSITIVE',
        CODE,
        _c(
            r'\b(?:logger\.\w+|logging\.\w+|print|console\.\w+)\(\s*'
            r'(?:json\.dumps\(|JSON\.stringify\()?\s*event\s*[,)]',
        ),
        None,
    ),
    (
        'LOG-INJECTION',
        CODE,
        _c(
            r'\b(?:log(?:ger|ging)?|console)\.\w+\(\s*(?:f["\']|`)'
            r'.*(?:\{[^}]*\b(?:request\.|event\[|event\.get)'
            r'|\$\{[^}]*\b(?:req|request|event)\.)',
        ),
        None,
    ),
    (
        'MASS-ASSIGNMENT',
        frozenset({PY}),
        _c(
            r'\*\*\s*\(?\s*(?:request\.(?:json|form|args|values|data)\b'
            r'|request\.get_json\(|await\s+request\.(?:json|form)\('
            r'|json\.loads\(\s*event\b)'
            r'|\.__dict__\.update\(\s*(?:request\.|await\s+request\.'
            r'|json\.loads\(\s*event\b)',
        ),
        None,
    ),
    (
        'MASS-ASSIGNMENT',
        frozenset({JS}),
        _c(
            rf'\bObject\.assign\(\s*[\w.$]+\s*,\s*{JS_BODY}'
            rf'|\.\.\.\s*\(?\s*{JS_BODY}'
            rf'|\bdata\s*:\s*{JS_BODY}\s*[,}}]'
            r'|\.(?:create|update|updateOne|updateMany|findByIdAndUpdate|'
            r'findOneAndUpdate|build|insert|upsert|values|merge|save)'
            rf'\((?:[^()]*,)?\s*{JS_BODY}\s*[,)]',
        ),
        None,
    ),
    (
        'HTTP-PLAINTEXT-URL',
        CODE,
        _c(
            r'(?:(?<![\w.])(?:fetch|got|ky|urlopen)|\baxios(?:\.\w+)?'
            r'|\b(?:requests|httpx|session|client)\.\w+)\(\s*f?["\'`]'
            rf'{REMOTE_HTTP}'
            r'|\b(?:\w*(?:URL|URI|ENDPOINT|HOST|BASE)\w*'
            r'|(?-i:[A-Z][A-Z0-9_]*))["\']?\s*[:=]\s*'
            rf'f?["\'`]{REMOTE_HTTP}',
            re.IGNORECASE,
        ),
        None,
    ),
    (
        'HTTP-PLAINTEXT-URL',
        frozenset({ENV}),
        _c(
            r'^\s*(?:export\s+)?\w*(?:URL|URI|ENDPOINT|HOST|BASE)\w*\s*=\s*'
            rf'["\']?{REMOTE_HTTP}',
            re.IGNORECASE,
        ),
        None,
    ),
    (
        'IAM-ADMIN-POLICY',
        INFRA,
        _c(r'\b(?:AdministratorAccess|PowerUserAccess|IAMFullAccess)\b'),
        None,
    ),
    (
        'IAM-PUBLIC-PRINCIPAL',
        INFRA,
        _c(
            r'["\']?\b(?:Principal|AWS)["\']?\s*:\s*["\']\*["\']'
            r'|\bnew\s+(?:iam\.)?(?:AnyPrincipal|StarPrincipal)\('
            r'|\bidentifiers\s*=\s*\[\s*["\']\*["\']\s*\]',
        ),
        None,
    ),
    (
        'S3-PUBLIC',
        INFRA,
        _c(
            r'\bAccessControl["\']?\s*:\s*["\']?Public(?:Read|ReadWrite)\b'
            r'|\bacl["\']?\s*[:=]\s*["\']public-read'
            r'|\b(?:BlockPublicAcls|BlockPublicPolicy|IgnorePublicAcls|'
            r'RestrictPublicBuckets|block_public_acls|block_public_policy|'
            r'ignore_public_acls|restrict_public_buckets)["\']?\s*[:=]\s*'
            r'["\']?false\b'
            r'|\bpublicReadAccess\s*:\s*true\b'
            r'|\bBucketAccessControl\.PUBLIC_READ',
        ),
        None,
    ),
    (
        'APIGW-NO-AUTH',
        INFRA,
        _c(
            r'\bAuthorizationType["\']?\s*:\s*["\']?NONE\b'
            r'|\bauthorization(?:_type)?\s*=\s*["\']NONE["\']'
            r'|\b(?:AuthorizationType|FunctionUrlAuthType)\.NONE\b'
            r'|["\']?\bAuthType["\']?\s*:\s*["\']?NONE\b'
            r'|\bAuthorizer["\']?\s*:\s*["\']?NONE\b'
            r'|\bHttpNoneAuthorizer\b',
        ),
        None,
    ),
    (
        'IMDSV1-ALLOWED',
        INFRA,
        _c(
            r'\bHttpTokens["\']?\s*[:=]\s*["\']?optional'
            r'|\bhttp_tokens\s*=\s*["\']optional'
            r'|\brequireImdsv2\s*:\s*false',
        ),
        None,
    ),
    (
        'ENCRYPTION-DISABLED',
        INFRA,
        _c(
            r'\b(?:Encrypted|StorageEncrypted|SSEEnabled|encrypted|'
            r'storage_encrypted)["\']?\s*[:=]\s*["\']?false\b',
        ),
        None,
    ),
    (
        'PIPE-TO-SHELL',
        ANY,
        _c(r'\b(?:curl|wget)\b[^|\n]*\|\s*(?:sudo\s+)?(?:ba|z)?sh\b'),
        None,
    ),
    (
        'ACTION-UNPINNED',
        frozenset({IAC}),
        _c(
            r'\buses\s*:\s*["\']?[\w.-]+/[\w./-]+@'
            r'(?:main|master|latest|HEAD|dev|develop)\b',
        ),
        None,
    ),
    (
        'SCRIPT-NO-SRI',
        frozenset({HTML, JS}),
        _c(r'<script\b[^>]*\bsrc\s*=\s*["\']?(?:https?:)?//'),
        _c(r'\bintegrity\s*='),
    ),
)
LINE_RULES = tuple(LineRule(*spec) for spec in LINE_RULE_SPECS)

WEAK_RANDOM_CALL = _c(
    r'\brandom\.(?:random|randint|randrange|choice|choices|getrandbits|'
    r'sample)\(|\bMath\.random\(\)',
)
SECURITY_WORD = _c(
    r'token|secret|passw|otp|nonce|salt|session|api_?key|reset|csrf',
    re.IGNORECASE,
)
ACTION_KEYS = frozenset({'action', 'actions', 'notaction', 'not_actions'})
PRINCIPAL_KEYS = frozenset({'principal', 'aws', 'identifiers'})
KEY_LINE = _c(r'^\s*-?\s*["\']?([A-Za-z_]\w*)["\']?\s*[:=]\s*(.*)$')
STAR_ITEM = _c(r'^\s*-?\s*["\']\*["\']\s*,?\s*$')
INLINE_STAR_ACTION = _c(
    r'["\']?\b(?:Action|actions|NotAction)["\']?\s*[:=]\s*\[?\s*["\']\*["\']',
)
ACTION_ON_LINE = _c(r'["\']?\b(?:Action|actions|NotAction)["\']?\s*[:=]')
SERVICE_WILDCARD = _c(r'["\'][a-z0-9-]+:\*["\']|^\s*-\s*[a-z0-9-]+:\*\s*$')
# A value in a multi-line list, which KEY_LINE would misread as `s3: ...`.
LIST_ITEM = _c(r'^\s*-\s|^\s*["\'][^"\']*["\']\s*,?\s*$')

SECRET_TOKENS = (
    _c(r'\b(?:AKIA|ASIA)[0-9A-Z]{16}\b'),
    _c(r'-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----'),
    _c(r'\bxox[abprs]-[0-9A-Za-z-]{10,}'),
    _c(r'\bgh[pousr]_[A-Za-z0-9]{36}\b'),
    _c(r'\b(?:sk|rk)_live_[0-9A-Za-z]{10,}'),
)
CREDENTIAL_WORDS = (
    r'(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?key|'
    r'private[_-]?key|token|credential)'
)
SECRET_ASSIGNMENT = _c(
    rf'\b([\w-]*{CREDENTIAL_WORDS}[\w-]*)["\']?\s*[:=]\s*["\']([^"\'\s]{{8,}})["\']',
    re.IGNORECASE,
)
SECRET_BARE_VALUE = _c(
    rf'^\s*(?:export\s+)?([\w-]*{CREDENTIAL_WORDS}[\w-]*)\s*[:=]\s*'
    r'([^\s"\'#{}$!&*|>\[<]{8,})\s*$',
    re.IGNORECASE,
)
SECRET_FALLBACK = _c(
    r'(?:\bos\.environ\.get|\bos\.getenv)\(\s*["\']\w*(?:SECRET|PASSWORD|'
    r'TOKEN|KEY)\w*["\']\s*,\s*["\'][^"\']{6,}["\']'
    r'|\bprocess\.env\.\w*(?:SECRET|PASSWORD|TOKEN|KEY)\w*\s*(?:\|\||\?\?)'
    r'\s*["\'][^"\']{6,}["\']',
    re.IGNORECASE,
)
CREDENTIAL_NAME_SUFFIX_OK = _c(
    r'(?:name|arn|id|field|header|url|uri|path|env|var|type|length|ttl|'
    r'expiry|expires|endpoint|param|parameter|ref|key_?id|prefix)$',
    re.IGNORECASE,
)
PLACEHOLDER_VALUE = _c(
    r'^(?:\$\{|\{\{|%\(|arn:|https?://(?!\S*@)|<.*>$|(.)\1+$)'
    r'|example|placeholder|your[_-]|redacted|changeme_here|dummy|resolve:'
    r'|(?-i:^[a-z_.]+$|^[A-Z][A-Z0-9_]+$)',
    re.IGNORECASE,
)
MIN_SECRET_ENTROPY_LENGTH = 20

PY_SOURCE = _c(
    r'\brequest\.(?:args|form|json|values|data|files|cookies|headers|'
    r'query_params|path_params|get_json)\b'
    r'|\bevent\s*\[\s*["\'](?:body|queryStringParameters|pathParameters|'
    r'multiValueQueryStringParameters|headers)["\']'
    r'|\bevent\.get\(\s*["\'](?:body|queryStringParameters|pathParameters|'
    r'headers)["\']',
)
JS_SOURCE = _c(
    r'\breq\.(?:query|body|params|headers|cookies)\b'
    r'|\brequest\.(?:query|body|params)\b'
    r'|\bc\.req\.(?:query|param|json|header|parseBody)\b'
    r'|\bevent\.(?:queryStringParameters|pathParameters|body|headers)\b'
    r'|\bctx\.(?:query|params|request\.body)\b',
)
SANITIZER = _c(
    r'\bsecure_filename\(|\bbasename\(|\bint\(|\bNumber\(|\bparseInt\('
    r'|\bUUID\(|\burl_for\(|\bvalidate\w*\(|\ballow(?:ed|list)\w*'
    r'|\bALLOWED',
)
PY_ASSIGNMENT = _c(
    r'^\s*([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*)\s*(?::[^=]+)?=(?!=)\s*(.+)$',
)
JS_ASSIGNMENT = _c(
    r'^\s*(?:(?:const|let|var)\s+)?(\{[^}]*\}|\[[^\]]*\]|[A-Za-z_$][\w$]*)'
    r'\s*(?::[^=]+)?=(?![=>])\s*(.+)$',
)
SSRF_CALL = {
    PY: _c(
        r'\b(?:requests|httpx|session|client|http)\.'
        r'(?:get|post|put|patch|delete|head|request|stream)\((.*)'
        r'|\burlopen\((.*)|\burllib\.request\.Request\((.*)',
    ),
    JS: _c(
        r'(?<![\w.])(?:fetch|got|ky)\((.*)'
        r'|\baxios(?:\.(?:get|post|put|patch|delete|head|request))?\((.*)'
        r'|\bhttps?\.(?:get|request)\((.*)',
    ),
}
PATH_CALL = {
    PY: _c(r'(?<![\w.])(?:open|send_file|FileResponse|Path)\((.*)'),
    JS: _c(
        r'\b(?:readFile|readFileSync|createReadStream|sendFile|download|'
        r'unlink|unlinkSync|writeFile|writeFileSync)\((.*)',
    ),
}
REDIRECT_CALL = {
    PY: _c(r'(?<![\w.])(?:redirect|RedirectResponse)\((.*)'),
    JS: _c(r'\b(?:res|reply|c|ctx|response)\.redirect\((.*)'),
}


def file_kinds(path: Path) -> frozenset[str]:
    """Which rule families apply to a file, by name alone."""
    name = path.name
    suffix = path.suffix.lower()
    by_suffix = SUFFIX_KINDS.get(suffix)
    if by_suffix is not None and by_suffix:
        return by_suffix
    if name.startswith('Dockerfile'):
        return frozenset({SHELL})
    if name == '.env' or name.startswith('.env.'):
        return frozenset({ENV})
    if name.startswith('requirements') and suffix == '.txt':
        return frozenset({REQUIREMENTS})
    return frozenset()


def _finding(rule_id: str, path: str, line_no: int, text: str) -> Finding:
    rule = RULES[rule_id]
    return Finding(
        rule=rule.id,
        category=rule.category,
        severity=rule.severity,
        path=path,
        line=line_no,
        message=rule.message,
        fix=rule.fix,
        ref=rule.ref,
        cwe=rule.cwe,
        snippet=text.strip()[:SNIPPET_CHARS],
        api=rule.api,
    )


def _matches(
    pattern: re.Pattern[str],
    unless: re.Pattern[str] | None,
    text: str,
) -> bool:
    return bool(pattern.search(text)) and not (unless and unless.search(text))


def _line_rule_hits(
    kinds: frozenset[str],
    lines: list[str],
) -> Iterator[tuple[str, int]]:
    """(rule, 0-based line) for every pattern rule.

    A call or block opened at the end of a line (`execute(`, `except:`,
    `catch (e) {`) is also tried joined to the next line, and reported at
    the opening line -- but only when neither line matches on its own.
    """
    for line_rule in LINE_RULES:
        if not kinds & line_rule.kinds:
            continue
        pattern, unless = line_rule.pattern, line_rule.unless
        for index, line in enumerate(lines):
            if _matches(pattern, unless, line):
                yield line_rule.rule, index
                continue
            following = _next_line(lines, index)
            if (
                following
                and _opens_block(line)
                and not _matches(pattern, unless, following)
                and _matches(
                    pattern,
                    unless,
                    f'{line.rstrip()} {following.strip()}',
                )
            ):
                yield line_rule.rule, index


def _next_line(lines: list[str], index: int) -> str:
    return lines[index + 1] if index + 1 < len(lines) else ''


def _opens_block(line: str) -> bool:
    return line.rstrip().endswith(('(', '{', ':'))


def _weak_random_hits(lines: list[str]) -> Iterator[tuple[str, int]]:
    for index, line in enumerate(lines):
        if WEAK_RANDOM_CALL.search(line) and SECURITY_WORD.search(line):
            yield 'WEAK-RANDOM', index


EXEC_ALIAS = _c(
    r'\b([A-Za-z_$][\w$]*)\s*=\s*(?:\w+\.)?promisify\(\s*'
    r'(?:\w+\.)?exec\s*\)',
)
BUILT_STRING_ARG = r'\(\s*(?:`[^`]*\$\{|[^,)]*\+)'


def _exec_alias_hits(lines: list[str]) -> Iterator[tuple[str, int]]:
    """`const run = promisify(exec)` hides exec behind a new name."""
    aliases = {m.group(1) for line in lines for m in EXEC_ALIAS.finditer(line)}
    if not aliases:
        return
    names = '|'.join(re.escape(alias) for alias in sorted(aliases))
    call = re.compile(rf'(?<![\w.$])(?:{names}){BUILT_STRING_ARG}')
    for index, line in enumerate(lines):
        if call.search(line):
            yield 'COMMAND-SHELL', index


def _iam_context_hits(lines: list[str]) -> Iterator[tuple[str, int]]:
    """Wildcards in an Action/Principal list spread over several lines."""
    context: str | None = None
    for index, line in enumerate(lines):
        in_list = context in ACTION_KEYS | PRINCIPAL_KEYS
        key_match = (
            None if in_list and LIST_ITEM.match(line) else KEY_LINE.match(line)
        )
        if key_match:
            key = str(key_match.group(1)).lower()
            rest = str(key_match.group(2)).strip()
            context = key if rest in {'', '['} else None
            in_actions = key in ACTION_KEYS
        else:
            in_actions = context in ACTION_KEYS
        in_actions = in_actions or bool(ACTION_ON_LINE.search(line))
        if INLINE_STAR_ACTION.search(line) or (
            in_actions and not key_match and STAR_ITEM.match(line)
        ):
            yield 'IAM-WILDCARD-ACTION', index
        elif in_actions and SERVICE_WILDCARD.search(line):
            yield 'IAM-SERVICE-WILDCARD', index
        if (
            not key_match
            and context in PRINCIPAL_KEYS
            and STAR_ITEM.match(line)
        ):
            yield 'IAM-PUBLIC-PRINCIPAL', index


def _looks_like_secret(name: str, value: str) -> bool:
    if CREDENTIAL_NAME_SUFFIX_OK.search(name.rstrip('"\'')):
        return False
    if PLACEHOLDER_VALUE.search(value):
        return False
    return bool(re.search(r'\d', value)) or (
        len(value) >= MIN_SECRET_ENTROPY_LENGTH
    )


def _secret_hits(
    kinds: frozenset[str],
    lines: list[str],
) -> Iterator[tuple[str, int]]:
    bare_values_allowed = bool(kinds & {IAC, ENV})
    for index, line in enumerate(lines):
        if any(token.search(line) for token in SECRET_TOKENS):
            yield 'SECRET-LITERAL', index
            continue
        if SECRET_FALLBACK.search(line):
            yield 'SECRET-LITERAL', index
            continue
        candidates = [
            (match.group(1), match.group(2))
            for match in SECRET_ASSIGNMENT.finditer(line)
        ]
        bare = SECRET_BARE_VALUE.match(line) if bare_values_allowed else None
        if bare:
            candidates.append((bare.group(1), bare.group(2)))
        if any(_looks_like_secret(name, value) for name, value in candidates):
            yield 'SECRET-LITERAL', index


def _assigned_names(kind: str, target: str) -> list[str]:
    if kind == PY:
        return [name.strip() for name in target.split(',')]
    if target[0] in '{[':
        names = []
        for part in target.strip('{}[] ').split(','):
            name = part.split('=')[0].strip().lstrip('.')
            names.append(name.split(':')[-1].strip())
        return [name for name in names if name]
    return [target]


def _split_args(text: str) -> list[str]:
    """Top-level comma-separated arguments of a call, to its close paren."""
    args, depth, current = [], 0, []
    for char in text:
        if char in '([{':
            depth += 1
        elif char in ')]}':
            if depth == 0:
                break
            depth -= 1
        elif char == ',' and depth == 0:
            args.append(''.join(current).strip())
            current = []
            continue
        current.append(char)
    args.append(''.join(current).strip())
    return [arg for arg in args if arg]


def _mentions(text: str, tainted: set[str], source: re.Pattern[str]) -> bool:
    if source.search(text):
        return True
    return any(
        re.search(rf'(?<![\w.]){re.escape(n)}\b', text) for n in tainted
    )


def _starts_tainted(
    arg: str,
    tainted: set[str],
    source: re.Pattern[str],
) -> bool:
    """Whether the caller controls the start of a URL-shaped argument."""
    arg = re.sub(r'^\w+\s*=\s*(?!=)', '', arg)
    if source.match(arg):
        return True
    head = re.match(r'[A-Za-z_$][\w$]*', arg)
    if head and head.group(0) in tainted:
        return True
    interpolated = re.match(
        r'(?:f["\']|`)(?:https?://)?(?:\{|\$\{)([^}]*)\}',
        arg,
    )
    return bool(interpolated) and _mentions(
        interpolated.group(1),
        tainted,
        source,
    )


MAX_CALL_LINES = 10


def _closes(text: str) -> bool:
    depth = 0
    for char in text:
        depth += {'(': 1, ')': -1}.get(char, 0)
        if depth < 0:
            return True
    return False


def _call_args(
    match: re.Match[str],
    lines: list[str],
    index: int,
) -> list[str]:
    """Arguments of the call opened at `match`, even when wrapped."""
    rest = next(group for group in match.groups() if group is not None)
    following = lines[index + 1 : index + 1 + MAX_CALL_LINES]
    for line in following:
        if _closes(rest):
            break
        rest = f'{rest} {line.strip()}'
    return _split_args(rest)


def _taint_hits(kind: str, lines: list[str]) -> Iterator[tuple[str, int]]:
    """Request data reaching a URL, path or redirect within one file.

    Deliberately shallow: assignments are followed top to bottom in one
    file, and a sanitizer anywhere on the right-hand side clears the name.
    """
    source = PY_SOURCE if kind == PY else JS_SOURCE
    assignment = PY_ASSIGNMENT if kind == PY else JS_ASSIGNMENT
    tainted: set[str] = set()
    for index, line in enumerate(lines):
        # `name=value,` inside a wrapped call is a keyword argument.
        is_kwarg = line.rstrip().endswith(',')
        assigned = None if is_kwarg else assignment.match(line)
        if assigned:
            names = _assigned_names(kind, assigned.group(1))
            rhs = assigned.group(2)
            if _mentions(rhs, tainted, source) and not SANITIZER.search(rhs):
                tainted.update(names)
            else:
                tainted.difference_update(names)

        ssrf = SSRF_CALL[kind].search(line)
        if ssrf:
            args = _call_args(ssrf, lines, index)
            url_args = args[:1] + [a for a in args if a.startswith('url=')]
            if '.request(' in line:
                url_args = args[:2]
            if any(_starts_tainted(a, tainted, source) for a in url_args):
                yield 'SSRF-USER-URL', index

        path = PATH_CALL[kind].search(line)
        if path:
            args = _call_args(path, lines, index)
            first = args[0] if args else ''
            if _mentions(first, tainted, source) and not SANITIZER.search(
                first,
            ):
                yield 'PATH-USER-INPUT', index

        redirect = REDIRECT_CALL[kind].search(line)
        if redirect and any(
            _starts_tainted(a, tainted, source)
            for a in _call_args(redirect, lines, index)
        ):
            yield 'REDIRECT-USER-INPUT', index


NO_DEFAULT_TIMEOUT_CALL = _c(
    r'(?<![\w.])requests\.(?:get|post|put|patch|delete|head|options|request)'
    r'\((.*)'
    r'|(?<![\w.\'"])(?:(?:urllib\.)?request\.)?urlopen\((.*)',
)
URLOPEN_TIMEOUT_POSITION = 3


def _outbound_timeout_hits(lines: list[str]) -> Iterator[tuple[str, int]]:
    """Python calls whose library default is to wait forever."""
    for index, line in enumerate(lines):
        call = NO_DEFAULT_TIMEOUT_CALL.search(line)
        if not call:
            continue
        args = _call_args(call, lines, index)
        if any(
            re.match(r'timeout\s*=\s*(?!None\b)|\*\*', arg) for arg in args
        ):
            continue
        if 'urlopen(' in line and len(args) >= URLOPEN_TIMEOUT_POSITION:
            continue
        yield 'OUTBOUND-NO-TIMEOUT', index


UNPINNED_NPM = _c(
    r'^(?:\*|x|latest|>.*|https?:.*|git.*|github:.*|[\w-]+/[\w.-]+(?:#.*)?)$',
)
NPM_DEPENDENCY_SECTIONS = (
    'dependencies',
    'devDependencies',
    'optionalDependencies',
)


def _package_json_hits(lines: list[str]) -> Iterator[tuple[str, int]]:
    try:
        manifest = json.loads('\n'.join(lines))
    except ValueError:
        return
    if not isinstance(manifest, dict):
        return
    for section in NPM_DEPENDENCY_SECTIONS:
        deps = manifest.get(section)
        if not isinstance(deps, dict):
            continue
        start = _line_of(lines, rf'"{section}"\s*:', 0)
        for name, spec in deps.items():
            if not isinstance(spec, str) or not UNPINNED_NPM.match(
                spec.strip() or '*',
            ):
                continue
            yield (
                'DEPENDENCY-UNPINNED',
                _line_of(
                    lines,
                    rf'"{re.escape(name)}"\s*:',
                    start + 1,
                    fallback=start,
                ),
            )


def _line_of(
    lines: list[str],
    pattern: str,
    start: int,
    fallback: int = 0,
) -> int:
    needle = re.compile(pattern)
    return next(
        (i for i in range(start, len(lines)) if needle.search(lines[i])),
        fallback,
    )


PY_TRIPLE_F_STRING = _c(r'\bf("""|\'\'\')')
JS_OPEN_TEMPLATE = _c(r'(?<![\w$.])`')
MAX_STRING_LINES = 30


def _string_body(lines: list[str], index: int, closer: str) -> str:
    """Text of a string literal opened on `index` and closed later."""
    body = []
    for line in lines[index + 1 : index + 1 + MAX_STRING_LINES]:
        if closer in line:
            body.append(line.split(closer)[0])
            break
        body.append(line)
    return '\n'.join(body)


def _multiline_sql_hits(
    kind: str,
    lines: list[str],
) -> Iterator[tuple[str, int]]:
    """SQL in an f-string or template literal that spans several lines."""
    sql = re.compile(rf'^\s*{SQL_START}')
    for index, line in enumerate(lines):
        if kind == PY:
            opened = PY_TRIPLE_F_STRING.search(line)
            if not opened or line.count(opened.group(1)) != 1:
                continue
            tail = line[opened.end() :]
            body = f'{tail}\n{_string_body(lines, index, opened.group(1))}'
            interpolated = '{' in body
        else:
            if line.count('`') % 2 == 0 or not JS_OPEN_TEMPLATE.search(line):
                continue
            tail = line[line.rindex('`') + 1 :]
            body = f'{tail}\n{_string_body(lines, index, "`")}'
            interpolated = '${' in body
        if interpolated and sql.search(body.lstrip('\n')):
            yield 'SQL-INTERPOLATION', index


def _requirements_hits(lines: list[str]) -> Iterator[tuple[str, int]]:
    for index, raw in enumerate(lines):
        line = raw.split(' #')[0].split(';')[0].strip()
        if not line or line.startswith(('#', '-')):
            continue
        if '==' not in line:
            yield 'DEPENDENCY-UNPINNED', index


def scan_text(path: str, text: str) -> list[Finding]:
    """Every rule hit in one file's text, in line order."""
    lines = text.splitlines()
    kinds = file_kinds(Path(path))
    hits: list[tuple[str, int]] = []
    hits.extend(_line_rule_hits(kinds, lines))
    hits.extend(_secret_hits(kinds, lines))
    if kinds & CODE:
        hits.extend(_weak_random_hits(lines))
        if JS in kinds:
            hits.extend(_exec_alias_hits(lines))
        else:
            hits.extend(_outbound_timeout_hits(lines))
        kind = PY if PY in kinds else JS
        hits.extend(_taint_hits(kind, lines))
        hits.extend(_multiline_sql_hits(kind, lines))
    if kinds & INFRA:
        hits.extend(_iam_context_hits(lines))
    if Path(path).name == 'package.json':
        hits.extend(_package_json_hits(lines))
    if REQUIREMENTS in kinds:
        hits.extend(_requirements_hits(lines))

    findings: dict[tuple[str, int], Finding] = {}
    for rule_id, index in hits:
        line = lines[index] if index < len(lines) else ''
        if SUPPRESS in line or (
            _opens_block(line) and SUPPRESS in _next_line(lines, index)
        ):
            continue
        finding = _finding(rule_id, path, index + 1, line)
        if rule_id == 'SECRET-LITERAL':
            finding = replace(finding, snippet=_mask_secrets(finding.snippet))
            if kinds & {IAC, ENV}:
                finding = _as_config_secret(finding)
        findings.setdefault((rule_id, index), finding)
    return sorted(findings.values(), key=lambda f: (f.line, f.rule))


MASK_VISIBLE = 4
QUOTED_VALUE = _c(r'(["\'])([^"\']{6,})\1')
BARE_VALUE = _c(r'([:=]\s*)([^\s"\'#,;]{6,})')


def _mask(value: str) -> str:
    return f'{value[:MASK_VISIBLE]}****'


def _mask_secrets(snippet: str) -> str:
    """Keep the name and a prefix; the value never reaches the output."""
    masked = QUOTED_VALUE.sub(
        lambda m: f'{m.group(1)}{_mask(m.group(2))}{m.group(1)}',
        snippet,
    )
    masked = BARE_VALUE.sub(
        lambda m: f'{m.group(1)}{_mask(m.group(2))}',
        masked,
    )
    for token in SECRET_TOKENS:
        masked = token.sub(lambda m: _mask(m.group(0)), masked)
    return masked


def _as_config_secret(finding: Finding) -> Finding:
    """A credential in a template or .env is a config file, not code."""
    return replace(
        finding,
        category=A02,
        cwe='CWE-260',
        message=(
            'credential in a configuration file or template '
            '(e.g. a plaintext Lambda environment variable)'
        ),
    )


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
        if path.is_file():
            yield path


def _scannable(path: Path) -> bool:
    if path.name in SKIPPED_FILES or path.name.endswith('.min.js'):
        return False
    if path.name in {'package.json', 'pyproject.toml'}:
        return True
    return bool(file_kinds(path))


def _read(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        return path.read_text(errors='replace')
    except OSError:
        return None


def _has_lockfile(manifest: Path, names: Sequence[str]) -> bool:
    """A lockfile beside the manifest or above it, up to the repo top.

    Outside a git repo only the manifest's own directory counts: climbing
    to / would let any stray lockfile in a parent vouch for this one.
    """
    manifest = manifest.resolve()
    chain = [manifest.parent]
    for directory in (manifest.parent, *manifest.parent.parents):
        if (directory / '.git').exists():
            chain = [
                manifest.parent,
                *manifest.parent.parents[
                    : len(manifest.parent.parts) - len(directory.parts)
                ],
            ]
            break
    return any((d / name).exists() for d in chain for name in names)


def _declares_python_dependencies(text: str) -> bool:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return False
    project = data.get('project', {})
    poetry = data.get('tool', {}).get('poetry', {}).get('dependencies', {})
    return bool(project.get('dependencies')) or any(
        name != 'python' for name in poetry
    )


AWS_IAC = _c(
    r'\bAWS::\w+::\w+|resource\s+"aws_\w+"|aws-cdk-lib|\bprovider:\s*aws\b',
)
AWS_ALARM = _c(
    r'AWS::CloudWatch::Alarm|aws_cloudwatch_metric_alarm'
    r'|\bnew\s+(?:cloudwatch\.)?Alarm\(|\.createAlarm\(',
)
AWS_TRAIL = _c(r'AWS::CloudTrail::Trail|aws_cloudtrail\b|cloudtrail\.Trail\(')
AWS_API = _c(
    r'AWS::Serverless::(?:Http)?Api\b|AWS::ApiGateway(?:V2)?::(?:RestApi|Api)\b'
    r'|\baws_api_gateway_rest_api\b|\baws_apigatewayv2_api\b'
    r'|(?<![\w$])(?:\w+\.)?(?:RestApi|LambdaRestApi|HttpApi|SpecRestApi)\('
    r'|^\s+Type:\s*(?:Http)?Api\s*$',
    re.MULTILINE,
)
AWS_THROTTLE = _c(
    r'\b[Tt]hrottling(?:Burst|Rate)Limit\b|\bthrottling_(?:burst|rate)_limit\b'
    r'|\bthrottle_settings\b|\bthrottle\s*:\s*\{'
    r'|AWS::ApiGateway::UsagePlan\b|\baws_api_gateway_usage_plan\b'
    r'|\baddUsagePlan\(|\bUsagePlan\('
    r'|AWS::WAFv2::|\baws_wafv2_|\bwafv2\.Cfn|\bRateBasedStatement\b'
    r'|\brate_based_statement\b',
)


def scan_paths(paths: Sequence[Path]) -> Report:
    """Scan files and directories; directories respect .gitignore."""
    report = Report()
    seen: set[Path] = set()
    saw_aws = saw_alarm = saw_trail = saw_api = saw_throttle = False
    # Alarms usually live in a file a diff didn't touch, so the note is
    # only trustworthy when a whole directory was read.
    whole_directory = any(target.is_dir() for target in paths)
    for target in paths:
        if not target.exists():
            msg = f'no such path: {target}'
            raise OwaspReviewError(msg)
        files = _walk(target) if target.is_dir() else iter([target])
        for path in files:
            resolved = path.resolve()
            if resolved in seen or (target.is_dir() and not _scannable(path)):
                continue
            seen.add(resolved)
            text = _read(path)
            if text is None:
                continue
            report.files_scanned += 1
            shown = str(path)
            report.findings.extend(scan_text(shown, text))
            report.findings.extend(_lockfile_findings(path, text))
            saw_aws = saw_aws or bool(AWS_IAC.search(text))
            saw_alarm = saw_alarm or bool(AWS_ALARM.search(text))
            saw_trail = saw_trail or bool(AWS_TRAIL.search(text))
            saw_api = saw_api or bool(AWS_API.search(text))
            saw_throttle = saw_throttle or bool(AWS_THROTTLE.search(text))
    if whole_directory and saw_aws and not saw_alarm:
        report.notes.append(_logging_note(trail=saw_trail))
    if whole_directory and saw_api and not saw_throttle:
        report.notes.append(RATE_LIMIT_NOTE)
    return report


def _lockfile_findings(path: Path, text: str) -> list[Finding]:
    if path.name == 'package.json':
        missing = not _has_lockfile(path, NPM_LOCKFILES)
    elif path.name == 'pyproject.toml':
        missing = _declares_python_dependencies(text) and not _has_lockfile(
            path,
            PYTHON_LOCKFILES,
        )
    else:
        return []
    return [_finding('LOCKFILE-MISSING', str(path), 1, '')] if missing else []


def _logging_note(*, trail: bool) -> str:
    missing = 'no CloudWatch alarm' + ('' if trail else ' or CloudTrail trail')
    return (
        f'A09:2025: AWS infrastructure is defined here with {missing}. '
        'Confirm an org-level trail exists and that something alarms on '
        'Lambda errors, API 4xx/5xx spikes and auth failures. '
        f'{CATEGORY_URLS[A09]}'
    )


def _risk_id(name: str) -> str:
    """`A06:2025 Insecure Design` -> `A06:2025`."""
    return name.split(' ', 1)[0]


RATE_LIMIT_NOTE = (
    f'{API4} / {_risk_id(A06)}: an API Gateway API is defined here with no '
    'throttling, usage plan or WAF rate-based rule. Account-level defaults '
    '(10,000 rps) are not a per-client limit: set stage or route throttling, '
    'and stricter limits on login, OTP and other costly routes. '
    f'{API_URLS[API4]}'
)


def _severity_rank(severity: str) -> int:
    return SEVERITIES.index(severity)


def filter_report(report: Report, min_severity: str) -> Report:
    """Drop findings below a severity floor; notes always stay."""
    floor = _severity_rank(min_severity)
    return Report(
        findings=[
            f for f in report.findings if _severity_rank(f.severity) <= floor
        ],
        notes=report.notes,
        files_scanned=report.files_scanned,
    )


def _group_of(finding: Finding, *, by_api: bool) -> str:
    if not by_api:
        return finding.category
    return finding.api or NOT_IN_API_TOP10


def _heading(group: str) -> str:
    url = API_URLS.get(group)
    return f'{group}  {url}' if url is not None and url else group


def render(report: Report, *, by_api: bool = False) -> str:
    """Human-readable report, grouped by 2025 or API 2023 category."""
    groups = [*API_URLS, NOT_IN_API_TOP10] if by_api else list(CATEGORY_URLS)
    lines: list[str] = []
    for group in groups:
        found = sorted(
            (
                f
                for f in report.findings
                if _group_of(f, by_api=by_api) == group
            ),
            key=lambda f: (_severity_rank(f.severity), f.path, f.line),
        )
        if not found:
            continue
        lines.append(_heading(group))
        for finding in found:
            category_suffix = (
                f' [{_risk_id(finding.category)}]' if by_api else ''
            )
            lines.append(
                f'  {finding.severity.upper():<6} '
                f'{finding.path}:{finding.line}  {finding.rule}'
                f'{category_suffix}  '
                f'{finding.message} ({finding.cwe})',
            )
            if finding.snippet:
                lines.append(f'         > {finding.snippet}')
            lines.append(f'         fix: {finding.fix}')
            lines.append(f'         ref: {finding.ref}')
        lines.append('')
    if report.notes:
        lines.append('NOTES')
        lines.extend(f'  {note}' for note in report.notes)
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
            'notes': report.notes,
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
        prog='owasp-review',
        description=(
            'Greppable OWASP Top 10:2025 checks over files or directories. '
            'Hits are leads with a category, file:line and fix; the '
            'owasp-review playbook does the reading.'
        ),
        epilog=(
            'Diff only: git diff --name-only --diff-filter=d main... | '
            'xargs -r owasp-review'
        ),
    )
    parser.add_argument(
        '--version',
        action='version',
        version=f'owasp-review {version()}',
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
    parser.add_argument(
        '--api',
        action='store_true',
        dest='by_api',
        help='group by OWASP API Security Top 10 (2023) risk instead of '
        'the 2025 web list',
    )
    args = parser.parse_args(argv)

    try:
        report = filter_report(scan_paths(args.paths), args.min_severity)
    except OwaspReviewError as error:
        print(f'owasp-review: {error}', file=sys.stderr)
        return EXIT_UNUSABLE

    print(
        as_json(report)
        if args.as_json
        else render(report, by_api=args.by_api),
        end='',
    )
    if report.files_scanned == 0:
        print(
            'owasp-review: nothing scannable (no .py/.ts/.js, IaC, '
            'manifest or HTML files) under the given paths',
            file=sys.stderr,
        )
        return EXIT_UNUSABLE
    return EXIT_FINDINGS if report.findings else EXIT_OK


if __name__ == '__main__':
    sys.exit(main())
