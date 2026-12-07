# Mobile: zoom, reflow, orientation, pointer input

Phones are where most of these break. Target size (2.5.8) and dragging (2.5.7) are in
[new-in-2-2.md](new-in-2-2.md).

## 1.4.4 Resize Text — AA, and pinch zoom

<https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html>

Text resizes to 200% without assistive technology and without losing content or function.
On mobile, pinch zoom is how that happens. The W3C ACT rule
[Meta viewport allows for zoom (b4f0c3)](https://www.w3.org/WAI/standards-guidelines/act/rules/b4f0c3/)
maps to 1.4.4 and 1.4.10. It fails `user-scalable=no` and any `maximum-scale` below 2.

```html
<!-- bad -->
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<!-- good -->
<meta name="viewport" content="width=device-width, initial-scale=1">
```

```ts
// bad: Next.js App Router
export const viewport: Viewport = { width: "device-width", maximumScale: 1, userScalable: false };
// good
export const viewport: Viewport = { width: "device-width", initialScale: 1 };
```

People add `maximum-scale=1` to stop iOS zooming when an input is focused. The fix for that is
`font-size: 16px` (or more) on inputs, not disabling zoom.

Also fails ([F69](https://www.w3.org/WAI/WCAG22/Techniques/failures/F69),
[F94](https://www.w3.org/WAI/WCAG22/Techniques/failures/F94)): text clipped at 200% by
fixed-height containers with `overflow: hidden`. Font sizes in `vw` only, which don't grow
with zoom. Use `clamp(1rem, 2.5vw, 1.5rem)` so a rem term always scales.

## 1.4.10 Reflow — AA

<https://www.w3.org/WAI/WCAG22/Understanding/reflow.html>

Content works without two-dimensional scrolling at **320 CSS px wide** (vertical-scrolling
content) or **256 CSS px tall** (horizontal-scrolling). 320px is a 1280px viewport at 400%
zoom. It's exempt: content that needs 2D layout, judged per section. That covers maps,
diagrams, video, games, data tables and toolbars. A table's surrounding headings and
pagination aren't exempt.

- **Fails** ([F102](https://www.w3.org/WAI/WCAG22/Techniques/failures/F102)): a fixed
  `width: 1200px` / `min-width` on a wrapper. A wide table that makes the whole page scroll
  sideways. Content hidden at small widths with no other way to reach it. A sticky ad or
  header that covers the viewport at 320px.
- **Passes**: a wide table in its own scroll container
  (`<div style="overflow-x:auto" role="region" aria-label="…" tabindex="0">`).
  `max-width: 100%` on images and video. Flex/grid that wraps
  ([C31](https://www.w3.org/WAI/WCAG22/Techniques/css/C31),
  [C32](https://www.w3.org/WAI/WCAG22/Techniques/css/C32)).

What to read for: `width`/`min-width` in px above 320 on layout containers, `white-space:
nowrap` on long text, `position: fixed` bars, `100vh` heights that clip at zoom, and
`display: none` at small breakpoints. Check the 320px screenshot. See the playbook's browser
step.

## 1.3.4 Orientation — AA

<https://www.w3.org/WAI/WCAG22/Understanding/orientation.html>

Content isn't restricted to portrait or landscape unless the orientation is essential (a
piano app, a check-deposit capture, projector slides). A page that doesn't restrict
orientation follows the device's own rotation lock. That's fine.

- **Fails** ([F97](https://www.w3.org/WAI/WCAG22/Techniques/failures/F97)): `screen.
  orientation.lock("portrait")`. `"orientation": "portrait"` in a web app manifest. `@media
  (orientation: portrait) { body { transform: rotate(90deg) } }`.
  ([F100](https://www.w3.org/WAI/WCAG22/Techniques/failures/F100)) A "please rotate your
  device" overlay.
- Hiding a sidebar in portrait isn't a lock, as long as the content is still reachable.

## 2.5.1 Pointer Gestures — A

<https://www.w3.org/WAI/WCAG22/Understanding/pointer-gestures.html>

Multipoint gestures (pinch, two-finger swipe) and path-based gestures (swipe, draw) also work
with a single pointer and no path. A tap or a click counts. Swipe-to-delete needs a delete
button. A pinch-to-zoom map needs + and − buttons. A swipe carousel needs prev/next.

## 2.5.2 Pointer Cancellation — A

<https://www.w3.org/WAI/WCAG22/Understanding/pointer-cancellation.html>

Don't fire on the down-event. `click` (React `onClick`) fires on the up-event, and the user
can slide off to cancel. `onMouseDown`, `onPointerDown` or `onTouchStart` that runs the action
fails ([F101](https://www.w3.org/WAI/WCAG22/Techniques/failures/F101)). Exceptions: an
undo, the up-event reverses it (press-and-hold to preview), or down is essential (a piano
key, a keyboard emulator).

What to read for: `onMouseDown`/`onPointerDown`/`onTouchStart` that navigates, submits,
deletes or toggles.

## 2.5.4 Motion Actuation — A

<https://www.w3.org/WAI/WCAG22/Understanding/motion-actuation.html>

Shake-to-undo, tilt-to-scroll and the like also need a UI control, and motion response can be
turned off. What to read for: `devicemotion`, `deviceorientation`, `DeviceMotionEvent`.

## Testing on a phone width

The checker can't see layout. In a browser: set a 320px viewport (and 1280px at 400% zoom),
scroll sideways, then rotate. For screenshots, `skill-tree:ui-designer` covers the headless
Chrome commands at mobile and desktop widths.
