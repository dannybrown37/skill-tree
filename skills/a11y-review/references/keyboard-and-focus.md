# Keyboard and focus

Everything works from a keyboard, focus goes where it should, and you can always see it.
2.4.11 Focus Not Obscured is in [new-in-2-2.md](new-in-2-2.md).

## 2.1.1 Keyboard — A

<https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html>

All functionality works from a keyboard, unless the function needs a path (freehand drawing).

- **Fails** ([F54](https://www.w3.org/WAI/WCAG22/Techniques/failures/F54)): a function wired
  only to pointer events (`onClick` on a `<div>`, `onMouseEnter`-only menus, drag-only).
  ([F42](https://www.w3.org/WAI/WCAG22/Techniques/failures/F42)) A fake link (`<span
  onClick={() => navigate(...)}>`).
- **Fix**: use the native element. `<button>` gives focus, Enter and Space, and the role for
  free. `<a href>` gives navigation, middle-click and the context menu.

```tsx
// bad: no role, no focus, no keys (4.1.2 + 2.1.1)
<div className="card" onClick={() => open(id)}>…</div>

// good
<button type="button" className="card" onClick={() => open(id)}>…</button>

// if it truly can't be a button (APG: "a role is a promise")
<div role="button" tabIndex={0} onClick={act}
     onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); act(); } }}>…</div>
```

A card with a link inside it shouldn't be a clickable `div` either. Make the heading's `<a>`
the target and stretch its hit area with a `::after` overlay.

## 2.1.2 No Keyboard Trap — A

<https://www.w3.org/WAI/WCAG22/Understanding/no-keyboard-trap.html>

If focus can get in, it can get out with the keyboard. A modal *contains* Tab on purpose, but
Escape closes it, so it's not a trap. Embedded editors, iframes and maps that swallow Tab need
a documented way out.

## 2.4.3 Focus Order — A

<https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html>

Focus order preserves meaning. With no tabindex, it's DOM order.

- **Fails** ([F44](https://www.w3.org/WAI/WCAG22/Techniques/failures/F44)): positive
  `tabindex` values. The APG says authors are "strongly advised NOT to use these values"
  ([Keyboard interface](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/)).
  ([F85](https://www.w3.org/WAI/WCAG22/Techniques/failures/F85)) A dialog or menu that isn't
  next to its trigger in focus order. A CSS `order`, `flex-direction: row-reverse` or grid
  placement that makes visual order disagree with DOM order.
  ([C27](https://www.w3.org/WAI/WCAG22/Techniques/css/C27)) The fix is to make the DOM order
  match the visual order.
- `<div tabIndex={0}><button/></div>` makes focus stop twice on one control.
- Portals: a React portal renders at the end of `<body>`, so a non-modal popover's content is
  far from its trigger in Tab order. Move focus into it on open and back on close, or keep it
  in place.

## 2.4.7 Focus Visible — AA

<https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html>

There's a visible focus indicator for keyboard users. Under 1.4.11 it needs 3:1 against
adjacent colors. 2.4.13 Focus Appearance (AAA) sets size rules.

- **Fails** ([F78](https://www.w3.org/WAI/WCAG22/Techniques/failures/F78)): `:focus {
  outline: none }` with nothing in its place. An outline the same color as the background. A
  border that hides the ring. ([F55](https://www.w3.org/WAI/WCAG22/Techniques/failures/F55))
  Script that calls `blur()` on focus.
- **Fix** ([C45](https://www.w3.org/WAI/WCAG22/Techniques/css/C45)): style `:focus-visible`.
  It fires for keyboard focus, not mouse clicks, so there's nothing to suppress.

```css
/* bad */
button:focus { outline: none; }

/* good */
:focus-visible { outline: 2px solid #1d4ed8; outline-offset: 2px; }
```

Tailwind: `focus:outline-none` is fine only if paired with `focus-visible:ring-2` (or
outline/shadow). `skill-tree:ui-designer` rule 6 has the site-wide pattern and the skip link.

## 2.4.1 Bypass Blocks — A

<https://www.w3.org/WAI/WCAG22/Understanding/bypass-blocks.html>

A skip link to `<main>`, or landmarks plus headings. It's best as the first focusable element,
visible on focus. See [aria-patterns.md](aria-patterns.md) for landmarks.

## 1.3.2 Meaningful Sequence — A

If order changes meaning, the DOM order reads correctly. CSS reordering is the usual culprit,
same as 2.4.3.

## 1.4.13 Content on Hover or Focus — AA

<https://www.w3.org/WAI/WCAG22/Understanding/content-on-hover-or-focus.html>

Tooltips and hover cards are:

- **Dismissible**: Escape closes them without moving the pointer or focus.
- **Hoverable**: the pointer can move onto them.
- **Persistent**: they stay until dismissed or the trigger loses hover/focus.

Content that appears on hover must also appear on focus (2.1.1).
[F95](https://www.w3.org/WAI/WCAG22/Techniques/failures/F95): not hoverable.
[F114](https://www.w3.org/WAI/WCAG22/Techniques/failures/F114): not dismissible. Native
`title` tooltips are exempt. What to read for: `onMouseEnter`/`:hover`-only reveal, tooltips
with `pointer-events: none` and a gap, no Escape handler.

## 3.2.1 On Focus, 3.2.2 On Input — A

<https://www.w3.org/WAI/WCAG22/Understanding/on-input.html>

Focusing something doesn't change context (navigate, submit, open a new window). Changing a
setting doesn't either, unless the user was told first. A `<select onChange={navigate}>`
fails 3.2.2. Add a "Go" button, or say so in the label.

## 2.1.4 Character Key Shortcuts — A

Single-key shortcuts (`/` for search, `j`/`k`) can be turned off or remapped, or only work
while the component has focus. Speech users trigger them by accident.

## Focus management in SPAs

Not one criterion, but it's where 2.4.3 and 2.1.1 fail in React apps:

- On route change, move focus to the new page's `<h1>` (with `tabIndex={-1}`) or announce
  the title. Otherwise focus stays on a link that no longer exists.
- When a dialog closes, return focus to its trigger. When an element is deleted, move focus
  to the next logical item. The APG says focus otherwise falls to `<body>`.
