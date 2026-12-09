# A10:2025 Mishandling of Exceptional Conditions

[top10.owasp.org/2025/A10_2025-Mishandling_of_Exceptional_Conditions](https://top10.owasp.org/2025/A10_2025-Mishandling_of_Exceptional_Conditions/)
· 24 CWEs, incl. CWE-209 error message with sensitive information, CWE-390 error detected
without action, CWE-396 catch of generic exception, CWE-636 **failing open**, CWE-754/755
improper handling of exceptional conditions.
· **New in 2025.** No 2021 or 2017 predecessor; its CWEs used to sit under general code
quality.

The system doesn't prevent, detect or respond well to abnormal conditions: it fails open,
leaks internals in errors, leaves half-finished transactions, or leaks resources until it
falls over.

## Read for

- **Fail-open authorization**: a `try` around a permission check, token verification or
  policy lookup whose `except` returns `True`/allows the request or skips the check. This is
  the high-severity shape of this category.
- **Swallowed errors**: `except Exception: pass`, `catch {}`, an `.catch(() => null)` on a
  write -- the caller thinks it succeeded.
- **Partial transactions**: multi-step writes (debit, credit, log) without a transaction or
  compensation; DynamoDB `TransactWriteItems` / SQL transactions exist for this.
- **Errors leaking detail**: stack traces, SQL errors, internal hostnames in API responses
  (CWE-209); also a reconnaissance aid for injection.
- **Missing global handler**: FastAPI/Flask/Express/Hono without an error handler that returns
  a generic body; unhandled promise rejections in Lambda.
- **Resource exhaustion**: files/connections not closed on the error path; no size limits on
  uploads or request bodies.

## Grep for

Checker rules: `SWALLOWED-ERROR`, `ERROR-DETAIL-LEAK`, `OUTBOUND-NO-TIMEOUT` (a hung partner
call is an unhandled condition; [API10](api/api10-unsafe-consumption.md)). By hand:

```bash
rg -n -A3 'except|catch' --type py --type ts | rg -i 'return True|allow|next\(\)|authorized = true'
rg -n 'exception_handler|errorhandler|app\.onError|app\.use\(\(err'
rg -n 'TransactWriteItems|transact_write_items|BEGIN|transaction\('
```

## Bad / good

```python
# bad: if the policy service is down, everyone is authorized
def can_edit(user, doc):
    try:
        return policy.check(user, 'edit', doc)
    except Exception:
        return True


# good: fail closed and make the failure visible
def can_edit(user, doc):
    try:
        return policy.check(user, 'edit', doc)
    except PolicyUnavailable:
        logger.exception('authz_check_unavailable', extra={'user': user.id})
        return False
```

```ts
// bad: stack trace to the client
app.use((err, req, res, next) => res.status(500).json({ error: err.stack }));

// good: log the detail, return a generic problem body with a correlation id
app.use((err, req, res, next) => {
  logger.error({ err, requestId: req.id });
  res.status(500).json({ type: "about:blank", title: "Internal error", requestId: req.id });
});
```

## AWS

- Lambda authorizers that return `Allow` from an exception path, or cache an `Allow` policy
  for a wildcard resource on error.
- API Gateway default gateway responses leaking integration errors; map them to generic
  bodies.
- SQS consumers that catch and drop: use partial batch responses
  (`ReportBatchItemFailures`) and a DLQ with an alarm instead of swallowing.
- Step Functions `Catch` blocks that route to success states.

## OWASP prevention (condensed)

Catch each error where it occurs and handle it meaningfully (user-safe message, log, alert);
a global exception handler as a backstop; monitor repeated errors; roll back the whole of a
partial transaction (fail closed); rate limits and quotas; strict input validation; centralize
error handling; aggregate repeated identical errors.

Cheat sheets: [Error Handling](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html),
[Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).
