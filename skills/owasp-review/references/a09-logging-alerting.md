# A09:2025 Security Logging and Alerting Failures

[top10.owasp.org/2025/A09_2025-Security_Logging_and_Alerting_Failures](https://top10.owasp.org/2025/A09_2025-Security_Logging_and_Alerting_Failures/)
· 5 CWEs: CWE-117 log injection, CWE-221/223 omission of security-relevant information,
CWE-532 sensitive information in logs, CWE-778 insufficient logging.
· Was A09:2021 Security Logging and *Monitoring* Failures and A10:2017 Insufficient Logging &
Monitoring. The 2025 rename stresses **alerting**: logs nobody is paged on don't count.

Attacks go unnoticed because security events aren't logged, logs leak secrets, logs can be
forged, or nothing alerts.

## Read for

- **What's logged**: login success *and* failure, authorization failures (`403`s from your
  own checks), input validation failures, admin actions -- with who/what/when/where and a
  request id ([Logging cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)).
- **What must not be logged**: passwords, tokens, `Authorization` headers, session ids, keys,
  card numbers. In Lambda, `print(event)` / `logger.info(event)` logs the whole request
  including headers.
- **Log injection**: untrusted values interpolated into text logs (CR/LF forges entries).
  Structured JSON logging (Powertools `Logger`, `structlog`, `pino`) fixes most of it.
- **Alerting**: does anything page on auth-failure spikes, 5xx rates, Lambda errors, WAF blocks,
  IAM changes? A metric with no alarm is the finding.
- **Tamper resistance and retention**: CloudWatch log group retention set; trail logs in a
  separate account or with object lock.

## Grep for

Checker rules: `LOG-SENSITIVE`, `LOG-INJECTION`, plus the repo-level note when AWS IaC defines
no CloudWatch alarm (and no CloudTrail trail). By hand:

```bash
rg -n 'logger\.|logging\.|console\.(log|info|warn|error)|print\(' --type py --type ts | rg -i 'event|headers|body|password|token'
rg -n 'RetentionInDays|retention_in_days|logRetention'
rg -n 'AWS::CloudWatch::Alarm|aws_cloudwatch_metric_alarm|new Alarm\(|createAlarm'
```

## Bad / good

```python
# bad: logs the Authorization header and a forged-able message
def handler(event, context):
    print(json.dumps(event))
    logger.info(f'login failed for {event["body"]}')


# good: structured, masked, with the fields an investigator needs
logger = Logger()  # aws_lambda_powertools


def handler(event, context):
    logger.warning(
        'authn_login_fail',
        extra={'user': username, 'request_id': context.aws_request_id},
    )
```

```ts
// bad
console.log(`issued token ${token} for ${req.body.email}`);
// good
logger.info({ event: "authn_token_issued", userId: user.id, requestId });
```

## AWS

- **CloudTrail**: an org/account trail for management events (usually owned by a platform
  account -- confirm it exists rather than expecting it in every repo), data events for
  sensitive buckets/tables, log file validation on.
- **Alarms**: Lambda `Errors`/`Throttles`, API Gateway `5XXError`/`4XXError`, WAF blocked
  requests, metric filters on auth failures, all wired to SNS/PagerDuty. CloudWatch alarms in
  the template are the cheapest place to see that alerting exists.
- **Retention**: log groups default to never expire; set `RetentionInDays` deliberately (both
  cost and forensics).
- GuardDuty / Security Hub enabled at the account level.

## OWASP prevention (condensed)

Log all login, access control and server-side input validation failures with user context;
log every security control success or failure; a parseable format; encode log data against
injection; an append-only audit trail; fail closed on failed transactions; alert on suspicious
behaviour with playbooks; honeytokens; an incident response plan.

Cheat sheets: [Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html),
[Logging Vocabulary](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Vocabulary_Cheat_Sheet.html)
(`authn_login_fail`, `authz_fail` event names).
