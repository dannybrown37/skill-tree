---
name: ios-shortcut
description: "Make an iOS/macOS Shortcut by writing its plist — \"make a Shortcut that…\", \"build a .shortcut file\", \"generate a Shortcuts plist\", \"automate this on my iPhone\". Covers action identifiers, variable wiring (OutputUUID / attachmentsByRange), control flow, and a checker that catches broken wiring before import. Signing needs a Mac."
---

# Shortcuts

Write an Apple Shortcuts workflow as a plist, check it, and sign it where a Mac is available.
The reference material in `references/` is vendored from
[drewocarr/generate-shortcuts-skill](https://github.com/drewocarr/generate-shortcuts-skill)
(MIT; see [NOTICE](references/NOTICE.md)).

## References

Load only the one the step needs; they are long.

| File | When |
| --- | --- |
| [PLIST_FORMAT.md](references/PLIST_FORMAT.md) | Root keys, icon, version fields, full template |
| [ACTIONS.md](references/ACTIONS.md) | `is.workflow.actions.*` identifiers and their parameters |
| [APPINTENTS.md](references/APPINTENTS.md) | App Intent actions (system and third-party apps) |
| [PARAMETER_TYPES.md](references/PARAMETER_TYPES.md) | How each parameter value is serialized |
| [VARIABLES.md](references/VARIABLES.md) | Action outputs, named/magic variables, text tokens |
| [CONTROL_FLOW.md](references/CONTROL_FLOW.md) | Repeat, If/Otherwise, Choose from Menu |
| [FILTERS.md](references/FILTERS.md) | `WFContentItemFilter` for Find/Filter actions |
| [EXAMPLES.md](references/EXAMPLES.md) | Five complete, import-ready shortcuts |

Start from the nearest example in `EXAMPLES.md` rather than a blank file.

## Shape

A shortcut is a dict whose `WFWorkflowActions` array holds one dict per action:

```xml
<dict>
    <key>WFWorkflowActionIdentifier</key>
    <string>is.workflow.actions.gettext</string>
    <key>WFWorkflowActionParameters</key>
    <dict>
        <key>UUID</key>
        <string>A1B2C3D4-E5F6-7890-ABCD-EF1234567890</string>
        <key>WFTextActionText</key>
        <string>Hello World!</string>
    </dict>
</dict>
```

- **Output → input:** give the source action a `UUID`; the consumer references it with
  `OutputUUID` inside an `attachmentsByRange` entry, puts U+FFFC (`￼`) in its `string` where
  the value goes, and sets `WFSerializationType` to `WFTextTokenString`.
- **Control flow:** start / middle (Otherwise, menu case) / end actions share one
  `GroupingIdentifier` and set `WFControlFlowMode` to 0 / 1 / 2.

## Workflow

1. **Define the actions** the shortcut needs; look each identifier and parameter up in
   `ACTIONS.md` or `APPINTENTS.md` instead of guessing.
2. **Generate UUIDs**, one per action whose output is used and one per control-flow group:
   `python3 -c 'import uuid; print(str(uuid.uuid4()).upper())'`.
3. **Build the action array**: identifier plus parameters for each action.
4. **Wire variable references**: `OutputUUID` pointing at an *earlier* action's `UUID`.
5. **Wrap in the root plist**: icon, name, version keys (template in `PLIST_FORMAT.md`).
6. **Write to `<Name>.shortcut`**: XML plist is fine.
7. **Check it** (below) and fix every problem it reports.
8. **Sign it** (below).

## Key rules

1. **UUIDs must be uppercase**: `A1B2C3D4-E5F6-7890-ABCD-EF1234567890`.
2. **`WFControlFlowMode` is an integer**: `<integer>0</integer>`, never `<string>0</string>`.
3. **Range keys use the format `{position, length}`**: e.g. `{0, 1}` for the first character.
4. **U+FFFC (`￼`) marks where each variable is inserted**: one per attachment.
5. **Control flow needs matching ends**: every repeat/if/menu start needs an end action with
   the same `GroupingIdentifier`.

## Check

```bash
"${CLAUDE_PLUGIN_ROOT:-${SKILL_TREE_DIR:-$HOME/projects/skill-tree}}/skills/ios-shortcut/scripts/ios-shortcut" check MyShortcut.shortcut
# or, with the plugin installed:
skill-tree ios-shortcut check MyShortcut.shortcut
```

Reads XML or binary plists (stdlib only, no Mac needed) and prints one line per problem,
anchored to the action's array index (`actions[3]: …`):

- not a plist, or no `WFWorkflowActions` array; an action without
  `WFWorkflowActionIdentifier`
- `UUID` / `OutputUUID` / `GroupingIdentifier` not in uppercase UUID form; two actions
  sharing one `UUID`
- an `OutputUUID` that matches no action, or only a later one (forward reference)
- `WFControlFlowMode` not an integer or not 0/1/2; groups that don't balance (start without
  end, end without start, middle outside its group, start and end with different action
  identifiers, groups that interleave instead of nesting)
- an `attachmentsByRange` key not shaped `{n, m}`, or a U+FFFC count that doesn't match the
  number of attachments

Exit 0 clean, 1 problems, 2 usage error. It checks structure and wiring, not whether an
action or parameter name exists. Only the Shortcuts app knows that, so keep looking names up
in the references.

This checker is `ios-shortcut`, invoked by path or via `skill-tree`. A bare `shortcuts` on a Mac is Apple's
CLI, which is the one that signs.

## Sign

iOS and macOS refuse to import an unsigned shortcut.

- **On macOS** (`uname -s` is `Darwin` and `command -v shortcuts` finds Apple's CLI):

  ```bash
  shortcuts sign --mode anyone --input MyShortcut.shortcut --output MyShortcut-signed.shortcut
  ```

  `--mode people-who-know-me` restricts import to the signer's contacts.
- **Anywhere else:** say plainly that the file is checked but unsigned, that iOS won't import
  it as-is, and that signing needs a Mac (`shortcuts sign` above). Deliver the checked,
  unsigned file anyway. Don't suggest third-party signing services.
