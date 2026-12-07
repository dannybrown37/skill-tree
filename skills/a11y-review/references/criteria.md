# WCAG 2.2 criteria index (A and AA)

Source: [WCAG 2.2, W3C Recommendation 12 December 2024](https://www.w3.org/TR/WCAG22/).
Spec link: `https://www.w3.org/TR/WCAG22/#<slug>`. Understanding link:
`https://www.w3.org/WAI/WCAG22/Understanding/<slug>.html`. The slug is the same for both.
Build links from the slug column; don't guess one.

AA conformance means every A and AA criterion. AAA is out of scope unless the user asks.

## What changed in 2.2

From [What's New in WCAG 2.2](https://www.w3.org/WAI/standards-guidelines/wcag/new-in-22/):

- Nine new criteria. Six are A/AA and covered in [new-in-2-2.md](new-in-2-2.md): 2.4.11,
  2.5.7, 2.5.8, 3.2.6, 3.3.7, 3.3.8. The other three are AAA: 2.4.12, 2.4.13, 3.3.9.
- **4.1.1 Parsing is removed.** The spec says it "no longer has utility". Don't report
  duplicate ids or unclosed tags under 4.1.1. Report the effect instead: a duplicate id that
  breaks a `<label for>` is 1.3.1 / 4.1.2. (Someone still bound to 2.0/2.1 may need to report
  4.1.1. Say so only if they mention it.)

## Index

`*` = new in 2.2. Ref = the reference file that covers it in depth.

| SC | Name | Lvl | Slug | Ref |
| --- | --- | --- | --- | --- |
| 1.1.1 | Non-text Content | A | `non-text-content` | names |
| 1.2.1–1.2.5 | Captions, audio description (prerecorded/live) | A/AA | `captions-prerecorded`, etc. | — |
| 1.3.1 | Info and Relationships | A | `info-and-relationships` | names |
| 1.3.2 | Meaningful Sequence | A | `meaningful-sequence` | keyboard |
| 1.3.3 | Sensory Characteristics | A | `sensory-characteristics` | visual |
| 1.3.4 | Orientation | AA | `orientation` | mobile |
| 1.3.5 | Identify Input Purpose | AA | `identify-input-purpose` | names |
| 1.4.1 | Use of Color | A | `use-of-color` | visual |
| 1.4.2 | Audio Control | A | `audio-control` | — |
| 1.4.3 | Contrast (Minimum) | AA | `contrast-minimum` | visual |
| 1.4.4 | Resize Text | AA | `resize-text` | mobile |
| 1.4.5 | Images of Text | AA | `images-of-text` | visual |
| 1.4.10 | Reflow | AA | `reflow` | mobile |
| 1.4.11 | Non-text Contrast | AA | `non-text-contrast` | visual |
| 1.4.12 | Text Spacing | AA | `text-spacing` | visual |
| 1.4.13 | Content on Hover or Focus | AA | `content-on-hover-or-focus` | keyboard |
| 2.1.1 | Keyboard | A | `keyboard` | keyboard |
| 2.1.2 | No Keyboard Trap | A | `no-keyboard-trap` | keyboard |
| 2.1.4 | Character Key Shortcuts | A | `character-key-shortcuts` | keyboard |
| 2.2.1 | Timing Adjustable | A | `timing-adjustable` | — |
| 2.2.2 | Pause, Stop, Hide | A | `pause-stop-hide` | visual |
| 2.3.1 | Three Flashes or Below Threshold | A | `three-flashes-or-below-threshold` | — |
| 2.4.1 | Bypass Blocks | A | `bypass-blocks` | keyboard |
| 2.4.2 | Page Titled | A | `page-titled` | — |
| 2.4.3 | Focus Order | A | `focus-order` | keyboard |
| 2.4.4 | Link Purpose (In Context) | A | `link-purpose-in-context` | names |
| 2.4.5 | Multiple Ways | AA | `multiple-ways` | — |
| 2.4.6 | Headings and Labels | AA | `headings-and-labels` | names |
| 2.4.7 | Focus Visible | AA | `focus-visible` | keyboard |
| 2.4.11* | Focus Not Obscured (Minimum) | AA | `focus-not-obscured-minimum` | new |
| 2.5.1 | Pointer Gestures | A | `pointer-gestures` | mobile |
| 2.5.2 | Pointer Cancellation | A | `pointer-cancellation` | mobile |
| 2.5.3 | Label in Name | A | `label-in-name` | names |
| 2.5.4 | Motion Actuation | A | `motion-actuation` | mobile |
| 2.5.7* | Dragging Movements | AA | `dragging-movements` | new |
| 2.5.8* | Target Size (Minimum) | AA | `target-size-minimum` | new |
| 3.1.1 | Language of Page | A | `language-of-page` | names |
| 3.1.2 | Language of Parts | AA | `language-of-parts` | names |
| 3.2.1 | On Focus | A | `on-focus` | keyboard |
| 3.2.2 | On Input | A | `on-input` | keyboard |
| 3.2.3 | Consistent Navigation | AA | `consistent-navigation` | — |
| 3.2.4 | Consistent Identification | AA | `consistent-identification` | — |
| 3.2.6* | Consistent Help | A | `consistent-help` | new |
| 3.3.1 | Error Identification | A | `error-identification` | names |
| 3.3.2 | Labels or Instructions | A | `labels-or-instructions` | names |
| 3.3.3 | Error Suggestion | AA | `error-suggestion` | names |
| 3.3.4 | Error Prevention (Legal, Financial, Data) | AA | `error-prevention-legal-financial-data` | — |
| 3.3.7* | Redundant Entry | A | `redundant-entry` | new |
| 3.3.8* | Accessible Authentication (Minimum) | AA | `accessible-authentication-minimum` | new |
| 4.1.2 | Name, Role, Value | A | `name-role-value` | names, aria |
| 4.1.3 | Status Messages | AA | `status-messages` | aria |

Reference files: names = [names-and-labels.md](names-and-labels.md), keyboard =
[keyboard-and-focus.md](keyboard-and-focus.md), mobile = [mobile.md](mobile.md), visual =
[visual.md](visual.md), new = [new-in-2-2.md](new-in-2-2.md), aria =
[aria-patterns.md](aria-patterns.md).

## Checker rule → criterion

| Rule | SC | W3C technique / failure |
| --- | --- | --- |
| `IMG-NO-ALT` | 1.1.1 | [F65](https://www.w3.org/WAI/WCAG22/Techniques/failures/F65) |
| `BUTTON-NO-NAME` | 4.1.2 | [F68](https://www.w3.org/WAI/WCAG22/Techniques/failures/F68) |
| `LINK-NO-NAME` | 2.4.4 (+4.1.2) | [F89](https://www.w3.org/WAI/WCAG22/Techniques/failures/F89) |
| `INPUT-NO-LABEL` | 4.1.2 (+1.3.1, 3.3.2) | [F68](https://www.w3.org/WAI/WCAG22/Techniques/failures/F68) |
| `CLICK-NO-ROLE` | 4.1.2 | [F59](https://www.w3.org/WAI/WCAG22/Techniques/failures/F59) |
| `CLICK-NO-KEYBOARD` | 2.1.1 | [F54](https://www.w3.org/WAI/WCAG22/Techniques/failures/F54) |
| `TABINDEX-POSITIVE` | 2.4.3 | [F44](https://www.w3.org/WAI/WCAG22/Techniques/failures/F44) |
| `OUTLINE-NONE` | 2.4.7 (+1.4.11) | [F78](https://www.w3.org/WAI/WCAG22/Techniques/failures/F78) |
| `HTML-NO-LANG` | 3.1.1 | [H57](https://www.w3.org/WAI/WCAG22/Techniques/html/H57) |
| `TARGET-SIZE-SMALL` | 2.5.8 | [C42](https://www.w3.org/WAI/WCAG22/Techniques/css/C42) |
| `VIEWPORT-NO-ZOOM` | 1.4.4 (+1.4.10) | [ACT b4f0c3](https://www.w3.org/WAI/standards-guidelines/act/rules/b4f0c3/) |
| `ORIENTATION-LOCK` | 1.3.4 | [F97](https://www.w3.org/WAI/WCAG22/Techniques/failures/F97) |
| `PASTE-BLOCKED` | 3.3.8 | [Understanding 3.3.8](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html) |
| `OTP-SPLIT` | 3.3.8 | [F109](https://www.w3.org/WAI/WCAG22/Techniques/failures/F109) |
