# Removal, rollback and archive

Pick the lines that apply. Rules here are *(ours)* unless they link a source.

## Order

1. **Callers first**, then the thing, then what it used. Removing a shared role or table first
   breaks things in ways the off switch can't undo.
2. **Off before gone.** Turn it off with a flag, a route, a disabled schedule or scale to zero. Keep
   the code and data until the wait is over.
3. **Small PRs**: unused callers, the code, the infrastructure, the data. Each can be reverted
   alone.

## Checklist by type

**Any**
- [ ] The gate is met, with the number and the date written down
- [ ] Docs, runbooks, diagrams, onboarding and search results point to the replacement
- [ ] Alerts, dashboards, on-call entries and health checks removed, after it is off
- [ ] Flags, env vars, dead tests, adapters and the deprecation warnings themselves removed
- [ ] Secrets, API keys, deploy keys, OAuth apps, roles and firewall rules **revoked**, not only
      deleted from the config
- [ ] Billing stopped: hosting, licenses, domains, seats

**API or endpoint**
- [ ] Return [`410 Gone`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.11) with a link to
      the guide. 410 can be cached by default, so send `Cache-Control: no-store` in brownouts
- [ ] SDK methods, OpenAPI entries, gateway routes and issued keys removed

**Package or CLI**
- [ ] Last release says what replaces it. npm
      [strongly recommends deprecating instead of unpublishing](https://docs.npmjs.com/deprecating-and-undeprecating-packages-or-package-versions);
      an [unpublish can't be undone](https://docs.npmjs.com/policies/unpublish)
- [ ] For one bad PyPI release, [yank it](https://peps.python.org/pep-0592/): exact pins keep working
- [ ] Keep the name. A freed name can be taken by someone else and served to your old users

**Dependency you are dropping**
- [ ] Imports, manifest, **lockfile**, type stubs, plugins, config files, build and image steps
- [ ] Check it isn't still pulled in by something else (`npm ls <pkg>`, `uv tree --invert --package <pkg>`)
- [ ] Behavior you got for free from it (polyfills, global patches, defaults) is covered by a test

**Service or job**
- [ ] Schedule disabled before the code goes, or it fails on every run
- [ ] Queues drained, dead-letter queue read, webhooks unregistered at the sender
- [ ] DNS records removed **before** the host they point to is released, so nobody can claim it

**Repo**
- [ ] README's first line says it is retired, since when, and where to go
- [ ] Open issues and PRs closed; GitHub
      [recommends this, and a README and description update, before archiving](https://docs.github.com/en/repositories/archiving-a-github-repository/archiving-repositories),
      because everything becomes read-only
- [ ] Workflows, schedules, webhooks, Pages, deploy keys and secrets turned off
- [ ] Archive, don't delete. Archiving can be undone. A deleted repo can be restored
      [for 90 days, not always, and without its team permissions](https://docs.github.com/en/repositories/creating-and-managing-repositories/restoring-a-deleted-repository),
      and deleting a private repo
      [deletes its forks](https://docs.github.com/en/repositories/creating-and-managing-repositories/deleting-a-repository)

**Data**
- [ ] Writers stopped, then readers, then a final export
- [ ] For a DynamoDB table that stays but changes shape, use `skill-tree:dynamodb-migrations`

## Rollback

| Stage | Usual undo | Usual time |
| --- | --- | --- |
| Warned | Withdraw the notice, remove the header | minutes |
| Migrated | Point the caller back; the old thing still runs | one deploy |
| Brownout or off | Flip the switch | minutes |
| Code removed | Revert the PR and deploy. Works only while its secrets, data and host still exist | one deploy; longer once secrets are revoked |
| Data or name deleted | **None**, except a backup you have restored once | hours, or never |

- Old data can get stale: if the replacement takes writes, going back loses them unless both sides
  are written or you can replay. Say which.
- Revoke secrets last, once you no longer expect to undo the code removal, unless they have leaked.
  After that, every rollback also needs new credentials: write the longer time in the table.
- Write the sign that triggers the rollback, and who may call it.

## Archive

| Keep | Why |
| --- | --- |
| Source with history and tags | Removed code [can be found again](https://abseil.io/resources/swe-book/html/ch15.html#why_is_deprecation_so_hardquestion_mark) |
| Final data export in an open format, with its schema | A CSV without column meanings is not an archive |
| The plan, the reason, the migration guide | The next person asks why it went |
| Records that law or a contract says to keep | Ask the owner how long. Don't guess a legal period |

- Say where, who can read it, and when it is deleted.
- **Don't** archive secrets, or personal data without a reason and an end date. If a deletion rule
  applies to the data, it applies to the archive too.
- Restore the backup once before the point of no return. An untested backup is a hope.
