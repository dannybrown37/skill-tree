# Color, contrast, text and motion

Mostly browser checks. Code can show the colors but not what they sit on. For *choosing* a
palette and accent, `skill-tree:ui-designer` owns that. This file is the pass/fail bar.

## 1.4.3 Contrast (Minimum) — AA

<https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html>

- Text: **4.5:1**. Large text: **3:1**. Large is ≥ 18pt (≈ 24px), or ≥ 14pt bold (≈ 18.5px
  bold).
- No rounding: 4.499:1 fails.
- Covers placeholder text and text shown on hover or focus. Exempt: disabled controls,
  decoration, logotypes.
- ([F24](https://www.w3.org/WAI/WCAG22/Techniques/failures/F24)) Setting a foreground color
  without a background (or the reverse) fails. A user's own colors can make it unreadable.
- Ratio: (L1 + 0.05) / (L2 + 0.05) with sRGB relative luminance.

What to read for: gray-on-white body text (`#999` on `#fff` is 2.8:1, which fails),
`placeholder:text-gray-400`, text over images with no scrim, dark-mode tokens defined
separately from light ones. Check pairs in the code where both colors are literal. Mark the
rest for a browser check.

## 1.4.11 Non-text Contrast — AA

<https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html>

**3:1** against adjacent colors for what's needed to identify a control and its state (input
borders, checkbox outlines, toggle tracks, focus rings) and for the parts of graphics needed
to understand them (chart lines, icon-only buttons). The Understanding page's examples: a
`#767676` input border on white passes, and a yellow focus outline on white fails. Inactive
controls and unstyled native controls are exempt. For chart colors, see the `dataviz` skill
if installed.

## 1.4.1 Use of Color — A

<https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html>

Color isn't the only way something is conveyed: errors (red border only), required fields,
chart series, and links in body text. Inline links need an underline, or 3:1 against the
surrounding text plus a non-color cue on hover/focus
([G183](https://www.w3.org/WAI/WCAG22/Techniques/general/G183)). Tailwind's
`no-underline` on prose links is the usual lead.

## 1.3.3 Sensory Characteristics — A

Instructions don't rely on shape, position or sound alone ("click the green button on the
right").

## 1.4.12 Text Spacing — AA

<https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html>

No loss of content when the user sets line-height 1.5×, paragraph spacing 2×, letter spacing
0.12× and word spacing 0.16×. Fixed `height` with `overflow: hidden` on text containers
(buttons, cards, badges) is the lead. Use `min-height` instead.

## 1.4.5 Images of Text — AA

Real text, not text baked into an image (headings as PNGs, buttons as images). Logos are
exempt.

## 2.2.2 Pause, Stop, Hide — A, and motion

<https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html>

Anything that moves, blinks or auto-updates for more than 5 seconds alongside other content
can be paused, stopped or hidden. That covers carousels, marquees, auto-playing video and
animated backgrounds. Honour `prefers-reduced-motion` too. 2.3.3 is AAA, but it's cheap:

```css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: 0.01ms !important; transition-duration: 0.01ms !important; }
}
```
