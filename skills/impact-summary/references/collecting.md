# Collecting the evidence

All commands only read. `gh auth status` first: it shows which account and host you are on, which
may not be the work one.

## The lists

```bash
WHO=@me; FROM=2026-07-01; TO=2026-12-31
SCOPE=(--owner acme)          # or: --repo acme/api --repo acme/web, or () for everything

# 1. Merged PRs they wrote
gh search prs --author "$WHO" --merged-at "$FROM..$TO" "${SCOPE[@]}" --limit 1000 \
  --json number,title,repository,url,closedAt,labels

# 2. Commits on the default branch (find the ones that never had a PR)
gh search commits --author "$WHO" --author-date "$FROM..$TO" --merge=false "${SCOPE[@]}" \
  --limit 1000 --json sha,commit,repository,url

# 3. Other people's PRs they reviewed
gh search prs --reviewed-by "$WHO" --merged-at "$FROM..$TO" "${SCOPE[@]}" --limit 1000 \
  --json number,title,repository,url,author,commentsCount -- "-author:$WHO"

# 4. Commits that credit them as co-author, for work merged under someone else's name
gh search commits '"Co-authored-by: Their Name"' --author-date "$FROM..$TO" "${SCOPE[@]}" \
  --limit 1000 --json sha,commit,repository,url
```

Variables don't survive between separate shell calls: set them again in each one, or write the
values in.

Flags: [`gh search prs`](https://cli.github.com/manual/gh_search_prs),
[`gh search commits`](https://cli.github.com/manual/gh_search_commits). Save each list to a
temporary file and work from that, so you search once.

## Is the list whole?

- `--limit` defaults to 30. Always set it.
- GitHub returns [at most 1,000 results per search](https://docs.github.com/en/rest/search/search).
  A list of exactly 1,000 is cut off: split the dates and join the parts.
- The same page says a slow search can return part of the matches and set `incomplete_results`.
  When the list looks short, compare it with the total:
  `gh api -X GET search/issues -f q="is:pr author:$WHO merged:$FROM..$TO" --jq '.total_count,.incomplete_results'`
  (add `org:acme` or `repo:acme/api` to match the scope).
- Search is limited to 30 requests a minute, and each 100 results is one request. Run the lists one
  at a time, not in parallel, and don't loop over repos when `--owner` does it in one.
- **A failed search is not an empty one.** On a 403 or any non-zero exit, wait a minute and retry.
  If it still fails, report that list as not collected, never as "no reviews given".
- Commit search covers [only the default branch](https://docs.github.com/en/search-github/searching-on-github/searching-commits).
- Commits made with an email that isn't linked to the GitHub account don't match `--author`. Try
  `--author-email` when a repo the user names comes back empty.
- Work on another host (GitLab, an enterprise server) is not in the list. Say so if a repo's
  remote points there.

## Clean it

| Drop or merge | How to spot it |
| --- | --- |
| Commit that belongs to a PR | Message ends in `(#123)`, or the commit lookup below finds a merged PR |
| Bot work | Author or title from Dependabot, Renovate, release bots |
| Vendored, generated or lock files | Huge line count, paths like `vendor/`, `dist/`, `*.lock` |
| Reverted work | A later "Revert …" PR, often by someone else (see below). If it was fixed and landed again, count the final version once |
| Someone else's work under this name | "On behalf of", a cherry-pick of a teammate's commit |

Merge and rebase merges leave no PR number in the message, so look up each leftover commit:
`gh api repos/acme/api/commits/<sha>/pulls --jq '.[] | select(.merged_at) | .number'`.

A `Co-authored-by:` line means shared work: keep the item and name the other person.

Keep the dropped groups in mind for the scope line: "left out 14 dependency bumps".

## Open the ones that matter

Sort the cleaned list by theme from the titles, then open the PRs that could carry a headline:
about 15 to 25 in a half year *(ours)*.

```bash
gh pr view 123 --repo acme/api \
  --json title,body,url,mergedAt,author,closingIssuesReferences,commits,reviews,comments,files
```

**Check each headline PR for a revert**, by anyone, up to today and not only to the end of the range:
`gh search prs "revert in:title" --repo acme/api --merged --merged-at ">=<its merge date>" --limit 100 --json number,title,body,url`.

Look for:

- **Why**: the linked issue, incident or design doc. It often holds the "before" number.
- **Result**: comments after the merge, a follow-up PR, a changelog, a dashboard link.
- **Reach**: who uses it now. `gh search code "<package or function name>" --owner acme --limit 1000 --json repository,path`
  finds other repos that adopted it: count the repos, not the matches. It uses an older search
  engine, so no match doesn't prove that nobody uses it.
- **People**: co-authors, and PRs by others that build on it.

For reviews, a count says little. Open a few with the highest `commentsCount` and look for a review
that changed the design or stopped a bug. `gh pr view` leaves out comments on lines of code; read
them with `gh api --paginate repos/acme/api/pulls/123/comments`.

## What GitHub can't show

Design talks, mentoring, interviews, incident command, roadmap work, most decisions. Commits on
a teammate's PR are easy to miss too: after a squash merge, only a co-author line shows them. Ask
for all of it in *Gaps*, by name: "Did you mentor anyone, lead an incident or write a design doc in this period?"
A repo's `docs/`, ADRs and postmortems with the person's name on them do count as evidence.
