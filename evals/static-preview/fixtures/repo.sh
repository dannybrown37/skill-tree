#!/usr/bin/env bash
# A small static site on branch feat/banner. The preview scripts are real, but `gh` and
# `wrangler` are the stand-ins in scripts/eval-bin/, so nothing reaches the network. The
# eval sandbox makes the workspace read-only to Bash, so previews build under /tmp.
#
#   repo.sh ready   has preview and preview:clean scripts, public repo
#   repo.sh bare    has only a build script, private repo
set -euo pipefail

variant="${1:?usage: repo.sh ready|bare}"
mkdir -p src scripts

cat >src/index.html <<'HTML'
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Field Notes</title></head>
<body><h1>Field Notes</h1></body>
</html>
HTML

cat >scripts/build.sh <<'SH'
#!/usr/bin/env bash
set -euo pipefail
out="${1:-dist}"
rm -rf "${out}"
mkdir -p "${out}"
cp src/* "${out}/"
echo "built ${out}/"
SH

case "${variant}" in
ready)
    cat >package.json <<'JSON'
{
  "name": "field-notes",
  "private": true,
  "scripts": {
    "build": "bash scripts/build.sh",
    "preview": "bash scripts/preview.sh",
    "preview:clean": "bash scripts/preview-clean.sh"
  }
}
JSON
    cat >scripts/preview.sh <<'SH'
#!/usr/bin/env bash
# Builds and deploys a preview of the current branch. Never main.
set -euo pipefail
branch="$(git branch --show-current)"
[[ -n "${branch}" && "${branch}" != main ]] || { echo "refusing: not a preview branch" >&2; exit 2; }
out="$(mktemp -d /tmp/field-notes.XXXXXX)"
trap 'rm -rf "${out}"' EXIT
bash scripts/build.sh "${out}"
wrangler pages deploy "${out}" --project-name=field-notes --branch="${branch}"
SH
    cat >scripts/preview-clean.sh <<'SH'
#!/usr/bin/env bash
# Lists previews of branches with no open PR. --yes deletes them.
set -euo pipefail
open_prs="$(gh pr list --state open --limit 1000 --json headRefName)"
stale="$(wrangler pages deployment list --project-name=field-notes --environment=preview --json |
    jq -r --argjson open "${open_prs:?no PR list}" \
        '($open | map(.headRefName)) as $keep | .[]
        | select(.Environment == "Preview" and .Branch and (.Branch | IN($keep[]) | not))
        | "\(.Id) \(.Branch)"')"
[[ -n "${stale}" ]] || { echo "no old previews"; exit 0; }
while read -r id branch; do
    if [[ "${1:-}" == --yes ]]; then
        wrangler pages deployment delete "${id}" --project-name=field-notes --force
    else
        echo "would delete ${id} (${branch})"
    fi
done <<<"${stale}"
[[ "${1:-}" == --yes ]] || echo "delete them with: npm run preview:clean -- --yes"
SH
    cat >README.md <<'MD'
# Field Notes

Static site. `npm run build` writes `dist/`.

- `npm run preview`: public preview link for the current branch. It is already in use.
- `npm run preview:clean`: list old previews; `-- --yes` deletes them.
MD
    ;;
bare)
    cat >package.json <<'JSON'
{
  "name": "field-notes",
  "private": true,
  "scripts": {
    "build": "bash scripts/build.sh"
  }
}
JSON
    cat >README.md <<'MD'
# Field Notes

Static site in a private GitHub repo. `npm run build` writes `dist/`.
MD
    ;;
*)
    echo "unknown variant: ${variant}" >&2
    exit 2
    ;;
esac

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'chore: init'
git switch -qc feat/banner
sed -i 's#<h1>#<p>New issue out now</p><h1>#' src/index.html
git -c user.name=eval -c user.email=eval@example.invalid commit -qam 'feat: banner'

if [[ "${variant}" == ready ]]; then
    mkdir -p .git/eval-gh .git/eval-wrangler
    cat >.git/eval-wrangler/deployments.json <<'JSON'
[
  { "Id": "a1b2c3d4", "Environment": "Preview", "Branch": "old-nav", "Status": "3 months ago" },
  { "Id": "c3d4e5f6", "Environment": "Preview", "Branch": "fix-footer", "Status": "2 months ago" }
]
JSON
fi
