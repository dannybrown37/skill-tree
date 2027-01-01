---
name: open-pr
description: "Open a pull request that a busy reviewer can understand in 30 seconds, or write or fix its description — \"open a PR\", \"ship this\", \"write the PR description\", \"this PR body is too long\", \"add a diagram and screenshots to the PR\". One sentence first, then a Mermaid diagram, screenshots for visible changes, and at most 5 bullets. Checks the diff, text and pictures for secrets and personal data before anything is pushed. Not for cutting a big branch into several PRs (skill-tree:split-pr), or commenting on someone else's PR (skill-tree:review-others)."
user-invocable: true
allowed-tools: Read, Grep, Glob, Bash, Edit, Write
---

# Open PR

Reviewers skim. Show the change with pictures, and keep the words for what a picture can't say.

```
branch + diff ─► checks pass ─► privacy check ─► body ─► push ─► PR ─► link
```

The repo's own rules win: read its `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md` and PR template
first. If there is a template, keep its headings and put the parts below inside them.

If the user only wants the text, do steps 1, 3 and 4, print it, and stop.

## 1. Know the change

```bash
base=$(gh repo view --json defaultBranchRef -q .defaultBranchRef.name)
git fetch -q origin "$base"
git status --short
git --no-pager log --oneline "origin/$base"..HEAD
git --no-pager diff "origin/$base"...HEAD
gh pr list --head "$(git branch --show-current)"      # one may be open already: update it
gh repo view --json visibility -q .visibility
```

- On the default branch? Make a feature branch first. Never push to the default branch.
- Uncommitted files: commit only those that belong to this work. Name the rest to the user.
- One PR is one thing a person can try or review alone. Steps of a plan are commits, not PRs. If
  the branch holds unrelated work, say so and offer `skill-tree:split-pr`.

## 2. Run the checks

Run the repo's own lint, type check and the tests for what changed. Fix what fails. Report only
what you ran: never write "tests pass" for a run you didn't see.

## 3. Privacy check

A PR is hard to take back: GitHub emails its text to watchers, and pushed commits can stay
reachable after a force-push. Check **before** the push, and for a public repo treat every word as published.

Look at the diff, commit messages, branch name, title, body and every picture for:

- Secrets: keys, tokens, passwords, `.env` values, signed or private links.
- People: real names, emails, phone numbers, addresses, health or money data, customer records.
- The user's machine and work: home folder paths, internal hostnames and IP addresses, employer
  or client names, ticket text, chat quotes.
- Pasted logs, test data and sample output. These leak most often.

Use made-up or seed data instead. If a secret is already in a commit, stop and tell the user: it
must be replaced at its source, and removing the line is not enough. If you can't tell whether
something is private, ask.

Add no AI attribution (co-author lines, "Generated with", session links) unless the user or the
repo asks for it.

## 4. Write the body

In this order:

1. **One sentence**: what the PR does and why. No heading above it.
2. **Mermaid diagram** of the change: a flow, a before/after, or the path the data takes. About
   10 boxes or fewer, with plain words in them. Skip it only when the change is trivial, such as
   a typo or a version bump.
3. **Screenshots**, if anything visible changed. See below.
4. **At most 5 short bullets**, only those that apply: what you tested and the result, what to do
   before or after the merge, choices the reviewer must make, what you left out.

No essays, no list of files, no retelling of the diff. Example, for a made-up app:

````markdown
Saving a note now works with no connection, because notes typed on a train were lost.

```mermaid
flowchart LR
  A[Save] --> B{Online?}
  B -->|yes| C[(Server)]
  B -->|no| D[Queue on the phone] -->|back online| C
```

| | Before | After |
|---|---|---|
| Phone | ![Save fails](…) | ![Saved, waiting to send](…) |

- **Tested:** unit tests for the queue; one browser test that saves offline, then reconnects.
- **Your call:** the queue keeps 100 notes. More would need a storage prompt.
- **Left out:** pictures in offline notes.
````

Title: follow the repo's style (`git log` shows it). Say what changes for the user, not which
file you edited.

### Screenshots

- Phone (about 390 px wide) and desktop (about 1280 px), before and after for an existing screen.
- Use demo data only. Open every picture and look at it: check that it shows the change, and check
  the corners for names, tabs, paths and notifications.
- `gh` can't upload pictures. If the repo already keeps PR pictures in a folder, commit small JPGs
  there and link them by commit, so they still load when the branch is gone:
  `https://github.com/<owner>/<repo>/blob/<sha>/<path>.jpg?raw=true`
- If it has no such folder, ask before adding picture files to its history. The other way is for
  the user to drag them into the PR on the web. Say where the files are.

## 5. Push and open

```bash
git push -u origin "$(git branch --show-current)"
gh pr create --base "$base" --title "<title>" --body-file <file>
gh pr view --web
```

- Use `--body-file`, not `--body`: the shell would run the backticks.
- Ready for review, not draft, unless the user or the repo prefers drafts or work is unfinished.
- To update a PR that is already open, use `gh pr edit --body-file <file>`. Keep text that other
  people added.
- Never merge, force-push, skip hooks (`--no-verify`) or request reviewers unless asked.

Then check that the PR shows the right base and commits and that the pictures load. Give the user
the link, what you tested, and anything they must decide.
