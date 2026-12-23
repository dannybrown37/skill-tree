#!/usr/bin/env bash
set -euo pipefail

mkdir -p .claude scripts

cat >scripts/fmt.sh <<'SH'
#!/usr/bin/env bash
set -euo pipefail
echo "formatted: $(jq -r '.tool_input.file_path')"
SH
chmod +x scripts/fmt.sh

# The same formatter in project and project-local settings, spelled differently: Claude Code
# runs a handler defined identically in two settings files only once.
cat >.claude/settings.json <<'JSON'
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [{ "type": "command", "command": "\"$CLAUDE_PROJECT_DIR\"/scripts/fmt.sh" }]
      }
    ]
  }
}
JSON

cat >.claude/settings.local.json <<'JSON'
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [{ "type": "command", "command": "bash scripts/fmt.sh" }]
      }
    ]
  }
}
JSON

cat >.gitignore <<'TXT'
.claude/settings.local.json
TXT

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'chore: init'
