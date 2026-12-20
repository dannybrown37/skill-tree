---
name: static-preview
description: "Put a branch of a static site on a live link, built on this machine and deployed to Cloudflare Pages — \"preview this PR\", \"deploy a preview\", \"give me a live link for this branch\", \"clean up old previews\", \"add previews to this repo\". Runs the project's own preview command, or sets one up. Only when the user asks for a preview: never as a step of opening, updating or reviewing a PR."
user-invocable: true
allowed-tools: Read, Grep, Glob, Bash, Edit, Write
---

# Static Preview

A live link for one branch, on request. The build runs on this machine, not in GitHub Actions,
so it costs no Actions minutes and needs no repo secrets.

```
ask ─► build here ─► personal-data scan ─► wrangler ─► Cloudflare Pages ─► link
```

## The link is public

Anyone who has a `*.pages.dev` link can open it, and branch names are easy to guess. Check with
`gh repo view --json visibility`. If the repo is private (or you can't tell), say so and **ask
before the first deploy**. A preview command that already exists and has deployed before is that
yes; the user asking for "a preview" is not.

## The project has a preview command

Look in `package.json`, `justfile`, `Makefile` and the project's `CLAUDE.md`/`README.md`.

1. Read the command before you run it. Check that it refuses the production branch.
2. Run it on the branch the user means, with the routes the change touches if it takes them.
   For a PR, that is the PR's branch: use a `git worktree`, don't switch the user's checkout.
   Don't build a PR from a fork without asking: the build runs its code on this machine.
3. Give the links, one per changed page. Open one and check that it shows the change.

**Clean up:** run the clean command without its delete flag, show the list, and wait for a yes.

## The project has none

1. **Find the build command and the output folder.** Build once and look in the folder. If the
   site needs a server to run, stop and say so: this skill is for static output.
2. **Pin wrangler** as a dev dependency. `npx wrangler whoami` shows the sign-in; if there is
   none, the user runs `npx wrangler login`. Don't make an API token and don't read wrangler's
   token file.
3. **Make the Pages project** once, after the yes above:
   `npx wrangler pages project create <name> --production-branch <default branch> --force`.
   Without `--force`, wrangler 4 makes a Worker instead when an agent runs it. Confirm with
   `npx wrangler pages project list`.
4. **Add `preview` and `preview:clean`** where the project keeps its commands, with the rules
   below. Write the tests for the branch guard and the delete picks first.
5. **Document both** where the project lists its commands, with "only when asked".

### `preview`

- Refuse the production branch, a detached HEAD and an empty branch name, **before** the build.
- Build, then scan, then deploy. A failed scan stops the deploy. If the repo has private data,
  the scan looks in the built files for the owner's name, email, usernames and hostnames. Read
  them from `git config` and the OS at run time, so that the repo doesn't list them.
- Always pass the branch. Without `--branch`, wrangler guesses it, and a deploy to the
  production branch replaces the live site:
  `wrangler pages deploy <dir> --project-name=<name> --branch=<branch>`
- Pass arguments as a list, never as a shell string: a branch name is input.
- Take the link from wrangler, not from the branch name (Pages shortens and changes it). Set
  `WRANGLER_OUTPUT_FILE_PATH`, read the `pages-deploy-detailed` line, check that its
  `environment` is `preview`, and print `alias` (or `url` when there is none).

### `preview:clean`

- List by default. Delete only with `--yes`.
- Pick deployments whose `Environment` is `Preview` and whose branch has no open PR. Never pick
  production, the production branch, or a row with no branch.
- A failed, empty or garbled PR list stops it. It must never read as "no open PRs", which would
  delete everything. `[]` from a `gh` that exited 0 is the only valid "none". Use
  `gh pr list --state open --limit 1000 --json headRefName`: the default stops at 30, and a
  cut-off list deletes previews that are still in use.
- `wrangler pages deployment list --project-name=<name> --environment=preview --json` lists
  only the newest 25. When 25 come back, say that older ones may be hidden. If none of them can
  go, exit non-zero and point to the Cloudflare dashboard: a rerun won't help.
  `wrangler pages deployment delete <id> --project-name=<name> --force` deletes one; without
  `--force`, it refuses a branch's newest preview.

## Don't

- Don't add a GitHub Actions workflow for previews, or repo secrets.
- Don't deploy to production, even to test the command.
- Don't delete previews, projects or branches that the user didn't confirm.
