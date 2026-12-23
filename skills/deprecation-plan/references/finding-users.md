# Finding the users

Two kinds of evidence, and you want both: **static** (who mentions it) and **runtime** (who calls
it). Google uses code search for most of the picture, and
[logging and sampling in production for what search can't see](https://abseil.io/resources/swe-book/html/ch15.html#discovery).

## Where to look

| Place | What to search for | Easy to miss |
| --- | --- | --- |
| Code | Imports, calls, the path, the flag, the package name | Names built from parts (`f"/{ver}/orders"`), reflection, re-exports, tests that keep dead code alive |
| Config and CI | Workflows, Dockerfiles, IaC, env vars, git submodules, reusable workflows and actions | Another repo's pipeline that checks this one out |
| Schedules | Cron, scheduled workflows, EventBridge, systemd timers | Month-end, quarterly and yearly jobs |
| Docs and people | READMEs, runbooks, onboarding, bookmarks, support macros | A step a person does by hand |
| Traffic | Access logs, gateway metrics, by caller (key, user agent, role) | A log kept for less time than the slowest job's cycle |
| Data | Who reads its tables, buckets, queues, exports, webhooks | Consumers that never call the thing itself |
| Outside | Registry dependents, partners, API keys issued | Private users that no public list shows |

Search for the short, distinctive part of the name as well as the full one, and include hidden and
gitignored files, which `rg` skips by default (a local `.env` can hold the only reference):

```bash
rg -l --hidden --no-ignore -g '!.git' -g '!node_modules' -g '!.venv' 'orders'
```

`-l` lists file names only. Don't print matching lines from `.env` files; they hold secrets.

## Limits of common tools

- **GitHub code search** covers
  [only the default branch, not all code is indexed, and results stop at 100](https://docs.github.com/en/search-github/github-code-search/about-github-code-search).
- **GitHub's dependents list** covers
  [public repositories only, and the counts are approximate](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/explore-dependencies).
- **GitHub traffic** goes back
  [14 days](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/viewing-traffic-to-a-repository)
  and counts full clones, not fetches.
- **AWS IAM last accessed** shows which roles still *tried* to reach a service, denied calls
  included. It has
  [no data-plane events at action level](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_last-accessed.html),
  so it can't tell you that nobody reads the table.
- **Download counts** include mirrors, caches and CI. They show a trend, not a number of people. *(ours)*

## When you can't see the callers

Add the measurement to the plan as its first task, and don't set the removal date until it has run:

- Log each use with who (key, role, user agent), what and when. Never log secrets or personal data.
- Emit one metric for the deprecated path. Kubernetes does this: a gauge that carries
  [the release in which the API will be gone](https://kubernetes.io/docs/reference/deprecation-policy/#rest-resources-aka-api-objects).
- Run it for at least one full cycle of the slowest plausible job. *(ours)*
- Then use a brownout for what is left: Google finds unknown dependencies with
  [planned outages of increasing length](https://abseil.io/resources/swe-book/html/ch15.html#compulsory_deprecation).

## Reading what you find

- **Live or dead?** A caller in code that itself never runs is not a user; it is more to delete.
- **What do they need?** Compare each use with the replacement: fields, filters, limits, auth,
  speed, error shape.
  [A one-to-one match is rare](https://abseil.io/resources/swe-book/html/ch15.html#why_is_deprecation_so_hardquestion_mark).
- **Is the thing itself a user?** It may hold the last reference to a library, role, secret or
  bucket. Those go on the removal checklist.
- If what you learn changes the case, go back to the verdict.
