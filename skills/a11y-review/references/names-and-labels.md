# Names, labels, text alternatives, language

Every control needs a programmatic name, and every image needs a text alternative or a
decorative marker. These are the most common failures in a React diff, and the checker finds
most of the missing ones. Reading finds the *wrong* ones.

## 1.1.1 Non-text Content — A

<https://www.w3.org/WAI/WCAG22/Understanding/non-text-content.html>

- **Fails**: [F65](https://www.w3.org/WAI/WCAG22/Techniques/failures/F65), an `<img>`,
  `<area>` or `<input type="image">` with no alt, aria-label, aria-labelledby or title.
  [F30](https://www.w3.org/WAI/WCAG22/Techniques/failures/F30), alt that's a file name or
  placeholder (`alt="IMG_2041.jpg"`, `alt="image"`).
  [F39](https://www.w3.org/WAI/WCAG22/Techniques/failures/F39), non-empty alt on a decorative
  image (`alt="spacer"`). [F38](https://www.w3.org/WAI/WCAG22/Techniques/failures/F38), a
  decorative image not marked to be ignored.
  [F3](https://www.w3.org/WAI/WCAG22/Techniques/failures/F3), information only in a CSS
  background image.
- **Decorative**: `alt=""` ([H67](https://www.w3.org/WAI/WCAG22/Techniques/html/H67)). Inline
  SVG icons next to text: `aria-hidden="true"`.
- **Meaningful SVG**: `<svg role="img" aria-label="Revenue up 12%">` or a `<title>` child.

```tsx
// bad
<img src={product.photo} />
<img src={product.photo} alt="product-photo.jpg" />
// good
<img src={product.photo} alt={product.name} />
<img src="/divider.svg" alt="" />
```

`next/image` makes `alt` a required prop, so TypeScript catches a missing one. It doesn't
catch `alt="image"`.

## 4.1.2 Name, Role, Value — A

<https://www.w3.org/WAI/WCAG22/Understanding/name-role-value.html>

Native HTML controls meet this when used as specified. Custom widgets must expose a name, a
role, and states and values, and announce changes. Patterns are in
[aria-patterns.md](aria-patterns.md).

- **Fails**: [F68](https://www.w3.org/WAI/WCAG22/Techniques/failures/F68), a control with no
  programmatic name, like an icon-only button.
  [F59](https://www.w3.org/WAI/WCAG22/Techniques/failures/F59), a `div`/`span` made into a
  control by script with no role.
  [F111](https://www.w3.org/WAI/WCAG22/Techniques/failures/F111), visible label text but no
  accessible name. [F89](https://www.w3.org/WAI/WCAG22/Techniques/failures/F89), a link whose
  only content is an image with no name (also 2.4.4).
  [F86](https://www.w3.org/WAI/WCAG22/Techniques/failures/F86), unnamed parts of a
  multi-part field (phone area code, exchange, number).

```tsx
// bad
<button onClick={onClose}><XIcon /></button>
<a href={profile.github}><GithubIcon /></a>
// good
<button onClick={onClose} aria-label="Close"><XIcon aria-hidden /></button>
<a href={profile.github}><GithubIcon aria-hidden /><span className="sr-only">GitHub profile</span></a>
```

Toggle state: `aria-pressed` on a toggle button, `aria-expanded` on a disclosure,
`aria-checked` on a `role="switch"`. Keep the name the same when state changes. The APG says
the label must not change when it toggles.

## Naming rules (APG)

From [Providing Accessible Names and Descriptions](https://www.w3.org/WAI/ARIA/apg/practices/names-and-descriptions/):

- Prefer native naming: `<label>`, `<fieldset>`/`<legend>`, `<caption>`, `<figcaption>`.
  `title` and `placeholder` are last resorts.
- Precedence: `aria-labelledby` > `aria-label` > native label > child content > title.
- `aria-label` on a button or link **replaces** its content. If the content has visible text,
  the name must contain it (2.5.3).
- Name the function, not the look ("Close", not "X"). Put the verb first. Keep it to 1–3 words.
  Don't put the role in the name ("Close", not "Close button").
- Roles that prohibit a name: `presentation`/`none`, `paragraph`, `generic` (a bare
  `<div>`/`<span>`). An `aria-label` on a plain `<div>` does nothing reliable.

## 2.5.3 Label in Name — A

<https://www.w3.org/WAI/WCAG22/Understanding/label-in-name.html>

If a control has visible text, its accessible name contains that text, ideally at the start.
Voice users say what they see. Case and punctuation don't matter.

- **Fails** ([F96](https://www.w3.org/WAI/WCAG22/Techniques/failures/F96)): `<button
  aria-label="Submit form">Send</button>`, or a "Read more" link with `aria-label="Article
  details"`.
- **Passes**: `<button aria-label="Send message">Send</button>`. A "Read more" link whose
  `aria-labelledby` points at itself and the article heading.

## Form fields: 1.3.1, 3.3.2, 4.1.2

<https://www.w3.org/WAI/WCAG22/Understanding/labels-or-instructions.html>,
<https://www.w3.org/WAI/WCAG22/Understanding/info-and-relationships.html>

Every field, optional ones included, has a persistent label that's programmatically tied to it.
A placeholder isn't a label. It disappears on input, and the Understanding page for 2.5.3 says
it's "not considered an appropriate means of providing a label". Groups of radios or
checkboxes need a `<fieldset>`/`<legend>` ([H71](https://www.w3.org/WAI/WCAG22/Techniques/html/H71))
when the options don't say what they're for.

```tsx
// bad
<input type="email" placeholder="Email" />
// good (H44)
<label htmlFor="email">Email</label>
<input id="email" type="email" autoComplete="email" />
```

React: use `useId()` for the id/htmlFor pair in reusable components. A hard-coded `id="email"`
duplicates when the component renders twice, and the second label points at the first input.

## 1.3.5 Identify Input Purpose — AA

<https://www.w3.org/WAI/WCAG22/Understanding/identify-input-purpose.html>

Fields that collect information about the user carry the matching `autocomplete` token:
`name`, `email`, `tel`, `street-address`, `postal-code`, `cc-number`, `username`,
`current-password`, `new-password`, `one-time-code`, and so on. This also makes 3.3.8 and 3.3.7
easier.

## Errors: 3.3.1, 3.3.3

<https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html>

Identify the field in error and describe the error in text. Red alone fails 1.4.1. Tie the
message to the field: `aria-invalid="true"` plus `aria-describedby="email-error"`. Announce a
summary or inline message with a live region (4.1.3, see [aria-patterns.md](aria-patterns.md)).
3.3.3 (AA): suggest the fix when it's known ("Use the format DD/MM/YYYY").

## 2.4.4 Link Purpose, 2.4.6 Headings and Labels

<https://www.w3.org/WAI/WCAG22/Understanding/link-purpose-in-context.html>

Link text, plus its programmatic context (its sentence, list item or table cell), says where
it goes. A screen reader's links list is full of "Click here" and "Read more", so give those an
accessible name that includes the destination. Headings and labels describe their topic
(2.4.6). Heading *levels* that skip or are chosen for size are 1.3.1.

## 3.1.1 Language of Page — A, 3.1.2 Language of Parts — AA

<https://www.w3.org/WAI/WCAG22/Understanding/language-of-page.html>

`<html lang="en">` ([H57](https://www.w3.org/WAI/WCAG22/Techniques/html/H57)). Next.js App
Router: set it in the root `layout.tsx`. Vite or CRA: set it in `index.html`. A passage in
another language gets its own `lang` (3.1.2).
