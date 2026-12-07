# ARIA patterns (WAI-ARIA Authoring Practices Guide)

For custom widgets, 4.1.2 is met by following the APG pattern: its roles, states and keyboard
model. Source: <https://www.w3.org/WAI/ARIA/apg/>. When reviewing a custom widget, open its
pattern page and compare the keyboard table line by line.

## Read me first: no ARIA is better than bad ARIA

<https://www.w3.org/WAI/ARIA/apg/practices/read-me-first/>

- **A role is a promise.** `role="button"` promises Enter/Space and focusability. ARIA adds no
  behavior, so the author must script it.
- **ARIA can cloak semantics.** `<a role="menuitem">` stops being announced as a link.
  `<ul role="navigation">` loses its list. Misplaced roles break more than they fix.
- So: use a native element first (`<button>`, `<a href>`, `<input type="checkbox">`,
  `<details>`/`<summary>`, `<dialog>`). Reach for ARIA only for widgets HTML doesn't have.

Common bad-ARIA leads: `role="button"` on a `<button>` (redundant), `aria-label` on a
`<div>`/`<span>` with no role (generic elements prohibit naming), `aria-hidden="true"` on
something focusable or on an ancestor of focus, `role="presentation"` on a table of data
([F92](https://www.w3.org/WAI/WCAG22/Techniques/failures/F92)), `role="menu"` on site
navigation (menus are app menus with arrow-key behavior, not nav link lists).

## Button

<https://www.w3.org/WAI/ARIA/apg/patterns/button/>

`role="button"` (or `<button>`). Enter and Space activate. Toggle: `aria-pressed="true|false"`
with a fixed label. Unavailable: `aria-disabled="true"`. After activation, focus moves into a
dialog it opens. Back to the opener when the dialog closes. Stays put for in-place actions.

## Disclosure (show/hide)

<https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/>

A `button` with `aria-expanded="true|false"`, and optionally `aria-controls` to the panel.
Enter/Space toggle. Focus stays on the button. Native `<details><summary>` does all of this.
Accordions and mobile nav toggles are disclosures. The common miss: a hamburger button with
no `aria-expanded` and no name.

## Dialog (modal)

<https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/>

- `role="dialog"`, `aria-modal="true"`, named by `aria-labelledby` (its visible title) or
  `aria-label`.
- On open, focus moves inside: usually the first focusable element, or a `tabIndex={-1}`
  title when the content is long, or the least destructive button for irreversible actions.
- Tab and Shift+Tab cycle inside and wrap. Escape closes. Content behind is inert.
- On close, focus returns to the trigger, unless it's gone.
- Native `<dialog>` with `showModal()` gives inertness and Escape
  ([H102](https://www.w3.org/WAI/WCAG22/Techniques/html/H102)). Radix, Headless UI and React
  Aria dialogs implement the pattern. A hand-rolled `<div className="modal">` usually misses
  focus-in, the trap, Escape and focus return.

## Menu button

<https://www.w3.org/WAI/ARIA/apg/patterns/menu-button/>

Button with `aria-haspopup="menu"` (or `true`) and `aria-expanded`. The menu is `role="menu"`
with `role="menuitem"` children. Enter, Space or Down opens it and focuses the first item. Up
optionally focuses the last. Arrow keys move inside the menu. Use this for app actions ("⋯"
row menus), not site navigation. Site nav is a list of links in `<nav>`, maybe with
disclosures.

## Tabs

<https://www.w3.org/WAI/ARIA/apg/patterns/tabs/>

`role="tablist"` (named) > `role="tab"` with `aria-selected` and `aria-controls` >
`role="tabpanel"` with `aria-labelledby` to its tab. Tab enters the tablist on the active tab
and leaves it to the panel. Left/Right move between tabs and wrap. Home/End are optional.
Inactive tabs get `tabIndex={-1}` (roving tabindex). A panel with no focusable content gets
`tabIndex={0}`.

## Combobox

<https://www.w3.org/WAI/ARIA/apg/patterns/combobox/>

The input has `role="combobox"`, `aria-expanded`, and `aria-controls` to the popup
(`listbox`, or `grid`/`tree`/`dialog` with `aria-haspopup`). Also `aria-autocomplete` where
relevant, and `aria-activedescendant` to the highlighted option. DOM focus stays on the input.
Down opens and moves into the popup. Escape closes. Enter accepts. Hand-rolled autocompletes
nearly always miss `aria-activedescendant` and Escape. Prefer a library that implements the
pattern, or a native `<select>` / `<datalist>`.

## Switch

<https://www.w3.org/WAI/ARIA/apg/patterns/switch/>

`role="switch"` with `aria-checked="true|false"` (or `<input type="checkbox" role="switch">`).
Space toggles, Enter optionally. The label doesn't change with state.

## Alert and status messages (4.1.3)

<https://www.w3.org/WAI/ARIA/apg/patterns/alert/>,
<https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html>

Status messages ("3 results", "Saved", "5 errors", "Uploading 40%") must be announced without
moving focus.

- Success and results: `role="status"` (polite,
  [ARIA22](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA22)).
- Errors and warnings: `role="alert"` (assertive,
  [ARIA19](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA19)). Use it only for
  time-sensitive messages.
- Progress and logs: `role="log"` / `aria-live`.
- **The live region must already be in the DOM before its text changes.** Screen readers
  ignore a `role="status"` element mounted together with its message. Render the container
  empty and update its text. Alerts present at page load aren't announced.
- Toast libraries: check that they render into a persistent live region. Don't auto-dismiss
  errors quickly.
- [F103](https://www.w3.org/WAI/WCAG22/Techniques/failures/F103): status not exposed through
  role or properties.

## Keyboard model: roving tabindex vs aria-activedescendant

<https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/>

A composite widget (tablist, toolbar, listbox, grid, menu) is **one** Tab stop, with arrow
keys inside it.

- **Roving tabindex**: the current item is `tabIndex={0}` and the rest are `-1`. On an arrow
  key, swap them and call `.focus()`. The browser scrolls it into view.
- **aria-activedescendant**: the container keeps focus and points at the active child's id.
  You scroll it into view yourself.

Positive tabindex is never the answer.

## Landmarks (1.3.1, 2.4.1)

<https://www.w3.org/WAI/ARIA/apg/practices/landmark-regions/>

One `<main>`. One page-level `<header>` (banner) and `<footer>` (contentinfo). `<nav>` for
navigation, labeled when there's more than one (`aria-label="Primary"`, not "Primary
navigation"). `<section>` is a region only when named. Use `<search>` (or `role="search"`) for
site search. Don't put content outside landmarks.
