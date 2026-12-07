# What's new in WCAG 2.2 (A and AA)

The six A/AA criteria 2.2 added. Older audits and older linters miss them, so read every diff
for them. Sources: the spec at <https://www.w3.org/TR/WCAG22/> and each criterion's
Understanding page, linked in its heading.

## 2.4.11 Focus Not Obscured (Minimum) — AA

<https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html>

When something gets keyboard focus, author-created content must not hide it **entirely**.
Partly covered passes at AA. Fully visible is 2.4.12 (AAA).

- **Fails** ([F110](https://www.w3.org/WAI/WCAG22/Techniques/failures/F110)): a sticky
  header, sticky footer or non-modal cookie banner that completely covers the focused link as
  the user tabs down the page.
- **Passes**: a modal dialog (it takes focus); a disclosure, menu or combobox that closes
  when focus leaves it; content the user opened and can dismiss without moving focus
  (Escape on a chat popover).
- **Fix** ([C43](https://www.w3.org/WAI/WCAG22/Techniques/css/C43)): `scroll-padding` on
  the scroll container equal to the sticky bar's height.

```css
/* bad: 64px sticky header, focus scrolls under it */
header { position: sticky; top: 0; height: 4rem; }

/* good */
html { scroll-padding-top: 4rem; scroll-padding-bottom: 5rem; /* sticky footer too */ }
```

What to read for: `position: sticky|fixed` (or Tailwind `sticky`, `fixed`) on a header,
footer, toolbar or banner. If there's no matching `scroll-padding`, and the banner isn't
modal or dismissed on blur, report it. Confirm in a browser by tabbing.

## 2.5.7 Dragging Movements — AA

<https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html>

Anything done by dragging can also be done with a single pointer **without** dragging
(tap/click), unless dragging is essential. Keyboard support doesn't satisfy this. It's judged
separately (2.1.1). A swipe is a path-based gesture, so it isn't an alternative either (2.5.1).

- **Fails** ([F108](https://www.w3.org/WAI/WCAG22/Techniques/failures/F108)): drag-only
  sortable lists, kanban cards, sliders, carousels, file drop zones with no picker.
- **Passes**: tapping a slider track moves the thumb. Up/down buttons on a sortable item. A
  kanban "Move to…" menu. A drop zone that's also a `<button>` opening the file picker.
  Prev/next buttons on a carousel. Native scrolling is exempt.

```tsx
// bad: dnd-kit / react-beautiful-dnd list, no other way to reorder
<SortableContext items={ids}>{items.map((i) => <SortableItem key={i.id} {...i} />)}</SortableContext>

// good: same list, plus single-pointer controls on each row
<SortableItem {...i}>
  <button aria-label={`Move ${i.name} up`} onClick={() => move(i.id, -1)}>↑</button>
  <button aria-label={`Move ${i.name} down`} onClick={() => move(i.id, +1)}>↓</button>
</SortableItem>
```

What to read for: `draggable`, `onDragStart`, `onPointerMove`/`onTouchMove` with position
math, imports from `@dnd-kit/*`, `react-beautiful-dnd`, `react-dnd`, `sortablejs`,
`react-swipeable`, carousel libraries. No rule finds this. It's reading only.

## 2.5.8 Target Size (Minimum) — AA

<https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html>

Pointer targets are at least **24 × 24 CSS px**: an axis-aligned 24px square fits inside the
target. A 24px circle doesn't contain one. It applies to mouse, pen and touch. Zoom doesn't
change it. 44 × 44 is 2.5.5, AAA. Five exceptions:

1. **Spacing**: center a 24px-diameter circle on each undersized target's bounding box. If
   no circle touches another target or another target's circle, it passes. 20 × 20 icons with
   a 4px gap pass. Flush 20 × 20 icons fail.
2. **Equivalent**: another control on the page that meets the size does the same thing.
3. **Inline**: links in a sentence, or targets whose size is set by the surrounding text's
   line-height.
4. **User agent control**: native, unstyled (the days in a native `<input type="date">`).
5. **Essential**: the presentation is essential or legally required (pins on a dense map).

```css
/* bad: 16px icon buttons flush in a toolbar */
.icon-btn { width: 16px; height: 16px; padding: 0; }

/* good (C42): grow the target, not the glyph */
.icon-btn { min-width: 24px; min-height: 24px; display: inline-grid; place-items: center; }
```

The checker flags explicit CSS sizes under 24px on interactive selectors, and Tailwind
`h-*`/`w-*`/`size-*` under 6 on `<button>`, `<a>`, `<input>`, `<select>`, `<summary>`. Then
judge: if it's inline text or spaced out, drop it with the exception named. Read also for
padding-less icon buttons with no explicit size (the SVG's 16px sets the box), checkbox and
radio inputs restyled smaller, close "×" buttons, carousel dots, pagination links. For
growing hit areas without shifting layout, see `skill-tree:ui-designer` rule 7.

## 3.2.6 Consistent Help — A

<https://www.w3.org/WAI/WCAG22/Understanding/consistent-help.html>

If several pages offer help (contact details, a contact form or chat, a FAQ or self-help
page, a chatbot), it appears in the **same relative order** on each. It's judged by DOM
order, not visual position. A site with no help passes. Navigating or logging in doesn't
count as a user-initiated change.

- **Fails**: "Contact" in the header on one page and only in the footer on another. A chat
  widget mounted in the layout on most routes but rendered after the footer on checkout.
- **Fix** ([G220](https://www.w3.org/WAI/WCAG22/Techniques/general/G220)): render help
  links from one shared layout component.

What to read for: help/contact links rendered per page instead of in a shared layout. A
route that bypasses the layout (checkout, auth). Conditional rendering that moves the help
link.

## 3.3.7 Redundant Entry — A

<https://www.w3.org/WAI/WCAG22/Understanding/redundant-entry.html>

In one process, information the user already gave is either auto-populated or available to
select when it's needed again. Browser autocomplete alone doesn't count. Exceptions: re-entry
is essential (a memory game), needed for security (confirm a new password), or the old value
is no longer valid.

```tsx
// bad: step 3 asks for the billing address from scratch after step 2 took shipping
<AddressFields prefix="billing" />

// good (G221)
<label><input type="checkbox" checked={same} onChange={toggleSame} /> Billing address same as shipping</label>
{!same && <AddressFields prefix="billing" defaultValues={shipping} />}
```

What to read for: multi-step forms and wizards (checkout, onboarding, applications). Step
state that's dropped between steps. Error handling that clears the form.

## 3.3.8 Accessible Authentication (Minimum) — AA

<https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html>

No step of logging in (or re-authenticating, or account recovery) needs a **cognitive
function test** (remembering, transcribing or solving something) unless that step offers an
alternative, a mechanism that helps, object recognition, or recognition of the user's own
non-text content. Entering a name, email or phone number isn't a test. Account creation is
out of scope.

**Password managers and paste are the mechanism.** They only work if the fields allow them:

- **Fails**: paste blocked on the password or code field (`onPaste={e =>
  e.preventDefault()}`). A script that blocks autofill.
  ([F109](https://www.w3.org/WAI/WCAG22/Techniques/failures/F109)) A one-time code split into
  one box per digit where paste fills only the first box. "Enter the 2nd, 6th and last
  characters of your password". Math or puzzle CAPTCHAs with no alternative.
- **Passes** ([H100](https://www.w3.org/WAI/WCAG22/Techniques/html/H100)): properly marked-up
  fields the browser can fill. Email magic links
  ([G218](https://www.w3.org/WAI/WCAG22/Techniques/general/G218)). Passkeys/WebAuthn. OAuth.
  An "select the pictures with a car" CAPTCHA (object recognition passes at AA).

```html
<!-- good -->
<input type="email" name="email" autocomplete="username">
<input type="password" name="password" autocomplete="current-password">
<input name="code" inputmode="numeric" autocomplete="one-time-code">
```

What to read for: login, MFA, password-reset and step-up screens. `onPaste`, `onCopy`, paste
listeners. `maxLength={1}` digit boxes, and whether their paste handler spreads the code
across boxes. `autocomplete="off"` on credential fields. CAPTCHA widgets.
