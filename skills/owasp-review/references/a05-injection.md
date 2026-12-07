# A05:2025 Injection

[top10.owasp.org/2025/A05_2025-Injection](https://top10.owasp.org/2025/A05_2025-Injection/)
· 37 CWEs, incl. CWE-78 OS command, CWE-79 **XSS**, CWE-89 SQL, CWE-94/95 code/eval,
CWE-113 header splitting, CWE-917 expression language.
· Was A03:2021 and A1:2017; **XSS (A7:2017) merged in for 2021**. LLM prompt injection is
covered separately by the OWASP Top 10 for LLMs (LLM01:2025).

Untrusted input reaches an interpreter (SQL, shell, browser, template engine, `eval`) as code
instead of data.

## Read for

- Every query built from variables: SQL, PartiQL, DynamoDB expressions, Mongo filters. Values
  must be bound parameters; identifiers (table/column/sort direction) must come from an
  allowlist, because they can't be parameterized
  ([SQL Injection cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html)).
- ORMs used raw: SQLAlchemy `text(f"...")`, Prisma `$queryRawUnsafe`, Knex `.raw` with
  concatenation, Django `.extra()`/`.raw()`.
- NoSQL operator injection: a JSON body field passed straight into a filter can be
  `{"$ne": ""}`. Check scalar types first ([NoSQL cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/NoSQL_Security_Cheat_Sheet.html)).
- Shell: any `subprocess`/`child_process` call built from a string, or with `shell=True`.
  Argument injection too: user input that starts with `-`.
- XSS: React escapes text by default; the holes are `dangerouslySetInnerHTML`, `href={userUrl}`
  (`javascript:` URLs), `innerHTML`, and server-rendered templates with `|safe`/`Markup`.

## Grep for

Checker rules: `SQL-INTERPOLATION`, `DYNAMO-EXPRESSION-INTERPOLATION`, `COMMAND-SHELL`,
`CODE-EVAL`, `XSS-SINK`. By hand:

```bash
rg -n 'execute\(|\.query\(|\.raw\(|text\(|queryRaw' --type py --type ts
rg -n 'href=\{|src=\{' --glob '*.tsx'
rg -n 'subprocess|child_process|spawn\(|execFile'
```

## Bad / good

```python
# bad
cur.execute(f"SELECT * FROM orders WHERE customer = '{customer}'")
subprocess.run(f'convert {filename} out.png', shell=True)

# good
cur.execute('SELECT * FROM orders WHERE customer = %s', (customer,))
subprocess.run(['convert', '--', filename, 'out.png'], check=True)
```

```ts
// bad
await pool.query(`SELECT * FROM orders WHERE customer = '${customer}'`);
exec(`convert ${file} out.png`);
<div dangerouslySetInnerHTML={{ __html: comment.body }} />

// good
await pool.query("SELECT * FROM orders WHERE customer = $1", [customer]);
execFile("convert", ["--", file, "out.png"]);
<div>{comment.body}</div>  // or DOMPurify.sanitize(comment.body) if HTML is required
```

## AWS

- DynamoDB PartiQL: `execute_statement(Statement=f"...")` is SQL injection. Use `?`
  placeholders with `Parameters=[...]`.
- DynamoDB expressions: `FilterExpression=f"owner = {owner}"` lets a caller rewrite the
  condition. Use `ExpressionAttributeValues` (`:owner`) or `boto3.dynamodb.conditions`.
- Athena/Redshift Data API: `StartQueryExecution`/`ExecuteStatement` with interpolated SQL;
  both support parameters.
- Step Functions / EventBridge input transformers that build JSON by string concatenation.

## OWASP prevention (condensed)

Keep data separate from commands; prefer a safe API (parameterized queries, ORMs used safely);
stored procedures can still inject if they concatenate; positive server-side validation as a
second layer; escape only as a last resort with the interpreter's own syntax; user-supplied
identifiers are dangerous.

Cheat sheets: [Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html),
[SQL Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html),
[Query Parameterization](https://cheatsheetseries.owasp.org/cheatsheets/Query_Parameterization_Cheat_Sheet.html),
[OS Command Injection Defense](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html),
[XSS Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).
