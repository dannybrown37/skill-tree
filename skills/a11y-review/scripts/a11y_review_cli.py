#!/usr/bin/env python3
"""Greppable half of the a11y-review checklist.

Each rule is a markup or CSS shape that fails a WCAG 2.2 success criterion
on its face, or nearly always does: an <img> with no alt, an icon-only
button with no name, a positive tabindex, `outline: none` with nothing in
its place, a click handler on a <div>. A hit is a lead with a file:line,
a criterion, its level, a fix and a W3C link -- not a verdict. Whether a
focus ring is visible, a sticky header hides focus, or a drag has a
pointer alternative needs a browser or a reader; that's the playbook's job.

Covers HTML, CSS/SCSS/Less, JSX/TSX (React), Vue/Svelte templates and
web app manifests.
Stdlib only, so it runs anywhere `python3` does.
"""

from __future__ import annotations

import argparse
import bisect
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_UNUSABLE = 2

SPEC = 'https://www.w3.org/TR/WCAG22/#'
UNDERSTANDING = 'https://www.w3.org/WAI/WCAG22/Understanding/'
TECHNIQUES = 'https://www.w3.org/WAI/WCAG22/Techniques/'
ACT_RULES = 'https://www.w3.org/WAI/standards-guidelines/act/rules/'

LEVELS = ('A', 'AA')
SUPPRESS = 'a11y-review: ignore'
MAX_FILE_BYTES = 1_000_000
SNIPPET_CHARS = 120
BASE_FONT_PX = 16
MIN_TARGET_PX = 24
TAILWIND_UNIT_PX = 4
MIN_ZOOM_SCALE = 2.0


class Criterion(NamedTuple):
    """A WCAG 2.2 success criterion, as the spec names and levels it."""

    name: str
    level: str
    slug: str
    new_in_22: bool = False

    @property
    def understanding(self) -> str:
        return f'{UNDERSTANDING}{self.slug}.html'

    @property
    def spec(self) -> str:
        return f'{SPEC}{self.slug}'


CRITERIA: dict[str, Criterion] = {
    '1.1.1': Criterion('Non-text Content', 'A', 'non-text-content'),
    '1.3.4': Criterion('Orientation', 'AA', 'orientation'),
    '1.4.4': Criterion('Resize Text', 'AA', 'resize-text'),
    '2.1.1': Criterion('Keyboard', 'A', 'keyboard'),
    '2.4.3': Criterion('Focus Order', 'A', 'focus-order'),
    '2.4.4': Criterion(
        'Link Purpose (In Context)',
        'A',
        'link-purpose-in-context',
    ),
    '2.4.7': Criterion('Focus Visible', 'AA', 'focus-visible'),
    '2.5.8': Criterion(
        'Target Size (Minimum)',
        'AA',
        'target-size-minimum',
        new_in_22=True,
    ),
    '3.1.1': Criterion('Language of Page', 'A', 'language-of-page'),
    '3.3.8': Criterion(
        'Accessible Authentication (Minimum)',
        'AA',
        'accessible-authentication-minimum',
        new_in_22=True,
    ),
    '4.1.2': Criterion('Name, Role, Value', 'A', 'name-role-value'),
}


class A11yReviewError(Exception):
    """The input can't be scanned at all, as opposed to being bad."""


@dataclass(frozen=True)
class Rule:
    """One greppable check and what to do about a hit."""

    id: str
    criterion: str
    message: str
    fix: str
    ref: str = ''

    def __post_init__(self) -> None:
        if not self.ref:
            object.__setattr__(
                self,
                'ref',
                CRITERIA[self.criterion].understanding,
            )


@dataclass(frozen=True)
class Finding:
    """A rule hit at a place in a file."""

    rule: str
    criterion: str
    name: str
    level: str
    path: str
    line: int
    message: str
    fix: str
    ref: str
    understanding: str
    snippet: str


@dataclass
class Report:
    """Every finding, plus how many files were read."""

    findings: list[Finding] = field(default_factory=list)
    files_scanned: int = 0


RULES: dict[str, Rule] = {
    rule.id: rule
    for rule in (
        Rule(
            'IMG-NO-ALT',
            '1.1.1',
            'image with no text alternative (no alt, aria-label, '
            'aria-labelledby or title)',
            'Add alt describing what the image conveys; alt="" if it is '
            'purely decorative. A file name is not an alternative.',
            f'{TECHNIQUES}failures/F65',
        ),
        Rule(
            'BUTTON-NO-NAME',
            '4.1.2',
            'button with no accessible name (icon-only, empty, or an '
            'empty aria-label)',
            'Give it visible text, a visually-hidden text span, or '
            'aria-label naming the action ("Close", not "X"). Keep any '
            'visible text inside the name (2.5.3).',
            f'{TECHNIQUES}failures/F68',
        ),
        Rule(
            'LINK-NO-NAME',
            '2.4.4',
            'link with no accessible name (icon-only or empty)',
            'Add link text, a visually-hidden span, or aria-label saying '
            'where it goes ("GitHub profile"); an icon <img> needs alt.',
            f'{TECHNIQUES}failures/F89',
        ),
        Rule(
            'TABINDEX-POSITIVE',
            '2.4.3',
            'positive tabindex overrides the DOM focus order',
            'Use tabindex="0" (or none on native controls) and fix the '
            'order in the DOM. APG: authors are strongly advised not to '
            'use positive values.',
            f'{TECHNIQUES}failures/F44',
        ),
        Rule(
            'OUTLINE-NONE',
            '2.4.7',
            'focus outline removed with no replacement in the same rule '
            'or a :focus-visible style',
            'Keep the outline, or move the reset to :focus:not(:focus-'
            'visible) and style :focus-visible with an outline (3:1 '
            'against adjacent colors, 1.4.11). Tailwind: pair '
            'focus:outline-none with focus-visible:ring-*.',
            f'{TECHNIQUES}failures/F78',
        ),
        Rule(
            'CLICK-NO-ROLE',
            '4.1.2',
            'click handler on a non-interactive element with no role',
            'Use a <button> (or <a href> for navigation). If it must stay '
            'a div, add role="button", tabIndex={0} and Enter/Space '
            'handling -- the APG calls a role a promise of that behavior.',
            f'{TECHNIQUES}failures/F59',
        ),
        Rule(
            'CLICK-NO-KEYBOARD',
            '2.1.1',
            'click handler on a non-interactive element that keyboard '
            'users cannot reach or activate',
            'Use a <button>. Otherwise add tabIndex={0} and an onKeyDown '
            'that activates on Enter and Space.',
            f'{TECHNIQUES}failures/F54',
        ),
        Rule(
            'HTML-NO-LANG',
            '3.1.1',
            '<html> has no lang (screen readers guess the language)',
            "Add lang with the page's main language tag, e.g. "
            '<html lang="en">.',
            f'{TECHNIQUES}html/H57',
        ),
        Rule(
            'INPUT-NO-LABEL',
            '4.1.2',
            'form field with no label (no <label>, aria-label or '
            'aria-labelledby); also fails 1.3.1 and 3.3.2',
            'Pair it with <label for/htmlFor> matching its id, or wrap it '
            'in <label>. A placeholder disappears on input and is not a '
            'label.',
            f'{TECHNIQUES}failures/F68',
        ),
        Rule(
            'TARGET-SIZE-SMALL',
            '2.5.8',
            'interactive target sized under 24x24 CSS px',
            'Make it at least 24x24 CSS px (min-width/min-height, C42), or '
            'confirm an exception: a 24px circle on each target touches '
            'no neighbor (spacing), it is inline in a sentence, or an '
            'equivalent control meets the size.',
            f'{TECHNIQUES}css/C42',
        ),
        Rule(
            'VIEWPORT-NO-ZOOM',
            '1.4.4',
            'viewport blocks pinch zoom (user-scalable=no or '
            'maximum-scale below 2); also hurts 1.4.10 Reflow',
            'Drop user-scalable and maximum-scale; '
            '"width=device-width, initial-scale=1" is enough.',
            f'{ACT_RULES}b4f0c3/',
        ),
        Rule(
            'ORIENTATION-LOCK',
            '1.3.4',
            'display locked to one orientation',
            'Let content work in portrait and landscape; lock only when '
            'the orientation is essential (a piano app, a check scan). '
            "Don't ask users to rotate (F100).",
            f'{TECHNIQUES}failures/F97',
        ),
        Rule(
            'PASTE-BLOCKED',
            '3.3.8',
            'paste blocked on a field, which defeats password managers '
            'and pasted one-time codes',
            'Remove the paste handler. Use autocomplete="current-password"'
            ' / "one-time-code" so the browser can fill it (H100).',
        ),
        Rule(
            'OTP-SPLIT',
            '3.3.8',
            'one-character input: a code split across boxes forces '
            'transcription unless a full paste fills them all',
            'Use one input with autocomplete="one-time-code" and '
            'inputmode="numeric", or make pasting into the first box fill '
            'every box.',
            f'{TECHNIQUES}failures/F109',
        ),
    )
}

MARKUP_SUFFIXES = frozenset(
    {'.html', '.htm', '.jsx', '.tsx', '.js', '.mjs', '.vue', '.svelte'},
)
SCRIPT_SUFFIXES = frozenset(
    {'.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs', '.vue', '.svelte'},
)
CSS_SUFFIXES = frozenset({'.css', '.scss', '.sass', '.less'})
HTML_SUFFIXES = frozenset({'.html', '.htm', '.vue', '.svelte'})

SKIPPED_DIRECTORIES = frozenset(
    {
        '.git',
        '.venv',
        'venv',
        'node_modules',
        '__pycache__',
        'dist',
        'build',
        'coverage',
        '.next',
        '.nuxt',
        '.svelte-kit',
        'out',
        'vendor',
    },
)


def _c(pattern: str, flags: int = 0) -> re.Pattern[str]:
    return re.compile(pattern, flags)


def file_kinds(path: Path) -> set[str]:
    """Which rule families apply to a file, by its name."""
    name = path.name.lower()
    if name.endswith(('.min.js', '.min.css')):
        return set()
    kinds: set[str] = set()
    if name == 'manifest.json' or name.endswith('.webmanifest'):
        kinds.add('manifest')
    suffix = path.suffix.lower()
    if suffix in MARKUP_SUFFIXES:
        kinds.add('markup')
    if suffix in SCRIPT_SUFFIXES or suffix in HTML_SUFFIXES:
        kinds.add('script')
    if suffix in CSS_SUFFIXES:
        kinds.add('css')
    if suffix in HTML_SUFFIXES:
        kinds.add('html')
    return kinds


# --- markup tags -----------------------------------------------------------


class Tag(NamedTuple):
    """An opening tag: its name, parsed attributes and where it sits."""

    name: str
    attrs: dict[str, str]
    spread: bool
    start: int
    end: int
    self_closing: bool


TAG_START = _c(r'<([a-zA-Z][\w.:-]*)')
CLOSING_TAG = _c(r'</[\w.:-]*\s*>')
HTML_COMMENT = _c(r'<!--.*?-->', re.DOTALL)
ATTR_NAME = _c(r'[^\s=/>{}"\']+')


def _blank(match: re.Match[str]) -> str:
    """Keep offsets and line numbers stable when removing text."""
    return re.sub(r'[^\n]', ' ', match.group(0))


def _string_end(text: str, i: int) -> int | None:
    """Index just past the string opened at i, or None if it never closes.

    ' and " must close on their own line: an apostrophe in JSX text
    (`<span>Don't</span>`) is prose, not a string, and pairing it with a
    quote pages later would swallow every tag in between.
    """
    quote = text[i]
    limit = len(text) if quote == '`' else text.find('\n', i)
    limit = len(text) if limit < 0 else limit
    j = i + 1
    while j < limit:
        if text[j] == '\\':
            j += 2
            continue
        if text[j] == quote:
            return j + 1
        j += 1
    return None


def _skip_balanced(text: str, i: int) -> int:
    """From an opening `{`, the index just past its matching `}`."""
    depth = 0
    while i < len(text):
        ch = text[i]
        if ch in '"\'`':
            end = _string_end(text, i)
            if end is not None:
                i = end
                continue
        elif ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return i


def _tag_end(text: str, i: int) -> int:
    """Index just past the `>` closing a tag, skipping quotes and {}."""
    while i < len(text):
        ch = text[i]
        if ch in '"\'':
            close = text.find(ch, i + 1)
            if close >= 0:
                i = close + 1
                continue
        elif ch == '{':
            i = _skip_balanced(text, i)
            continue
        if ch == '>':
            return i + 1
        i += 1
    return -1


def _parse_attrs(body: str) -> tuple[dict[str, str], bool]:
    attrs: dict[str, str] = {}
    spread = False
    i = 0
    while i < len(body):
        ch = body[i]
        if ch.isspace() or ch == '/':
            i += 1
            continue
        if ch == '{':
            end = _skip_balanced(body, i)
            spread = spread or body[i + 1 : end].lstrip().startswith('...')
            i = end
            continue
        match = ATTR_NAME.match(body, i)
        if not match:
            i += 1
            continue
        name = match.group(0).lower()
        i = match.end()
        while i < len(body) and body[i].isspace():
            i += 1
        if i >= len(body) or body[i] != '=':
            attrs[name] = ''
            continue
        i += 1
        while i < len(body) and body[i].isspace():
            i += 1
        if i < len(body) and body[i] in '"\'':
            close = body.find(body[i], i + 1)
            close = len(body) if close < 0 else close
            attrs[name] = body[i : close + 1]
            i = close + 1
        elif i < len(body) and body[i] == '{':
            end = _skip_balanced(body, i)
            attrs[name] = body[i:end]
            i = end
        else:
            value = re.match(r'[^\s>]*', body[i:])
            attrs[name] = value.group(0) if value else ''
            i += len(attrs[name])
    return attrs, spread


def iter_tags(text: str) -> Iterator[Tag]:
    """Opening tags in HTML or JSX, tolerant of `=>` inside attributes."""
    pos = 0
    while True:
        match = TAG_START.search(text, pos)
        if not match:
            return
        end = _tag_end(text, match.end())
        if end < 0:
            return
        body = text[match.end() : end - 1]
        attrs, spread = _parse_attrs(body)
        yield Tag(
            match.group(1),
            attrs,
            spread,
            match.start(),
            end,
            body.rstrip().endswith('/'),
        )
        pos = end


def literal(value: str | None) -> str | None:
    """The literal text of an attribute value, or None when dynamic."""
    if value is None:
        return None
    if value[:1] in '"\'' and len(value) >= 2:
        return value[1:-1]
    if value.startswith('{'):
        inner = value[1:-1].strip()
        if inner[:1] in '"\'`' and inner[-1:] == inner[:1]:
            return inner[1:-1]
        if re.fullmatch(r'-?\d+(?:\.\d+)?|true|false', inner):
            return inner
        return None
    return value


def has_value(attrs: dict[str, str], name: str) -> bool:
    """Present and not literally empty (a dynamic value counts)."""
    if name not in attrs:
        return False
    text = literal(attrs[name])
    return text is None or bool(text.strip())


def _int_value(attrs: dict[str, str], name: str) -> int | None:
    text = literal(attrs.get(name))
    if text is None or not re.fullmatch(r'\s*-?\d+\s*', text):
        return None
    return int(text)


def _element_content(text: str, tag: Tag) -> str:
    if tag.self_closing:
        return ''
    close = re.compile(rf'</{re.escape(tag.name)}\s*>', re.IGNORECASE)
    match = close.search(text, tag.end)
    return text[tag.end : match.start()] if match else ''


def _labelled_by_child(tag: Tag) -> bool:
    if has_value(tag.attrs, 'aria-label') or has_value(
        tag.attrs,
        'aria-labelledby',
    ):
        return True
    named_by_alt = tag.name.lower() == 'img' or (
        tag.name.lower() == 'input'
        and (literal(tag.attrs.get('type')) or '').lower() == 'image'
    )
    return named_by_alt and has_value(tag.attrs, 'alt')


def has_text_content(content: str) -> bool:
    """Would this element's children give it an accessible name?"""
    tags = list(iter_tags(content))
    if any(_labelled_by_child(tag) for tag in tags):
        return True
    for tag in tags:
        if tag.name.lower() == 'title' and has_text_content(
            _element_content(content, tag),
        ):
            return True
    remaining = list(content)
    for tag in tags:
        remaining[tag.start : tag.end] = ' ' * (tag.end - tag.start)
    rest = CLOSING_TAG.sub(' ', ''.join(remaining))
    rest = re.sub(r'\{\s*/\*.*?\*/\s*\}', ' ', rest, flags=re.DOTALL)
    if '{' in rest:
        return True
    return bool(re.sub(r'&nbsp;|&#160;', '', rest).strip())


def _named(text: str, tag: Tag) -> bool:
    attrs = tag.attrs
    if any(has_value(attrs, a) for a in ('aria-label', 'aria-labelledby')):
        return True
    if has_value(attrs, 'title'):
        return True
    return has_text_content(_element_content(text, tag))


NON_INTERACTIVE = frozenset(
    {
        'div',
        'span',
        'li',
        'p',
        'img',
        'section',
        'article',
        'td',
        'tr',
        'i',
        'svg',
        'h1',
        'h2',
        'h3',
        'h4',
        'h5',
        'h6',
    },
)
KEY_HANDLERS = ('onkeydown', 'onkeyup', 'onkeypress')
UNLABELLED_INPUT_TYPES = frozenset(
    {'hidden', 'submit', 'button', 'reset', 'image'},
)
TARGET_TAGS = frozenset({'button', 'a', 'input', 'select', 'summary'})
# Unprefixed classes only: they are the phone-width default, and a bigger
# `md:h-8` must not hide a 16px `h-4` on mobile.
TAILWIND_SIZE = _c(
    r'(?<![\w:-])(min-h|min-w|h|w|size)-(\d+(?:\.5)?)(?![\w.-])',
)
TAILWIND_OUTLINE_OFF = _c(r'(?<![\w-])(?:[\w-]+:)*outline-(?:none|0)(?![\w-])')
TAILWIND_FOCUS_STYLE = _c(
    r'(?<![\w-])(?:[\w-]+:)*focus(?:-visible|-within)?:'
    r'(?:[\w-]+:)*(?:ring|outline|shadow|border)(?!-(?:none|0)\b)',
)


def _tailwind_target_px(classes: str) -> int | None:
    """Smallest effective height/width a Tailwind class list sets."""
    sizes: dict[str, float] = {}
    for prop, amount in TAILWIND_SIZE.findall(classes):
        px = float(amount) * TAILWIND_UNIT_PX
        props = ('h', 'w') if prop == 'size' else (prop,)
        for p in props:
            sizes[p] = max(sizes.get(p, 0), px)
    dims = []
    for dim in ('h', 'w'):
        if dim in sizes:
            dims.append(max(sizes[dim], sizes.get(f'min-{dim}', 0)))
    return int(min(dims)) if dims else None


def _class_value(attrs: dict[str, str]) -> str:
    return attrs.get('class') or attrs.get('classname') or ''


class Hit(NamedTuple):
    """A rule id at a text offset, with optional extra detail."""

    rule: str
    offset: int
    detail: str = ''


class Labels(NamedTuple):
    """Where a file's <label> elements point and what they wrap."""

    targets: set[str]
    spans: list[tuple[int, int]]


def _labels(text: str, tags: list[Tag]) -> Labels:
    raw = {
        tag.attrs[key]
        for tag in tags
        if tag.name.lower() == 'label'
        for key in ('for', 'htmlfor')
        if key in tag.attrs
    }
    targets = raw | {v for v in map(literal, raw) if v is not None}
    closing = re.compile(r'</label\s*>', re.IGNORECASE)
    spans = []
    for tag in tags:
        if tag.name.lower() == 'label':
            close = closing.search(text, tag.end)
            if close:
                spans.append((tag.end, close.start()))
    return Labels(targets, spans)


def _markup_hits(text: str, *, html: bool) -> Iterator[Hit]:
    text = HTML_COMMENT.sub(_blank, text)
    tags = list(iter_tags(text))
    # HTML tag names are case-insensitive; in JSX a capital means a
    # component (<Button>), which these rules must not treat as <button>.
    if html:
        tags = [tag._replace(name=tag.name.lower()) for tag in tags]
    labels = _labels(text, tags)
    for tag in tags:
        for check in TAG_CHECKS:
            if tag.spread and check not in SPREAD_SAFE_CHECKS:
                continue
            yield from check(text, tag, labels)


def _input_type(tag: Tag) -> str:
    return (literal(tag.attrs.get('type')) or '').lower()


def _check_tabindex(_text: str, tag: Tag, _labels: Labels) -> Iterator[Hit]:
    tabindex = _int_value(tag.attrs, 'tabindex')
    if tabindex is not None and tabindex > 0:
        yield Hit('TABINDEX-POSITIVE', tag.start)


def _check_outline_class(
    _text: str,
    tag: Tag,
    _labels: Labels,
) -> Iterator[Hit]:
    classes = _class_value(tag.attrs)
    if TAILWIND_OUTLINE_OFF.search(classes) and not (
        TAILWIND_FOCUS_STYLE.search(classes)
    ):
        yield Hit('OUTLINE-NONE', tag.start)


def _check_img(_text: str, tag: Tag, _labels: Labels) -> Iterator[Hit]:
    attrs = tag.attrs
    is_image = tag.name == 'img' or (
        tag.name == 'input' and _input_type(tag) == 'image'
    )
    if is_image and not (
        'alt' in attrs
        or any(has_value(attrs, a) for a in NAMING_ATTRS)
        or (literal(attrs.get('role')) or '') in {'presentation', 'none'}
    ):
        yield Hit('IMG-NO-ALT', tag.start)


def _check_control_name(text: str, tag: Tag, _labels: Labels) -> Iterator[Hit]:
    if tag.name == 'button' and not _named(text, tag):
        yield Hit('BUTTON-NO-NAME', tag.start)
    if tag.name == 'a' and 'href' in tag.attrs and not _named(text, tag):
        yield Hit('LINK-NO-NAME', tag.start)


def _check_click(_text: str, tag: Tag, _labels: Labels) -> Iterator[Hit]:
    attrs = tag.attrs
    if tag.name not in NON_INTERACTIVE or 'onclick' not in attrs:
        return
    if 'role' not in attrs:
        yield Hit('CLICK-NO-ROLE', tag.start)
    tabindex = _int_value(attrs, 'tabindex')
    missing = []
    if tabindex is None or tabindex < 0:
        missing.append('not focusable (no tabIndex=0)')
    if not any(k in attrs for k in KEY_HANDLERS):
        missing.append('no key handler')
    if missing:
        yield Hit('CLICK-NO-KEYBOARD', tag.start, '; '.join(missing))


def _check_lang(_text: str, tag: Tag, _labels: Labels) -> Iterator[Hit]:
    if tag.name.lower() == 'html' and not (
        has_value(tag.attrs, 'lang') or has_value(tag.attrs, 'xml:lang')
    ):
        yield Hit('HTML-NO-LANG', tag.start)


def _check_field_label(_text: str, tag: Tag, labels: Labels) -> Iterator[Hit]:
    is_field = tag.name in {'select', 'textarea'} or (
        tag.name == 'input' and _input_type(tag) not in UNLABELLED_INPUT_TYPES
    )
    if is_field and not _field_labelled(tag, labels):
        detail = 'placeholder only' if 'placeholder' in tag.attrs else ''
        yield Hit('INPUT-NO-LABEL', tag.start, detail)


def _check_target_class(
    _text: str,
    tag: Tag,
    _labels: Labels,
) -> Iterator[Hit]:
    if tag.name not in TARGET_TAGS or _input_type(tag) == 'hidden':
        return
    px = _tailwind_target_px(_class_value(tag.attrs))
    if px is not None and 0 < px < MIN_TARGET_PX:
        yield Hit('TARGET-SIZE-SMALL', tag.start, f'{px}px from classes')


def _check_viewport(_text: str, tag: Tag, _labels: Labels) -> Iterator[Hit]:
    if tag.name != 'meta':
        return
    if (literal(tag.attrs.get('name')) or '').lower() != 'viewport':
        return
    reason = _viewport_blocks_zoom(literal(tag.attrs.get('content')) or '')
    if reason:
        yield Hit('VIEWPORT-NO-ZOOM', tag.start, reason)


def _check_auth_field(_text: str, tag: Tag, _labels: Labels) -> Iterator[Hit]:
    if tag.name not in {'input', 'textarea'}:
        return
    handler = tag.attrs.get('onpaste', '')
    if re.search(r'preventDefault|return\s+false|^\W*false\W*$', handler):
        yield Hit('PASTE-BLOCKED', tag.start)
    if tag.name == 'input' and _int_value(tag.attrs, 'maxlength') == 1:
        yield Hit('OTP-SPLIT', tag.start)


NAMING_ATTRS = ('aria-label', 'aria-labelledby', 'title')
# A spread can carry alt, aria-label or an id, so name/label rules skip
# spread tags; these read only attributes the spread can't remove.
SPREAD_SAFE_CHECKS = (_check_tabindex, _check_outline_class)
TAG_CHECKS = (
    *SPREAD_SAFE_CHECKS,
    _check_img,
    _check_control_name,
    _check_click,
    _check_lang,
    _check_field_label,
    _check_target_class,
    _check_viewport,
    _check_auth_field,
)


def _field_labelled(tag: Tag, labels: Labels) -> bool:
    attrs = tag.attrs
    if any(has_value(attrs, a) for a in NAMING_ATTRS):
        return True
    field_id = attrs.get('id')
    if field_id is not None and (
        field_id in labels.targets or literal(field_id) in labels.targets
    ):
        return True
    return any(start <= tag.start < end for start, end in labels.spans)


def _viewport_blocks_zoom(content: str) -> str:
    """Why a viewport content string blocks zoom, per ACT rule b4f0c3."""
    pairs = {
        k.strip().lower(): v.strip().lower()
        for k, _, v in (
            part.partition('=') for part in re.split(r'[,;]', content)
        )
    }
    if pairs.get('user-scalable') in {'no', '0'}:
        return 'user-scalable=no'
    scale = pairs.get('maximum-scale')
    if scale is None:
        return ''
    try:
        value = float(scale)
    except ValueError:
        value = 1.0
    if 0 <= value < MIN_ZOOM_SCALE:
        return f'maximum-scale={scale}'
    return ''


# --- CSS -------------------------------------------------------------------

CSS_BLOCK = _c(r'([^{}]*)\{([^{}]*)\}')
CSS_COMMENT = _c(r'/\*.*?\*/', re.DOTALL)
STYLE_ELEMENT = _c(r'(<style\b[^>]*>)(.*?)</style\s*>', re.DOTALL | re.I)
OUTLINE_OFF = _c(
    r'(?<![\w-])outline(?:-?style|-?width)?[\'"]?\s*:\s*[\'"]?\s*'
    r'(?:none|0(?:px)?)\b',
    re.I,
)
FOCUS_REPLACEMENT = _c(
    r'(?<![\w-])(?:box-?shadow|border(?:-?\w+)?|background(?:-?color)?'
    r'|text-?decoration|outline(?:-?color)?)[\'"]?\s*:\s*'
    r'(?![\'"]?\s*(?:none|0(?:px)?)\s*(?:[\'";,}!]|$))[\'"]?[\w#.(]',
    re.I,
)
INTERACTIVE_SUBJECT = _c(
    r'^(?:button|a|input|select|summary)(?![\w-])'
    r'|\[role=[\'"]?(?:button|link|checkbox|radio|switch|tab|menuitem)'
    r'|\.[\w-]*(?:btn|button|close|toggle|chip|dot|tab|link)(?![\w])',
)
SIZE_DECL = _c(
    r'(?<![\w-])(min-height|min-width|height|width)\s*:\s*'
    r'(\d*\.?\d+)(px|rem|em)\b',
)


def _css_blocks(text: str) -> Iterator[tuple[str, str, int, int]]:
    """Innermost `selector { body }` blocks: selector, body, offsets."""
    for match in CSS_BLOCK.finditer(text):
        selector = str(match.group(1))
        trimmed = selector.rsplit(';', 1)[-1]
        sel_offset = match.start(1) + len(selector) - len(trimmed)
        lead = len(trimmed) - len(trimmed.lstrip())
        yield (
            trimmed.strip(),
            str(match.group(2)),
            sel_offset + lead,
            match.start(2),
        )


GLOBAL_SELECTORS = frozenset({'', '*', 'html', ':root'})
FOCUS_PSEUDOS = _c(r':focus(?:-visible|-within)?|:not\([^)]*\)')


def _selector_bases(selector: str) -> set[str]:
    """Each comma part with focus pseudo-classes removed; '*' = global.

    Tolerates CSS-in-JS keys like `'&:focus-visible':`.
    """
    bases = set()
    for part in selector.split(','):
        cleaned = part.strip().rstrip(':').strip().strip('\'"')
        if not cleaned:
            continue
        base = FOCUS_PSEUDOS.sub('', cleaned).strip()
        bases.add('*' if base in GLOBAL_SELECTORS else base)
    return bases


def _outline_hits(text: str) -> Iterator[Hit]:
    blocks = list(_css_blocks(text))
    # A :focus-visible ring only stands in for the outlines it covers:
    # a global one covers everything, `button:focus-visible` only buttons.
    covered: set[str] = set()
    for selector, body, _, _ in blocks:
        if 'focus-visible' in selector and FOCUS_REPLACEMENT.search(body):
            covered |= _selector_bases(selector)
    for selector, body, _, body_offset in blocks:
        off = OUTLINE_OFF.search(body)
        if not off:
            continue
        # A border or background in a non-focus rule shows all the time,
        # so it says nothing about where focus is.
        replaced_here = (
            'focus' in selector.lower()
            and FOCUS_REPLACEMENT.search(body) is not None
        )
        if replaced_here or '*' in covered:
            continue
        if _selector_bases(selector) & covered:
            continue
        yield Hit('OUTLINE-NONE', body_offset + off.start())


def _px(amount: str, unit: str) -> float:
    value = float(amount)
    return value if unit == 'px' else value * BASE_FONT_PX


def _targets_interactive(selector: str) -> bool:
    """Does any comma part's subject (its last compound) name a control?

    `.icon-link svg` sizes the icon inside a link, not the link.
    """
    subjects = (
        re.split(r'\s*[>+~]\s*|\s+', part.strip())[-1]
        for part in selector.split(',')
    )
    return any(INTERACTIVE_SUBJECT.search(s) for s in subjects)


def _target_size_hits(css: str) -> Iterator[Hit]:
    for selector, body, sel_offset, _ in _css_blocks(css):
        if not _targets_interactive(selector):
            continue
        sizes: dict[str, float] = {}
        for prop, amount, unit in SIZE_DECL.findall(body):
            sizes[prop] = _px(amount, unit)
        dims = [
            max(sizes[dim], sizes.get(f'min-{dim}', 0))
            for dim in ('height', 'width')
            if dim in sizes
        ]
        if dims and min(dims) < MIN_TARGET_PX:
            yield Hit('TARGET-SIZE-SMALL', sel_offset, f'{min(dims):g}px')


ORIENTATION_MEDIA = _c(
    r'@media[^{]*orientation\s*:\s*(?:portrait|landscape)[^{]*\{',
    re.I,
)


def _orientation_css_hits(css: str) -> Iterator[Hit]:
    for match in ORIENTATION_MEDIA.finditer(css):
        end = _skip_balanced(css, match.end() - 1)
        if re.search(r'rotate\(', css[match.end() : end]):
            yield Hit('ORIENTATION-LOCK', match.start(), 'CSS rotation')


def _style_sheets(text: str) -> Iterator[str]:
    """Each <style> element's CSS, padded so offsets match the file."""
    for match in STYLE_ELEMENT.finditer(text):
        before = re.sub(r'[^\n]', ' ', text[: match.start(2)])
        yield before + str(match.group(2))


# --- scripts and manifests -------------------------------------------------

JS_MAX_SCALE = _c(r'\bmaximumScale\s*:\s*(\d*\.?\d+)')
JS_USER_SCALABLE = _c(r'\buserScalable\s*:\s*false\b')
ORIENTATION_LOCK_CALL = _c(r'\bscreen\.orientation\.lock\s*\(')
PASTE_LISTENER = _c(
    r'addEventListener\(\s*[\'"]paste[\'"][^;]{0,200}?'
    r'preventDefault',
    re.DOTALL,
)
MANIFEST_ORIENTATION = _c(
    r'"orientation"\s*:\s*"(portrait|landscape)[\w-]*"',
)


def _script_hits(text: str) -> Iterator[Hit]:
    for match in JS_MAX_SCALE.finditer(text):
        if float(match.group(1)) < MIN_ZOOM_SCALE:
            yield Hit(
                'VIEWPORT-NO-ZOOM',
                match.start(),
                f'maximumScale: {match.group(1)}',
            )
    for match in JS_USER_SCALABLE.finditer(text):
        yield Hit('VIEWPORT-NO-ZOOM', match.start(), 'userScalable: false')
    for match in ORIENTATION_LOCK_CALL.finditer(text):
        yield Hit('ORIENTATION-LOCK', match.start(), 'screen.orientation.lock')
    for match in PASTE_LISTENER.finditer(text):
        yield Hit('PASTE-BLOCKED', match.start())


def _manifest_hits(text: str) -> Iterator[Hit]:
    for match in MANIFEST_ORIENTATION.finditer(text):
        yield Hit('ORIENTATION-LOCK', match.start(), 'web app manifest')


# --- assembly --------------------------------------------------------------


def _hits(path: str, text: str) -> Iterator[Hit]:
    kinds = file_kinds(Path(path))
    if 'markup' in kinds:
        yield from _markup_hits(text, html='html' in kinds)
    if kinds & {'markup', 'script', 'css'}:
        yield from _outline_hits(CSS_COMMENT.sub(_blank, text))
    if 'script' in kinds:
        yield from _script_hits(text)
    sheets = []
    if 'css' in kinds:
        sheets.append(CSS_COMMENT.sub(_blank, text))
    if 'html' in kinds:
        sheets.extend(CSS_COMMENT.sub(_blank, s) for s in _style_sheets(text))
    for css in sheets:
        yield from _target_size_hits(css)
        yield from _orientation_css_hits(css)
    if 'manifest' in kinds:
        yield from _manifest_hits(text)


def scan_text(path: str, text: str) -> list[Finding]:
    """Findings for one file's text; the path decides which rules run."""
    line_starts = [0, *(m.end() for m in re.finditer('\n', text))]
    lines = text.split('\n')
    findings: dict[tuple[str, int], Finding] = {}
    for hit in _hits(path, text):
        line = bisect.bisect_right(line_starts, hit.offset)
        source = lines[line - 1] if line - 1 < len(lines) else ''
        if SUPPRESS in source:
            continue
        rule = RULES[hit.rule]
        criterion = CRITERIA[rule.criterion]
        message = (
            f'{rule.message} ({hit.detail})' if hit.detail else rule.message
        )
        findings.setdefault(
            (hit.rule, line),
            Finding(
                rule=rule.id,
                criterion=rule.criterion,
                name=criterion.name,
                level=criterion.level,
                path=path,
                line=line,
                message=message,
                fix=rule.fix,
                ref=rule.ref,
                understanding=criterion.understanding,
                snippet=source.strip()[:SNIPPET_CHARS],
            ),
        )
    return sorted(findings.values(), key=lambda f: (f.line, f.rule))


def _git_files(root: Path) -> list[Path] | None:
    """Tracked plus untracked-but-not-ignored files, if root is in git."""
    try:
        result = subprocess.run(
            ['git', 'ls-files', '-co', '--exclude-standard', '-z'],
            cwd=root,
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    names = result.stdout.decode(errors='replace').split('\0')
    return [root / name for name in names if name]


def _walk(root: Path) -> Iterator[Path]:
    listed = _git_files(root)
    for path in listed or root.rglob('*'):
        relative = path.relative_to(root).parts
        if any(part in SKIPPED_DIRECTORIES for part in relative[:-1]):
            continue
        if path.is_file() and file_kinds(path):
            yield path


def _read(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        return path.read_text(errors='replace')
    except OSError:
        return None


def scan_paths(paths: Sequence[Path]) -> Report:
    """Scan files and directories; directories respect .gitignore."""
    report = Report()
    seen: set[Path] = set()
    for target in paths:
        if not target.exists():
            msg = f'no such path: {target}'
            raise A11yReviewError(msg)
        files = _walk(target) if target.is_dir() else iter([target])
        for path in files:
            resolved = path.resolve()
            # A diff piped through xargs names .md and .py files too; they
            # must not count as scanned, or a UI-free diff exits 0.
            if resolved in seen or not file_kinds(path):
                continue
            seen.add(resolved)
            text = _read(path)
            if text is None:
                continue
            report.files_scanned += 1
            report.findings.extend(scan_text(str(path), text))
    return report


def _criterion_key(number: str) -> tuple[int, ...]:
    return tuple(int(part) for part in number.split('.'))


def filter_report(report: Report, level: str) -> Report:
    """Keep findings at or below a conformance level (A < AA)."""
    allowed = LEVELS[: LEVELS.index(level) + 1]
    return Report(
        findings=[f for f in report.findings if f.level in allowed],
        files_scanned=report.files_scanned,
    )


def render(report: Report) -> str:
    """Human-readable report, grouped by success criterion."""
    lines: list[str] = []
    for number in sorted(CRITERIA, key=_criterion_key):
        found = sorted(
            (f for f in report.findings if f.criterion == number),
            key=lambda f: (f.path, f.line),
        )
        if not found:
            continue
        criterion = CRITERIA[number]
        new = '  [new in 2.2]' if criterion.new_in_22 else ''
        lines.append(f'{number} {criterion.name} ({criterion.level}){new}')
        lines.append(f'  {criterion.understanding}')
        for finding in found:
            lines.append(
                f'  {finding.path}:{finding.line}  {finding.rule}  '
                f'{finding.message}',
            )
            if finding.snippet:
                lines.append(f'      > {finding.snippet}')
            lines.append(f'      fix: {finding.fix}')
            lines.append(f'      ref: {finding.ref}')
        lines.append('')
    counts = dict.fromkeys(LEVELS, 0)
    for finding in report.findings:
        counts[finding.level] += 1
    lines.append(
        f'{len(report.findings)} finding(s) '
        f'({counts["A"]} A, {counts["AA"]} AA) in '
        f'{report.files_scanned} file(s) scanned. These are leads: confirm '
        'each in the code; contrast, focus visibility, reflow and the '
        'rest need a browser.',
    )
    return '\n'.join(lines) + '\n'


def as_json(report: Report) -> str:
    """The same report, machine-readable."""
    return json.dumps(
        {
            'findings': [asdict(f) for f in report.findings],
            'files_scanned': report.files_scanned,
        },
        indent=2,
    )


def version() -> str:
    """This checkout's plugin version, or `unknown` outside one."""
    manifest = (
        Path(__file__).resolve().parents[3] / '.claude-plugin' / 'plugin.json'
    )
    try:
        return str(json.loads(manifest.read_text())['version'])
    except (OSError, ValueError, KeyError):
        return 'unknown'


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point. 0 nothing found, 1 findings, 2 nothing to scan."""
    parser = argparse.ArgumentParser(
        prog='a11y-review',
        description=(
            'Greppable WCAG 2.2 checks over HTML, CSS and JSX/TSX. Hits are '
            'leads with a success criterion, level, file:line, fix and W3C '
            'link; the a11y-review playbook does the rest.'
        ),
        epilog=(
            'Diff only: git diff --name-only --diff-filter=d main... | '
            'xargs -r a11y-review'
        ),
    )
    parser.add_argument(
        '--version',
        action='version',
        version=f'a11y-review {version()}',
    )
    parser.add_argument(
        'paths',
        nargs='*',
        type=Path,
        default=[Path()],
        help='files or directories (default: cwd; directories honour '
        '.gitignore)',
    )
    parser.add_argument(
        '--json',
        action='store_true',
        dest='as_json',
        help='machine-readable output',
    )
    parser.add_argument(
        '--level',
        choices=LEVELS,
        default='AA',
        help='highest conformance level to report (default: AA, i.e. A '
        'and AA)',
    )
    args = parser.parse_args(argv)

    try:
        report = filter_report(scan_paths(args.paths), args.level)
    except A11yReviewError as error:
        print(f'a11y-review: {error}', file=sys.stderr)
        return EXIT_UNUSABLE

    print(as_json(report) if args.as_json else render(report), end='')
    if report.files_scanned == 0:
        print(
            'a11y-review: nothing scannable (no HTML, CSS, JS/TS/JSX/TSX, '
            'Vue, Svelte or manifest files) under the given paths',
            file=sys.stderr,
        )
        return EXIT_UNUSABLE
    return EXIT_FINDINGS if report.findings else EXIT_OK


if __name__ == '__main__':
    sys.exit(main())
