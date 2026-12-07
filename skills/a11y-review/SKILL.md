---
name: a11y-review
description: "Review a web UI diff or repo for WCAG 2.2 accessibility (A/AA) — \"is this accessible\", \"a11y review\", \"check this against WCAG\", \"will screen readers / keyboard users manage this\", \"is this OK on mobile for accessibility\". Reports each finding by success criterion, level and file:line with a fix and a W3C link, including what's new in 2.2 (target size, dragging, focus not obscured, accessible authentication). React/TSX and plain HTML/CSS. Read-only. Not visual design — that's skill-tree:ui-designer."
user-invocable: true
allowed-tools: Read, Grep, Glob, Bash
---

# A11y Review

Find WCAG 2.2 Level A and AA failures in a web UI diff or repo, and report them by success
criterion, level and file:line, each with a concrete fix and a W3C link. Read-only: report,
don't edit, unless the user asks for the fixes afterwards.

The bar is [WCAG 2.2](https://www.w3.org/TR/WCAG22/) (W3C Recommendation), explained in
[Understanding WCAG 2.2](https://www.w3.org/WAI/WCAG22/Understanding/). Custom widgets are
checked against the [ARIA Authoring Practices Guide](https://www.w3.org/WAI/ARIA/apg/).
4.1.1 Parsing was removed in 2.2. Don't report under it.

## How it pairs with other skills

| | Owns | Here |
| --- | --- | --- |
| **a11y-review** (this) | Pass/fail against WCAG 2.2 A/AA, by criterion | — |
| `skill-tree:ui-designer` | How it looks: focus-ring style, hit-area padding, accent and contrast choices | Link to its rules for the *how*; this skill gives the bar |
| `skill-tree:site-launch` | What a site needs off the page: share cards, feeds, sitemap, a Lighthouse run | Its Lighthouse a11y score is a smoke test, not a WCAG review |

## 1. Pick the scope

- **Diff** (default when the branch has changes): `git diff --name-only --diff-filter=d
  <base>...HEAD`, where `<base>` is the upstream or `origin/main`. Review the changed lines,
  but read enough around them to judge. A label may be in the parent component, and a focus
  style in a global stylesheet.
- **Repo**: the user says "whole repo", or there's no diff. Start from the root layout
  (`index.html`, `app/layout.tsx`), global CSS, shared components (Button, Modal, Input,
  Nav), then forms and auth screens.

## 2. Run the checker

```bash
skill-tree a11y-review .                           # a repo (honours .gitignore)
git diff --name-only --diff-filter=d origin/main... | xargs -r skill-tree a11y-review
skill-tree a11y-review src/ --json                 # same findings, machine-readable
skill-tree a11y-review . --level A                 # only Level A
```

**Claude:** on a whole repo, delegate the run to the `checker-summarizer` subagent and ask it
to keep each hit's rule, criterion, level and file:line. **No subagents:** run it yourself.

If `skill-tree` isn't on `PATH`:
`"${CLAUDE_PLUGIN_ROOT:-${SKILL_TREE_DIR:-$HOME/projects/skill-tree}}/skills/a11y-review/scripts/a11y-review"`.

Exit `0` = no hits, `1` = hits, `2` = a path doesn't exist or there was nothing scannable
(HTML, CSS/SCSS/Less, JS/JSX/TS/TSX, Vue/Svelte, web app manifests). Each hit has a rule id,
a criterion and level, file:line, the line, a `fix:` and a W3C `ref:`. The rule-to-criterion
map is in [references/criteria.md](references/criteria.md).

Hits are **leads, not verdicts**. Open each one and confirm it. Drop false positives with a
one-line reason. A 16px link inside a paragraph is the 2.5.8 inline exception. A
`maxLength={1}` digit box whose paste handler fills every box passes 3.3.8. A clickable `div`
that duplicates a real button nearby is a 2.1.1 pass (still worth a low note). A line opts out
with `a11y-review: ignore` in a comment. Treat existing ignores as claims to check.

## 3. Read for what grep can't see

The checker finds what's *missing* on one tag. Most real failures need reading: whether a
name is *right*, whether focus *moves*, whether a drag has an alternative. Load the
references the code touches:

| Reference | Read especially for |
| --- | --- |
| [new-in-2-2.md](references/new-in-2-2.md) | 2.4.11 sticky header hides focus, 2.5.7 drag-only reorder, 2.5.8 target size, 3.2.6 help location, 3.3.7 re-asking data, 3.3.8 login/MFA/CAPTCHA |
| [names-and-labels.md](references/names-and-labels.md) | alt quality, icon buttons, label-in-name (2.5.3), form labels/errors, `autocomplete` (1.3.5), `lang` |
| [keyboard-and-focus.md](references/keyboard-and-focus.md) | clickable divs, focus order, focus visibility, hover content (1.4.13), SPA focus management |
| [aria-patterns.md](references/aria-patterns.md) | custom dialog/menu/tabs/combobox/switch against the APG, live regions (4.1.3), landmarks |
| [mobile.md](references/mobile.md) | pinch zoom, reflow at 320px (1.4.10), orientation lock (1.3.4), gestures and down-events (2.5.1/2.5.2) |
| [visual.md](references/visual.md) | contrast 4.5:1 / 3:1 (1.4.3/1.4.11), color-only cues, text spacing, motion |

Every diff gets a pass for the 2.2 additions. They're the ones older audits miss. A diff that
touches login, MFA or password reset always gets the 3.3.8 section. A diff that adds a sticky
or fixed element always gets 2.4.11.

**React specifics to check while reading**: `aria-*` props are kebab-case in JSX
(`aria-label`, not `ariaLabel`). `htmlFor`/`id` pairs built with `useId()` rather than
hard-coded ids that duplicate. Component props that swallow `aria-label` without forwarding
it. Portals that put popovers at the end of `<body>`. Route changes that leave focus on a
removed link. `role="status"` regions that mount together with their message, which
announces nothing.

## 4. Browser checks, when you can run the page

Contrast, focus visibility, focus obscured, reflow and zoom are rendered properties. If a dev
server or a static build is available, check them:

- Tab through the changed screen: every stop visible (2.4.7), never fully hidden (2.4.11), in
  a sensible order (2.4.3), Escape closes overlays (2.1.2, 1.4.13).
- At 320px wide, and at 400% zoom on 1280px: no sideways page scroll (1.4.10). Rotate (1.3.4).
- Screenshots at mobile and desktop widths: `skill-tree:ui-designer` has the headless Chrome
  commands.

If you can't run it, list these under **Not checked**. Don't guess contrast from class names.

## 5. Report

Group by success criterion in numeric order. Head each group with its number, name, level,
`[new in 2.2]` where it applies, and the Understanding URL built from the slug in
[references/criteria.md](references/criteria.md). Don't guess a URL. One row per confirmed
finding. **Where** is `file:line`. For something absent (no skip link, no `scroll-padding`),
use the line or file where it belongs.

```markdown
### 2.5.8 Target Size (Minimum) — AA [new in 2.2] — https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
| Where | Issue | Fix |
| --- | --- | --- |
| `src/Toolbar.tsx:12` | Icon buttons are 16×16 (`h-4 w-4`) and flush, so the spacing exception fails | `min-h-6 min-w-6` (24px), or a 4px+ gap and padding |
```

Then, briefly:

- **Summary line**: count by level, e.g. "3 A, 2 AA failures". Say whether the screen
  meets AA as far as the review could tell.
- **Dropped leads**: checker hits judged false positives, one line each with the exception or
  reason.
- **Not checked**: what needs a browser or a person (contrast on images, screen reader
  announcements, the browser checks in step 4) and why it wasn't done.
- A clean result is a valid result. Say "no A/AA failures found" plainly. Don't pad with
  AAA or best-practice items dressed up as failures. Label any you include as advisory.
