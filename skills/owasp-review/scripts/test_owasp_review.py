"""Rule tests for the owasp-review checker."""

from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING

import pytest

from owasp_review_cli import (
    EXIT_FINDINGS,
    EXIT_OK,
    EXIT_UNUSABLE,
    RULES,
    Rule,
    main,
    scan_paths,
    scan_text,
)

if TYPE_CHECKING:
    from pathlib import Path

# Assembled from pieces so this repo's own secret scanner skips the fixtures.
FAKE_TOKEN = 'abcd1234' + 'efgh5678'


def rules_hit(filename: str, text: str) -> set[str]:
    return {finding.rule for finding in scan_text(filename, text)}


@pytest.mark.parametrize(
    ('filename', 'text', 'rule'),
    [
        # A05 Injection: SQL
        (
            'db.py',
            'cur.execute(f"SELECT * FROM users WHERE id = {user_id}")\n',
            'SQL-INTERPOLATION',
        ),
        (
            'db.py',
            'cur.execute("SELECT * FROM t WHERE id = %s" % user_id)\n',
            'SQL-INTERPOLATION',
        ),
        (
            'db.py',
            'cur.execute("SELECT * FROM t WHERE id = " + user_id)\n',
            'SQL-INTERPOLATION',
        ),
        (
            'db.py',
            'cur.execute("SELECT * FROM t WHERE id = {}".format(uid))\n',
            'SQL-INTERPOLATION',
        ),
        (
            'db.py',
            'query = f"SELECT * FROM orders WHERE owner = \'{name}\'"\n',
            'SQL-INTERPOLATION',
        ),
        (
            'db.py',
            'cur.execute(\n    f"DELETE FROM t WHERE id = {item_id}"\n)\n',
            'SQL-INTERPOLATION',
        ),
        (
            'db.ts',
            'await pool.query(`SELECT * FROM users WHERE id = ${id}`);\n',
            'SQL-INTERPOLATION',
        ),
        (
            'db.ts',
            'const q = "SELECT * FROM users WHERE id = " + req.params.id;\n',
            'SQL-INTERPOLATION',
        ),
        (
            'db.ts',
            'await prisma.$queryRawUnsafe(`SELECT * FROM t WHERE a=${a}`);\n',
            'SQL-INTERPOLATION',
        ),
        (
            'ddb.py',
            (
                'client.execute_statement(Statement=f"SELECT * FROM t WHERE '
                "pk='{pk}'\")\n"
            ),
            'SQL-INTERPOLATION',
        ),
        (
            'ddb.py',
            'table.scan(FilterExpression=f"owner = {owner}")\n',
            'DYNAMO-EXPRESSION-INTERPOLATION',
        ),
        # A05 Injection: OS command and code
        (
            'run.py',
            'subprocess.run(f"convert {name} out.png", shell=True)\n',
            'COMMAND-SHELL',
        ),
        ('run.py', 'os.system("ping " + host)\n', 'COMMAND-SHELL'),
        (
            'run.ts',
            'exec(`convert ${file} out.png`, cb);\n',
            'COMMAND-SHELL',
        ),
        ('run.ts', 'execSync("ls " + dir);\n', 'COMMAND-SHELL'),
        (
            'run.ts',
            (
                'const run = promisify(exec);\n'
                'await run(`convert uploads/${file} thumbs/${file}`);\n'
            ),
            'COMMAND-SHELL',
        ),
        (
            'run.ts',
            (
                'const sh = util.promisify(child_process.exec);\n'
                'await sh("rm -rf " + dir);\n'
            ),
            'COMMAND-SHELL',
        ),
        ('calc.py', 'result = eval(expression)\n', 'CODE-EVAL'),
        ('calc.ts', 'const f = new Function("a", body);\n', 'CODE-EVAL'),
        # A05 Injection: XSS
        (
            'View.tsx',
            '<div dangerouslySetInnerHTML={{ __html: bio }} />\n',
            'XSS-SINK',
        ),
        ('view.ts', 'el.innerHTML = message;\n', 'XSS-SINK'),
        (
            'views.py',
            'return render_template_string(f"<h1>{name}</h1>")\n',
            'XSS-SINK',
        ),
        ('page.html', '<p>{{ bio | safe }}</p>\n', 'XSS-SINK'),
        # A08 Integrity: deserialization
        ('load.py', 'obj = pickle.loads(blob)\n', 'UNSAFE-DESERIALIZATION'),
        (
            'load.py',
            'cfg = yaml.load(body, Loader=yaml.Loader)\n',
            'UNSAFE-DESERIALIZATION',
        ),
        ('load.py', 'cfg = yaml.load(body)\n', 'UNSAFE-DESERIALIZATION'),
        ('load.py', 'o = jsonpickle.decode(raw)\n', 'UNSAFE-DESERIALIZATION'),
        # A02 Misconfiguration: XXE
        (
            'xml.py',
            'parser = etree.XMLParser(resolve_entities=True)\n',
            'XXE-PARSER',
        ),
        # A04 Crypto
        ('client.py', 'requests.get(url, verify=False)\n', 'TLS-NO-VERIFY'),
        (
            'client.ts',
            'new https.Agent({ rejectUnauthorized: false });\n',
            'TLS-NO-VERIFY',
        ),
        (
            'client.ts',
            "process.env.NODE_TLS_REJECT_UNAUTHORIZED = '0';\n",
            'TLS-NO-VERIFY',
        ),
        (
            'hash.py',
            'digest = hashlib.md5(password).hexdigest()\n',
            'WEAK-HASH',
        ),
        ('hash.py', 'h = hashlib.sha1(data)\n', 'WEAK-HASH'),
        (
            'hash.ts',
            "createHash('md5').update(pw).digest('hex');\n",
            'WEAK-HASH',
        ),
        ('enc.py', 'c = AES.new(key, AES.MODE_ECB)\n', 'WEAK-CIPHER'),
        (
            'enc.ts',
            "crypto.createCipheriv('aes-128-ecb', key, null);\n",
            'WEAK-CIPHER',
        ),
        ('handler.py', '    print(json.dumps(event))\n', 'LOG-SENSITIVE'),
        (
            'tok.py',
            'reset_token = "".join(random.choice(chars) for _ in range(20))\n',
            'WEAK-RANDOM',
        ),
        (
            'tok.ts',
            'const sessionId = Math.random().toString(36);\n',
            'WEAK-RANDOM',
        ),
        # A07 Authentication
        (
            'auth.py',
            'jwt.decode(tok, options={"verify_signature": False})\n',
            'JWT-NO-VERIFY',
        ),
        (
            'auth.py',
            'jwt.decode(tok, key, algorithms=["none"])\n',
            'JWT-NO-VERIFY',
        ),
        (
            'auth.ts',
            'const claims = jwt.decode(token);\n',
            'JWT-NO-VERIFY',
        ),
        # A02 Misconfiguration: app settings
        ('app.py', 'app.run(host="0.0.0.0", debug=True)\n', 'DEBUG-ENABLED'),
        ('settings.py', 'DEBUG = True\n', 'DEBUG-ENABLED'),
        (
            'main.py',
            'app.add_middleware(CORSMiddleware, allow_origins=["*"])\n',
            'CORS-WILDCARD',
        ),
        (
            'server.ts',
            "app.use(cors({ origin: '*', credentials: true }));\n",
            'CORS-WILDCARD',
        ),
        (
            'server.ts',
            'app.use(cors({ origin: true, credentials: true }));\n',
            'CORS-WILDCARD',
        ),
        (
            'views.py',
            'resp.set_cookie("session", sid, httponly=False)\n',
            'COOKIE-FLAGS',
        ),
        (
            'server.ts',
            "res.cookie('sid', sid, { secure: false });\n",
            'COOKIE-FLAGS',
        ),
        # A10 Exceptional conditions
        (
            'svc.py',
            'try:\n    go()\nexcept Exception:\n    pass\n',
            'SWALLOWED-ERROR',
        ),
        ('svc.py', 'try:\n    go()\nexcept:\n    pass\n', 'SWALLOWED-ERROR'),
        ('svc.ts', 'try { go(); } catch (e) {}\n', 'SWALLOWED-ERROR'),
        (
            'api.py',
            'return {"error": traceback.format_exc()}, 500\n',
            'ERROR-DETAIL-LEAK',
        ),
        (
            'api.ts',
            'res.status(500).json({ error: err.stack });\n',
            'ERROR-DETAIL-LEAK',
        ),
        # A09 Logging
        (
            'auth.py',
            'logger.info(f"login for {user} with password {password}")\n',
            'LOG-SENSITIVE',
        ),
        (
            'auth.ts',
            'console.log(`issued token ${token}`);\n',
            'LOG-SENSITIVE',
        ),
        (
            'h.py',
            'logger.info(f"search {request.args.get(\'q\')}")\n',
            'LOG-INJECTION',
        ),
        # A07 / A02 Secrets
        (
            'config.py',
            'AWS_ACCESS_KEY_ID = "AKIAIOSFODNN7EXAMPLE"\n',
            'SECRET-LITERAL',
        ),
        (
            'config.ts',
            f'const JWT_SECRET = "{FAKE_TOKEN}";\n',
            'SECRET-LITERAL',
        ),
        (
            'config.ts',
            'const secret = process.env.JWT_SECRET || "dev-secret-123";\n',
            'SECRET-LITERAL',
        ),
        (
            'config.py',
            f'key = os.environ.get("API_KEY", "{FAKE_TOKEN}")\n',
            'SECRET-LITERAL',
        ),
        (
            'key.pem.ts',
            'const k = `-----BEGIN RSA PRIVATE KEY-----\n',
            'SECRET-LITERAL',
        ),
        (
            'template.yaml',
            'Environment:\n  Variables:\n    DB_PASSWORD: hunter2hunter2\n',
            'SECRET-LITERAL',
        ),
        # A01 / AWS IAM
        (
            'policy.json',
            '{"Effect": "Allow", "Action": "*", "Resource": "*"}\n',
            'IAM-WILDCARD-ACTION',
        ),
        (
            'template.yaml',
            'Statement:\n  - Effect: Allow\n    Action: "*"\n',
            'IAM-WILDCARD-ACTION',
        ),
        (
            'template.yaml',
            'Statement:\n  - Effect: Allow\n    Action:\n      - "*"\n',
            'IAM-WILDCARD-ACTION',
        ),
        (
            'main.tf',
            '  actions   = ["*"]\n',
            'IAM-WILDCARD-ACTION',
        ),
        (
            'stack.ts',
            "new iam.PolicyStatement({ actions: ['*'], resources: ['*'] });\n",
            'IAM-WILDCARD-ACTION',
        ),
        (
            'policy.json',
            '{"Action": ["dynamodb:*"], "Resource": "*"}\n',
            'IAM-SERVICE-WILDCARD',
        ),
        (
            'template.yaml',
            (
                '      ManagedPolicyArns:\n'
                '        - arn:aws:iam::aws:policy/AdministratorAccess\n'
            ),
            'IAM-ADMIN-POLICY',
        ),
        (
            'bucket-policy.json',
            '{"Effect": "Allow", "Principal": "*", "Action": "s3:Get"}\n',
            'IAM-PUBLIC-PRINCIPAL',
        ),
        (
            'stack.ts',
            'bucket.grantRead(new iam.AnyPrincipal());\n',
            'IAM-PUBLIC-PRINCIPAL',
        ),
        # A02 / AWS public S3
        (
            'template.yaml',
            '      AccessControl: PublicRead\n',
            'S3-PUBLIC',
        ),
        (
            'main.tf',
            '  block_public_acls       = false\n',
            'S3-PUBLIC',
        ),
        (
            'stack.ts',
            'new s3.Bucket(this, "B", { publicReadAccess: true });\n',
            'S3-PUBLIC',
        ),
        # A07 / AWS missing authorizer
        (
            'template.yaml',
            '      AuthorizationType: NONE\n',
            'APIGW-NO-AUTH',
        ),
        (
            'main.tf',
            '  authorization = "NONE"\n',
            'APIGW-NO-AUTH',
        ),
        (
            'stack.ts',
            'fn.addFunctionUrl({ authType: FunctionUrlAuthType.NONE });\n',
            'APIGW-NO-AUTH',
        ),
        (
            'template.json',
            '"AuthType": "NONE"\n',
            'APIGW-NO-AUTH',
        ),
        # A01 / AWS IMDSv1 (SSRF amplifier)
        ('main.tf', '    http_tokens = "optional"\n', 'IMDSV1-ALLOWED'),
        # A04 / AWS encryption off
        (
            'template.yaml',
            '      StorageEncrypted: false\n',
            'ENCRYPTION-DISABLED',
        ),
        # A03 / A08 supply chain
        (
            'Dockerfile',
            'RUN curl -fsSL https://get.example.sh | bash\n',
            'PIPE-TO-SHELL',
        ),
        (
            '.github/workflows/ci.yml',
            '      - uses: some-org/deploy-action@main\n',
            'ACTION-UNPINNED',
        ),
        (
            'index.html',
            '<script src="https://cdn.example.com/lib.js"></script>\n',
            'SCRIPT-NO-SRI',
        ),
        (
            'package.json',
            '{"dependencies": {\n  "left-pad": "*"\n}}\n',
            'DEPENDENCY-UNPINNED',
        ),
        (
            'package.json',
            '{"dependencies": {\n  "lodash": "latest"\n}}\n',
            'DEPENDENCY-UNPINNED',
        ),
        ('requirements.txt', 'requests>=2.0\n', 'DEPENDENCY-UNPINNED'),
        ('requirements.txt', 'boto3\n', 'DEPENDENCY-UNPINNED'),
    ],
)
def test_rule_fires(filename: str, text: str, rule: str) -> None:
    assert rule in rules_hit(filename, text)


@pytest.mark.parametrize(
    ('filename', 'text'),
    [
        ('db.py', 'cur.execute("SELECT * FROM t WHERE id = %s", (uid,))\n'),
        ('db.py', 'query = f"Hello {name}"\n'),
        (
            'db.ts',
            'await pool.query("SELECT * FROM t WHERE id = $1", [id]);\n',
        ),
        ('db.ts', 'await prisma.$queryRaw`SELECT * FROM t WHERE a=${a}`;\n'),
        (
            'ddb.py',
            'table.query(KeyConditionExpression=Key("pk").eq(pk))\n',
        ),
        ('run.py', 'subprocess.run(["convert", name, "out.png"])\n'),
        ('run.ts', 'execFile("convert", [file, "out.png"], cb);\n'),
        ('run.ts', 'const re = /x/; regex.exec(text);\n'),
        ('calc.py', 'value = ast.literal_eval(text)\n'),
        ('load.py', 'cfg = yaml.safe_load(body)\n'),
        ('load.py', 'cfg = yaml.load(body, Loader=yaml.SafeLoader)\n'),
        ('hash.py', 'etag = hashlib.md5(data, usedforsecurity=False)\n'),
        ('hash.py', 'h = hashlib.sha256(data)\n'),
        ('tok.py', 'reset_token = secrets.token_urlsafe(32)\n'),
        ('shuffle.py', 'random.shuffle(cards)\n'),
        (
            'auth.py',
            'jwt.decode(tok, key, algorithms=["RS256"], audience=A)\n',
        ),
        ('auth.ts', 'const claims = jwt.verify(token, key);\n'),
        ('app.py', 'app.run(debug=os.environ.get("FLASK_DEBUG") == "1")\n'),
        (
            'main.py',
            (
                'app.add_middleware(CORSMiddleware, '
                'allow_origins=["https://app.example.com"])\n'
            ),
        ),
        ('svc.py', 'try:\n    go()\nexcept KeyError:\n    return None\n'),
        ('svc.ts', 'try { go(); } catch (e) { log(e); throw e; }\n'),
        ('auth.py', 'logger.warning("invalid token for user %s", user_id)\n'),
        ('auth.ts', 'console.log("token refreshed");\n'),
        ('config.py', 'DB_PASSWORD = os.environ["DB_PASSWORD"]\n'),
        ('config.py', 'PASSWORD_FIELD = "password_hash"\n'),
        ('config.py', 'SECRET_ARN = "arn:aws:secretsmanager:us-east-1:1:x"\n'),
        ('config.ts', 'const token = await getSecret("prod/api-token");\n'),
        (
            'template.yaml',
            'DB_PASSWORD: "{{resolve:secretsmanager:prod/db:SecretString}}"\n',
        ),
        ('template.yaml', '    DB_SECRET_NAME: prod/db-credentials-2\n'),
        (
            'policy.json',
            '{"Action": ["s3:GetObject"], "Resource": "arn:aws:s3:::b/*"}\n',
        ),
        ('template.yaml', '      AuthorizationType: COGNITO_USER_POOLS\n'),
        ('main.tf', '  block_public_acls       = true\n'),
        ('main.tf', '    http_tokens = "required"\n'),
        ('.github/workflows/ci.yml', '      - uses: actions/checkout@v6\n'),
        (
            'index.html',
            (
                '<script src="https://cdn.example.com/lib.js" '
                'integrity="sha384-abc" crossorigin="anonymous"></script>\n'
            ),
        ),
        ('index.html', '<script src="/static/app.js"></script>\n'),
        ('package.json', '{"dependencies": {\n  "lodash": "^4.17.21"\n}}\n'),
        ('requirements.txt', 'requests==2.32.3\n# comment\n-r base.txt\n'),
        (
            'db.py',
            (
                'cur.execute(f"SELECT * FROM t WHERE id = {uid}")'
                '  # owasp-review: ignore\n'
            ),
        ),
    ],
)
def test_clean_code_has_no_findings(filename: str, text: str) -> None:
    assert rules_hit(filename, text) == set()


@pytest.mark.parametrize(
    ('filename', 'text', 'rule'),
    [
        (
            'handler.py',
            (
                'def handler(event, context):\n'
                '    url = event["queryStringParameters"]["url"]\n'
                '    return requests.get(url, timeout=5).text\n'
            ),
            'SSRF-USER-URL',
        ),
        (
            'app.py',
            (
                '@app.get("/fetch")\n'
                'def fetch():\n'
                '    body = request.get_json()\n'
                '    target = body["target"]\n'
                '    return urlopen(target).read()\n'
            ),
            'SSRF-USER-URL',
        ),
        (
            'server.ts',
            (
                "app.get('/proxy', async (req, res) => {\n"
                '  const { url } = req.query;\n'
                '  const r = await fetch(url as string);\n'
                '});\n'
            ),
            'SSRF-USER-URL',
        ),
        (
            'server.ts',
            'const r = await axios.get(req.body.webhook);\n',
            'SSRF-USER-URL',
        ),
        (
            'app.py',
            (
                'name = request.args["file"]\n'
                'path = os.path.join(UPLOADS, name)\n'
                'return send_file(path)\n'
            ),
            'PATH-USER-INPUT',
        ),
        (
            'server.ts',
            "res.sendFile(path.join(__dirname, 'files', req.params.name));\n",
            'PATH-USER-INPUT',
        ),
        (
            'app.py',
            'nxt = request.args.get("next")\nreturn redirect(nxt)\n',
            'REDIRECT-USER-INPUT',
        ),
        (
            'server.ts',
            'res.redirect(req.query.returnTo as string);\n',
            'REDIRECT-USER-INPUT',
        ),
    ],
)
def test_user_input_reaching_a_sink(
    filename: str,
    text: str,
    rule: str,
) -> None:
    assert rule in rules_hit(filename, text)


@pytest.mark.parametrize(
    ('filename', 'text'),
    [
        (
            'handler.py',
            (
                'def handler(event, context):\n'
                '    user_id = event["pathParameters"]["id"]\n'
                '    return requests.get(\n'
                '        f"{API_BASE}/users/{user_id}", timeout=5\n'
                '    ).json()\n'
            ),
        ),
        (
            'app.py',
            (
                'name = secure_filename(request.args["file"])\n'
                'return send_file(os.path.join(UPLOADS, name))\n'
            ),
        ),
        ('server.ts', "const r = await fetch('https://api.example.com/x');\n"),
        ('app.py', 'return redirect(url_for("home"))\n'),
    ],
)
def test_safe_flows_are_not_flagged(filename: str, text: str) -> None:
    assert rules_hit(filename, text) == set()


def test_findings_carry_category_severity_line_and_fix() -> None:
    text = 'x = 1\ncur.execute(f"SELECT * FROM t WHERE id = {uid}")\n'

    (finding,) = scan_text('app/db.py', text)

    assert finding.path == 'app/db.py'
    assert finding.line == 2
    assert finding.category.startswith('A05:2025')
    assert finding.severity == 'high'
    assert finding.fix
    assert finding.ref.startswith('https://')


@pytest.mark.parametrize('rule', RULES.values(), ids=list(RULES))
def test_every_rule_cites_an_owasp_url_and_a_2025_category(rule: Rule) -> None:
    assert rule.category[:8] in {f'A{n:02d}:2025' for n in range(1, 11)}
    assert 'owasp.org' in rule.ref


def test_secret_in_iac_is_misconfiguration_and_in_code_is_auth() -> None:
    iac = scan_text('template.yaml', f'    API_TOKEN: {FAKE_TOKEN}\n')
    code = scan_text('config.py', f'API_TOKEN = "{FAKE_TOKEN}"\n')

    assert iac[0].category.startswith('A02:2025')
    assert code[0].category.startswith('A07:2025')


@pytest.mark.parametrize(
    ('manifest', 'lockfile'),
    [
        ('package.json', 'package-lock.json'),
        ('package.json', 'pnpm-lock.yaml'),
        ('pyproject.toml', 'uv.lock'),
        ('pyproject.toml', 'poetry.lock'),
    ],
)
def test_manifest_with_lockfile_is_clean(
    tmp_path: Path,
    manifest: str,
    lockfile: str,
) -> None:
    (tmp_path / manifest).write_text(
        '{}\n' if manifest.endswith('json') else '',
    )
    (tmp_path / lockfile).write_text('')

    report = scan_paths([tmp_path])

    assert report.findings == []


def test_lockfiles_and_vendored_dirs_are_not_scanned(tmp_path: Path) -> None:
    (tmp_path / 'node_modules' / 'x').mkdir(parents=True)
    (tmp_path / 'node_modules' / 'x' / 'a.js').write_text('eval(code)\n')
    (tmp_path / 'package-lock.json').write_text(
        '{"x": "AKIAIOSFODNN7EXAMPLE"}',
    )

    report = scan_paths([tmp_path])

    assert report.findings == []


def test_aws_iac_without_trail_or_alarm_gets_a_logging_note(
    tmp_path: Path,
) -> None:
    (tmp_path / 'template.yaml').write_text(
        'Resources:\n  Fn:\n    Type: AWS::Serverless::Function\n',
    )

    report = scan_paths([tmp_path])

    assert report.findings == []
    assert any('A09:2025' in note for note in report.notes)


def test_aws_iac_with_an_alarm_gets_no_logging_note(tmp_path: Path) -> None:
    (tmp_path / 'template.yaml').write_text(
        'Resources:\n'
        '  Fn:\n    Type: AWS::Serverless::Function\n'
        '  Errors:\n    Type: AWS::CloudWatch::Alarm\n',
    )

    assert scan_paths([tmp_path]).notes == []


@pytest.mark.parametrize(
    ('files', 'expected'),
    [
        ({'ok.py': 'x = 1\n'}, EXIT_OK),
        ({'bad.py': 'obj = pickle.loads(blob)\n'}, EXIT_FINDINGS),
        ({}, EXIT_UNUSABLE),
    ],
)
def test_main_exit_codes(
    tmp_path: Path,
    files: dict[str, str],
    expected: int,
) -> None:
    for name, text in files.items():
        (tmp_path / name).write_text(text)

    assert main([str(tmp_path)]) == expected


def test_findings_print_file_and_line(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / 'bad.py').write_text('obj = pickle.loads(blob)\n')

    main([str(tmp_path)])

    assert 'bad.py:1' in capsys.readouterr().out


def test_missing_path_exits_unusable(tmp_path: Path) -> None:
    assert main([str(tmp_path / 'missing')]) == EXIT_UNUSABLE


def test_min_severity_filters_findings(tmp_path: Path) -> None:
    (tmp_path / 'svc.py').write_text('try:\n    go()\nexcept:\n    pass\n')

    assert main([str(tmp_path), '--min-severity', 'high']) == EXIT_OK
    assert main([str(tmp_path)]) == EXIT_FINDINGS


def test_json_output(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / 'bad.py').write_text('obj = pickle.loads(blob)\n')

    main([str(tmp_path), '--json'])
    payload = json.loads(capsys.readouterr().out)

    (finding,) = payload['findings']
    assert finding['rule'] == 'UNSAFE-DESERIALIZATION'
    assert finding['category'].startswith('A08:2025')
    assert finding['line'] == 1
    assert 'notes' in payload


def test_explicit_file_paths_are_scanned(tmp_path: Path) -> None:
    target = tmp_path / 'bad.py'
    target.write_text('obj = pickle.loads(blob)\n')

    assert main([str(target)]) == EXIT_FINDINGS


# Regressions from code review.


@pytest.mark.parametrize(
    ('filename', 'text', 'rule'),
    [
        (
            't.yaml',
            (
                'Statement:\n'
                '  - Effect: Allow\n'
                '    Action:\n'
                '      - dynamodb:GetItem\n'
                '      - "*"\n'
            ),
            'IAM-WILDCARD-ACTION',
        ),
        (
            'p.json',
            (
                '{"Statement": [{\n'
                '  "Action": [\n'
                '    "s3:GetObject",\n'
                '    "s3:*"\n'
                '  ]\n'
                '}]}\n'
            ),
            'IAM-SERVICE-WILDCARD',
        ),
        (
            't.yaml',
            '    Action:\n      - s3:GetObject\n      - s3:*\n',
            'IAM-SERVICE-WILDCARD',
        ),
        (
            'handler.py',
            (
                'target = event["queryStringParameters"]["url"]\n'
                'resp = requests.get(\n'
                '    target,\n'
                '    timeout=5,\n'
                ')\n'
            ),
            'SSRF-USER-URL',
        ),
        (
            'db.py',
            (
                'query = f"""\n'
                "    SELECT * FROM orders WHERE id = '{oid}'\n"
                '"""\n'
                'cur.execute(query)\n'
            ),
            'SQL-INTERPOLATION',
        ),
        (
            'db.ts',
            'const sql = `\n  SELECT * FROM orders WHERE id = ${id}\n`;\n',
            'SQL-INTERPOLATION',
        ),
        (
            'app.py',
            (
                'url = request.args["u"]\n'
                'log_call(\n'
                '    url=CONFIG_URL,\n'
                ')\n'
                'requests.get(url)\n'
            ),
            'SSRF-USER-URL',
        ),
    ],
)
def test_multi_line_shapes(filename: str, text: str, rule: str) -> None:
    assert rule in rules_hit(filename, text)


def test_multi_line_sql_report_points_at_the_opening_line() -> None:
    text = 'x = 1\nquery = f"""\n    SELECT {a}\n"""\n'

    (finding,) = scan_text('db.py', text)

    assert finding.line == 2


def test_secret_values_are_masked_in_snippets() -> None:
    value = f'sk_live_{FAKE_TOKEN}9999'

    (finding,) = scan_text('conf.py', f'API_TOKEN = "{value}"\n')

    assert value not in finding.snippet
    assert 'API_TOKEN' in finding.snippet


def test_gitignored_directory_given_explicitly_is_scanned(
    tmp_path: Path,
) -> None:
    subprocess.run(['git', 'init', '-q'], cwd=tmp_path, check=True)
    (tmp_path / '.gitignore').write_text('cdk.out\n')
    (tmp_path / 'cdk.out').mkdir()
    (tmp_path / 'cdk.out' / 'Stack.template.json').write_text(
        '{"Action": "*"}\n',
    )

    report = scan_paths([tmp_path / 'cdk.out'])

    assert {f.rule for f in report.findings} == {'IAM-WILDCARD-ACTION'}


def test_nothing_scannable_exits_unusable(tmp_path: Path) -> None:
    (tmp_path / 'notes.md').write_text('hello\n')

    assert main([str(tmp_path)]) == EXIT_UNUSABLE


def test_workspace_manifest_finds_the_root_lockfile(tmp_path: Path) -> None:
    subprocess.run(['git', 'init', '-q'], cwd=tmp_path, check=True)
    (tmp_path / 'package.json').write_text('{}\n')
    (tmp_path / 'package-lock.json').write_text('{}\n')
    api = tmp_path / 'packages' / 'api'
    api.mkdir(parents=True)
    (api / 'package.json').write_text('{}\n')

    report = scan_paths([api / 'package.json'])

    assert report.findings == []


@pytest.mark.parametrize(
    'pyproject',
    [
        '[project]\nname = "x"\ndependencies = []\n',
        '[project]\nname = "x"\n[project.optional-dependencies]\ndev = []\n',
        '# dependencies are vendored\n[project]\nname = "x"\n',
    ],
)
def test_pyproject_without_dependencies_needs_no_lockfile(
    tmp_path: Path,
    pyproject: str,
) -> None:
    (tmp_path / 'pyproject.toml').write_text(pyproject)

    assert scan_paths([tmp_path]).findings == []


@pytest.mark.parametrize(
    ('manifest', 'text'),
    [
        ('package.json', '{"dependencies": {}}\n'),
        (
            'pyproject.toml',
            '[project]\nname = "x"\ndependencies = ["boto3"]\n',
        ),
    ],
)
def test_manifest_without_lockfile_is_flagged(
    tmp_path: Path,
    manifest: str,
    text: str,
) -> None:
    (tmp_path / manifest).write_text(text)

    rules = {f.rule for f in scan_paths([tmp_path]).findings}

    assert rules == {'LOCKFILE-MISSING'}


def test_unpinned_dependency_line_is_found_inside_its_section() -> None:
    text = (
        '{\n'
        '  "peerDependencies": {"react": "*"},\n'
        '  "dependencies": {\n'
        '    "react": "latest"\n'
        '  }\n'
        '}\n'
    )

    findings = scan_text('package.json', text)

    assert [f.line for f in findings] == [4]


def test_logging_note_is_only_for_directory_scans(tmp_path: Path) -> None:
    template = tmp_path / 'template.yaml'
    template.write_text('Resources:\n  T:\n    Type: AWS::SQS::Queue\n')

    assert scan_paths([template]).notes == []


# OWASP API Security Top 10 (2023).


@pytest.mark.parametrize(
    ('filename', 'text', 'rule'),
    [
        ('routes.py', 'user = User(**request.json)\n', 'MASS-ASSIGNMENT'),
        (
            'routes.py',
            'user = User(**request.get_json())\n',
            'MASS-ASSIGNMENT',
        ),
        (
            'main.py',
            'item = Item(**(await request.json()))\n',
            'MASS-ASSIGNMENT',
        ),
        (
            'handler.py',
            'table.put_item(Item={**json.loads(event["body"]), "pk": pk})\n',
            'MASS-ASSIGNMENT',
        ),
        (
            'main.py',
            'user.__dict__.update(request.json)\n',
            'MASS-ASSIGNMENT',
        ),
        (
            'app.ts',
            'await db.insert(users).values(await c.req.json());\n',
            'MASS-ASSIGNMENT',
        ),
        (
            'client.py',
            'r = requests.get(PARTNER_URL, timeout=None)\n',
            'OUTBOUND-NO-TIMEOUT',
        ),
        (
            'client.py',
            'with request.urlopen(url) as resp:\n',
            'OUTBOUND-NO-TIMEOUT',
        ),
        (
            'client.ts',
            'const BASE = "http://api.test-partner.com/v1";\n',
            'HTTP-PLAINTEXT-URL',
        ),
        (
            'client.py',
            'BILLING = "http://billing.local.corp.com/v1"\n',
            'HTTP-PLAINTEXT-URL',
        ),
        (
            'client.py',
            'API = "http://localhost.evil.com/v1"\n',
            'HTTP-PLAINTEXT-URL',
        ),
        ('server.ts', 'Object.assign(user, req.body);\n', 'MASS-ASSIGNMENT'),
        (
            'server.ts',
            'const next = { ...account, ...req.body };\n',
            'MASS-ASSIGNMENT',
        ),
        (
            'server.ts',
            'await prisma.user.update({ where: { id }, data: req.body });\n',
            'MASS-ASSIGNMENT',
        ),
        (
            'server.ts',
            'await User.findByIdAndUpdate(id, req.body);\n',
            'MASS-ASSIGNMENT',
        ),
        (
            'app.ts',
            'const row = { ...(await c.req.json()), ownerId };\n',
            'MASS-ASSIGNMENT',
        ),
        (
            'client.py',
            'r = requests.get(PARTNER_URL)\n',
            'OUTBOUND-NO-TIMEOUT',
        ),
        (
            'client.py',
            'r = requests.post(\n    PARTNER_URL,\n    json=body,\n)\n',
            'OUTBOUND-NO-TIMEOUT',
        ),
        (
            'client.py',
            'with urllib.request.urlopen(req) as resp:\n',
            'OUTBOUND-NO-TIMEOUT',
        ),
        (
            'client.py',
            'r = requests.get("http://geo.partner.com/v1", timeout=5)\n',
            'HTTP-PLAINTEXT-URL',
        ),
        (
            'client.ts',
            'const BASE_URL = "http://api.partner.com/v2";\n',
            'HTTP-PLAINTEXT-URL',
        ),
        (
            'main.py',
            'SMS_GATEWAY = "http://sms.partner.com/v1/send"\n',
            'HTTP-PLAINTEXT-URL',
        ),
        (
            'client.ts',
            'const r = await fetch(`http://api.partner.com/x/${id}`);\n',
            'HTTP-PLAINTEXT-URL',
        ),
        (
            '.env',
            'PARTNER_API_URL=http://api.partner.com\n',
            'HTTP-PLAINTEXT-URL',
        ),
    ],
)
def test_api_rule_fires(filename: str, text: str, rule: str) -> None:
    assert rule in rules_hit(filename, text)


@pytest.mark.parametrize(
    ('filename', 'text'),
    [
        ('routes.py', 'user = User(**payload.model_dump(include=FIELDS))\n'),
        ('routes.py', 'user = User(name=request.json["name"])\n'),
        ('server.ts', 'const { name, bio } = req.body;\n'),
        ('server.ts', 'await prisma.user.update({ data: { name } });\n'),
        ('server.ts', 'Object.assign(target, defaults);\n'),
        ('client.py', 'r = requests.get(PARTNER_URL, timeout=(3, 10))\n'),
        (
            'client.py',
            'r = requests.post(\n    PARTNER_URL,\n    timeout=10,\n)\n',
        ),
        ('client.py', 'r = requests.get(URL, **HTTP_DEFAULTS)\n'),
        ('client.py', 'r = httpx.get(PARTNER_URL)\n'),
        ('client.py', 'urlopen(req, timeout=5)\n'),
        ('scan.py', "if 'urlopen(' in line and len(args) >= 3:\n"),
        ('client.ts', 'const BASE_URL = "http://localhost:3000";\n'),
        (
            'client.py',
            'r = requests.get("http://127.0.0.1:8080/health", timeout=1)\n',
        ),
        ('Icon.tsx', '<svg xmlns="http://www.w3.org/2000/svg" />\n'),
        ('client.ts', 'const BASE_URL = "https://api.partner.com";\n'),
        ('docs.py', '"""See http://example.com for details."""\n'),
        ('links.py', 'homepage = "http://legacy.partner.com"\n'),
        ('main.py', 'user.__dict__.update(payload.model_dump())\n'),
        ('conf.py', 'self.__dict__.update(defaults)\n'),
        ('server.ts', 'res.set(req.body, 1);\n'),
        ('client.py', 'r = self.requests.get(url)\n'),
        ('svg.ts', 'const SVG_NS = "http://www.w3.org/2000/svg";\n'),
        (
            'soap.py',
            'NAMESPACE = "http://schemas.xmlsoap.org/soap/envelope/"\n',
        ),
        ('client.ts', 'const BASE_URL = "http://api.internal.test:8080";\n'),
    ],
)
def test_api_safe_shapes_are_not_flagged(filename: str, text: str) -> None:
    assert rules_hit(filename, text) == set()


API_IDS = {f'API{n}:2023' for n in range(1, 11)}


@pytest.mark.parametrize('rule', RULES.values(), ids=list(RULES))
def test_api_tag_is_empty_or_a_2023_risk(rule: Rule) -> None:
    assert rule.api == '' or rule.api.split(' ', 1)[0] in API_IDS


@pytest.mark.parametrize(
    ('rule', 'api'),
    [
        ('SSRF-USER-URL', 'API7:2023'),
        ('MASS-ASSIGNMENT', 'API3:2023'),
        ('APIGW-NO-AUTH', 'API2:2023'),
        ('JWT-NO-VERIFY', 'API2:2023'),
        ('CORS-WILDCARD', 'API8:2023'),
        ('ERROR-DETAIL-LEAK', 'API8:2023'),
        ('OUTBOUND-NO-TIMEOUT', 'API10:2023'),
        ('HTTP-PLAINTEXT-URL', 'API10:2023'),
        ('SQL-INTERPOLATION', ''),
        ('XSS-SINK', ''),
    ],
)
def test_rules_map_to_their_api_risk(rule: str, api: str) -> None:
    assert RULES[rule].api.split(' ', 1)[0] == api


def test_findings_carry_the_api_risk() -> None:
    (finding,) = scan_text('routes.py', 'u = User(**request.json)\n')

    assert finding.category.startswith('A08:2025')
    assert finding.api.startswith('API3:2023')


def test_api_flag_groups_by_api_risk(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / 'app.py').write_text(
        'u = User(**request.json)\n'
        'cur.execute(f"SELECT * FROM t WHERE id = {uid}")\n',
    )

    assert main([str(tmp_path), '--api']) == EXIT_FINDINGS
    out = capsys.readouterr().out

    assert 'API3:2023 Broken Object Property Level Authorization' in out
    assert 'owasp.org/API-Security/editions/2023/en/0xa3-' in out
    assert out.index('API3:2023') < out.index('Not in the API Top 10')
    assert out.index('Not in the API Top 10') < out.index('SQL-INTERPOLATION')


def test_json_output_carries_the_api_risk(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / 'app.py').write_text('u = User(**request.json)\n')

    main([str(tmp_path), '--json'])
    (finding,) = json.loads(capsys.readouterr().out)['findings']

    assert finding['api'].startswith('API3:2023')


AWS_API_TEMPLATE = (
    'Resources:\n'
    '  Api:\n'
    '    Type: AWS::Serverless::Api\n'
    '  Errors:\n'
    '    Type: AWS::CloudWatch::Alarm\n'
)


@pytest.mark.parametrize(
    'template',
    [
        AWS_API_TEMPLATE,
        (
            'resource "aws_apigatewayv2_api" "http" {}\n'
            'resource "aws_cloudwatch_metric_alarm" "e" {}\n'
        ),
        (
            'const api = new apigw.LambdaRestApi(this, "Api", { handler });\n'
            'new cloudwatch.Alarm(this, "E", {});\n'
        ),
        (
            'Resources:\n'
            '  Fn:\n'
            '    Type: AWS::Serverless::Function\n'
            '    Properties:\n'
            '      Events:\n'
            '        Get:\n'
            '          Type: Api\n'
            '  Errors:\n'
            '    Type: AWS::CloudWatch::Alarm\n'
        ),
        (
            'api = apigw.LambdaRestApi(self, "Api", handler=fn)\n'
            'cloudwatch.Alarm(self, "E", metric=m)\n'
        ),
    ],
)
def test_aws_api_without_throttling_gets_a_rate_limit_note(
    tmp_path: Path,
    template: str,
) -> None:
    (tmp_path / 'stack.ts').write_text(template)

    notes = scan_paths([tmp_path]).notes

    assert len(notes) == 1
    assert 'API4:2023' in notes[0]


@pytest.mark.parametrize(
    'throttling',
    [
        '      ThrottlingRateLimit: 50\n',
        '  Plan:\n    Type: AWS::ApiGateway::UsagePlan\n',
        '  Waf:\n    Type: AWS::WAFv2::WebACL\n',
    ],
)
def test_aws_api_with_throttling_gets_no_rate_limit_note(
    tmp_path: Path,
    throttling: str,
) -> None:
    (tmp_path / 'template.yaml').write_text(AWS_API_TEMPLATE + throttling)

    assert scan_paths([tmp_path]).notes == []


def test_throttling_exception_handling_is_not_throttling_config(
    tmp_path: Path,
) -> None:
    (tmp_path / 'template.yaml').write_text(AWS_API_TEMPLATE)
    (tmp_path / 'retry.ts').write_text(
        'if (e.name === "ThrottlingException") retry();\n',
    )

    notes = scan_paths([tmp_path]).notes

    assert any('API4:2023' in note for note in notes)


def test_rate_limit_note_is_only_for_directory_scans(tmp_path: Path) -> None:
    template = tmp_path / 'template.yaml'
    template.write_text(AWS_API_TEMPLATE)

    assert scan_paths([template]).notes == []
