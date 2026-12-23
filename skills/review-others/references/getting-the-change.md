# Getting the change

Read the change at the author's version, without touching the user's checkout: no `git checkout`,
`gh pr checkout`, `stash` or `reset`. Fetching is fine; it leaves the working tree alone.

## A pull request

```bash
gh pr view <n> --json title,body,author,isCrossRepository,baseRefName,headRefName,headRefOid,closingIssuesReferences,comments,reviews
gh pr diff <n>
gh pr checks <n>
gh api --paginate repos/<owner>/<repo>/pulls/<n>/comments   # inline comments
git fetch <remote> pull/<n>/head                            # works for forks too
git show FETCH_HEAD:<path>                                  # a whole file, as the PR has it
git grep <name> FETCH_HEAD                                  # callers, as the PR has them
```

- Use `--json`: when output is not a terminal, `gh pr view --comments` prints the comments
  *instead of* the title and description.
- `<remote>` is the one that points at the PR's repo. Check that `git rev-parse FETCH_HEAD` matches
  `headRefOid`, and use that SHA from then on: another fetch moves `FETCH_HEAD`.
- Not in a clone? `gh api -H 'Accept: application/vnd.github.raw' 'repos/<owner>/<repo>/contents/<path>?ref=<sha>'`.
- Don't read context from the user's working files. They are a different version, so line numbers
  and "this is missing" claims come out wrong.
- `isCrossRepository: true` means a fork: read it, and ask before running it.

## A branch

Run `git fetch <remote>`, then compare `<remote>/<base>...<remote>/<branch>`. The local copy of a
colleague's branch may be days old. Use local refs only when there is no remote, the fetch fails, or
the branch exists only locally, and say so in the report.

## To run it

Tests or a quick check need the files on disk. Export a copy, and never build in the user's checkout:

```bash
dir=$(mktemp -d) && git archive <sha> | tar -x -C "$dir"
```
