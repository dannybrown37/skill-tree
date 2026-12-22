# Risks and rollout

## Risks

Keep the three to five that could really happen *(ours)*. A risk is a sentence with a cause and an
effect: "old workers can't read the new job format, so jobs fail during the deploy", not
"compatibility". For each one, say how you would notice and what you would do.

Questions that find most of them:

- What happens when each thing this [depends on](https://sre.google/sre-book/launch-checklist/)
  is slow or down?
- What happens at ten times the size?
- What happens while old and new versions
  [run at the same time](https://github.com/kubernetes/enhancements/blob/master/keps/NNNN-kep-template/README.md#version-skew-strategy)?
- What if a step runs twice, or stops halfway?
- Who gets new access to data, and does any data leave for somewhere new?

Security deserves its own pass when it matters: name the concern in a line and suggest
`skill-tree:threat-model`.

## Rollout

Fit it to the project. A one-person tool may need one line: "Ship it. To undo, revert the commit."
Don't add flags and canaries that nobody will run. *(ours)*

For anything with users or stored data, each step answers three things:

1. **What changes**, and for whom.
2. **What tells us it worked**, or that we should stop. Name
   [the metric or check that means "roll back"](https://github.com/kubernetes/enhancements/blob/master/keps/NNNN-kep-template/README.md#rollout-upgrade-and-rollback-planning).
3. **How to go back**, and whether anything written since then survives.

### When the shape of data or an API changes

The most common reason a rollback fails is
[a change in the format that two versions share](https://builder.aws.com/content/3F04j2yRAAMBuPSPs50xwXZqg01/ensuring-rollback-safety-during-deployments).
Split the change so that every step can be undone:

```
1. Prepare    everyone can READ old and new, still writes old    undo: safe
2. Wait       check that every server has step 1
3. Activate   start WRITING new                                  undo to step 1: safe
4. Backfill   rewrite old data as new
5. Clean up   stop reading old                                   undo: not safe after this
```

For an API or a database schema the same idea is called
[parallel change](https://martinfowler.com/bliki/ParallelChange.html): expand, migrate, contract.
Put the last step in the plan with an owner. If the old version is never removed, you may end up
worse off than when you started.

### When there is enough traffic

Give the change to
[a small share first, for a limited time](https://sre.google/workbook/canarying-releases/#what-is-canarying),
and compare it with the rest. Too few requests to compare? Then use a manual check or a test
account instead.

### Steps with no way back

Deleting data, sending email, charging cards: say "can't be undone" in the step, and put the check
that must pass right before it.
