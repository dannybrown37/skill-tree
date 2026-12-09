# API6:2023 Unrestricted Access to Sensitive Business Flows

[owasp.org/API-Security/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows](https://owasp.org/API-Security/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/)
· No CWE listed; OWASP points at [Automated Threats to Web Applications](https://owasp.org/www-project-automated-threats-to-web-applications/).
· **New in 2023.** 2025 home: **A06** Insecure Design. Shared notes:
[../a06-insecure-design.md](../a06-insecure-design.md).

The code works as written; the harm is in running it at machine speed. Buying all the stock
of a drop, reserving every seat and cancelling, farming referral credit with scripted sign-ups,
spamming comments. OWASP: "This doesn't necessarily come from implementation bugs."

This is the most judgement-heavy item on the list. Name it when the diff adds or changes a
flow that has real-world value per call, and say what the limit should be in business terms.

## Read for

- **Which flows are sensitive.** Purchase/checkout of limited stock, reservations and holds,
  sign-up when sign-up grants credit, referral and promo redemption, posting/commenting,
  messaging, gift-card and balance checks, free trials, anything that sends money out.
- **What stops a script.** Per-account and per-device limits on the flow (not just the
  generic rate limit), a human check (captcha / WAF challenge) on the step that matters,
  anomaly checks such as "add to cart → pay in under a second".
- **Reversible abuse.** Free cancellation + no hold limit = OWASP scenario #2 (book 90% of a
  flight, cancel, buy cheap). Cap concurrent holds per account; expire holds.
- **Credit before verification.** Referral or sign-up credit granted before email/phone
  verification, or for accounts that share a device or payment instrument.
- **Machine-to-machine APIs** (partner, B2B, mobile-only endpoints) that skip the protections
  the web flow has. OWASP calls these out as an easy target.

## Grep for

No checker rule. Find the flows, then look for limits on them:

```bash
rg -n 'checkout|purchase|order|reserve|booking|hold|referral|promo|coupon|redeem|signup|register|comment|post' --type py --type ts -l
rg -n 'captcha|turnstile|recaptcha|hcaptcha|AWSManagedRulesBotControl|CHALLENGE|CAPTCHA'
rg -n 'max_per_(user|account)|per_user_limit|quota|holds?_count'
```

## Bad / good

```python
# bad (Flask): one referral credit per sign-up; a script creates a thousand accounts
@app.post('/signup')
def signup():
    user = create_user(request.json['email'], request.json['password'])
    if ref := request.json.get('referral_code'):
        credit_referrer(ref, amount=10)
    return {'id': user.id}, 201


# good: credit only after verification, capped per referrer, flagged on shared devices
@app.post('/signup')
@limiter.limit('3 per hour')
def signup():
    user = create_user(request.json['email'], request.json['password'])
    if ref := request.json.get('referral_code'):
        pending_referrals.add(
            referrer=ref,
            referee=user.id,
            device=request.headers.get('X-Device-Id'),
        )
    return {'id': user.id}, 201


def on_email_verified(user_id: str) -> None:
    referral = pending_referrals.pop(user_id)
    if (
        referral
        and referrals_this_month(referral.referrer) < 20
        and not referral.shared_device
    ):
        credit_referrer(referral.referrer, amount=10)
```

```ts
// bad (Express): unlimited holds per account on a limited drop
app.post("/drops/:id/hold", requireAuth, async (req, res) => {
  res.json(await holds.create(req.params.id, req.userId, req.body.quantity));
});

// good: one hold per account per drop, small quantity, holds expire
app.post("/drops/:id/hold", requireAuth, dropLimiter, async (req, res) => {
  const qty = Math.min(Number(req.body.quantity) || 1, 2);
  const hold = await holds.createIfNone(req.params.id, req.userId, qty, { ttlSeconds: 600 });
  if (!hold) return res.status(409).json({ error: "already holding" });
  res.json(hold);
});
```

## AWS (API Gateway + Lambda)

- AWS WAF on the API stage: Bot Control managed rule group, `CAPTCHA` / `Challenge` actions
  scoped to the sensitive paths, rate-based rules keyed on IP or a header.
- Per-account counters in DynamoDB with a conditional update
  (`ConditionExpression='holds < :max'`) so the limit holds under concurrency.
- Cognito: pre-sign-up Lambda trigger to block disposable domains or velocity; adaptive auth.

## OWASP prevention (condensed)

Two layers. Business: identify the flows that hurt if used excessively. Engineering: device
fingerprinting, human detection (captcha, biometrics), non-human pattern detection, blocking
Tor exit nodes and known proxies where appropriate; secure and limit machine-facing APIs
(developer, B2B), which tend to lack the protections of the web flow.
