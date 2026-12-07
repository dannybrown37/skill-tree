"""Rule tests for the a11y-review checker."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from a11y_review_cli import (
    CRITERIA,
    EXIT_FINDINGS,
    EXIT_OK,
    EXIT_UNUSABLE,
    RULES,
    main,
    scan_paths,
    scan_text,
)

if TYPE_CHECKING:
    from pathlib import Path


ROLE_BUTTON_DIV = (
    '<div role="button" tabIndex={0} onClick={go} onKeyDown={key}>Go</div>\n'
)


def rules_hit(filename: str, text: str) -> set[str]:
    return {finding.rule for finding in scan_text(filename, text)}


@pytest.mark.parametrize(
    ('filename', 'text', 'rule'),
    [
        # 1.1.1 Non-text Content
        ('page.html', '<img src="cat.jpg">\n', 'IMG-NO-ALT'),
        (
            'Card.tsx',
            '<img src={user.avatar} className="h-8" />\n',
            'IMG-NO-ALT',
        ),
        (
            'Card.tsx',
            '<img\n  src={src}\n  onLoad={() => setReady(true)}\n/>\n',
            'IMG-NO-ALT',
        ),
        ('page.html', '<input type="image" src="go.png">\n', 'IMG-NO-ALT'),
        # 4.1.2 Name, Role, Value: buttons and links
        (
            'Nav.tsx',
            '<button onClick={close}><XIcon /></button>\n',
            'BUTTON-NO-NAME',
        ),
        (
            'page.html',
            '<button class="menu"><svg><path d="M0"/></svg></button>\n',
            'BUTTON-NO-NAME',
        ),
        ('page.html', '<button></button>\n', 'BUTTON-NO-NAME'),
        (
            'page.html',
            '<button><img src="x.svg" alt=""></button>\n',
            'BUTTON-NO-NAME',
        ),
        (
            'page.html',
            '<button aria-label="">\n<i></i></button>\n',
            'BUTTON-NO-NAME',
        ),
        (
            'Footer.tsx',
            '<a href="https://github.com/me"><GithubIcon /></a>\n',
            'LINK-NO-NAME',
        ),
        # 2.4.3 Focus Order
        (
            'page.html',
            '<a href="/" tabindex="1">Home</a>\n',
            'TABINDEX-POSITIVE',
        ),
        (
            'Form.tsx',
            '<input tabIndex={3} aria-label="q" />\n',
            'TABINDEX-POSITIVE',
        ),
        ('Form.tsx', '<div tabIndex="2">x</div>\n', 'TABINDEX-POSITIVE'),
        # 2.4.7 Focus Visible
        ('site.css', 'button:focus { outline: none; }\n', 'OUTLINE-NONE'),
        ('site.css', 'a:focus {\n  outline: 0;\n}\n', 'OUTLINE-NONE'),
        (
            'site.scss',
            '.btn {\n  &:focus { outline: none }\n}\n',
            'OUTLINE-NONE',
        ),
        (
            'page.html',
            '<style>*:focus { outline-style: none; }</style>\n',
            'OUTLINE-NONE',
        ),
        (
            'Button.tsx',
            "const style = { outline: 'none', color: 'red' };\n",
            'OUTLINE-NONE',
        ),
        (
            'Button.tsx',
            '<button className="rounded focus:outline-none">Go</button>\n',
            'OUTLINE-NONE',
        ),
        # 2.1.1 Keyboard / 4.1.2: click handlers on non-interactive elements
        ('Row.tsx', '<div onClick={open}>Open</div>\n', 'CLICK-NO-ROLE'),
        ('Row.tsx', '<div onClick={open}>Open</div>\n', 'CLICK-NO-KEYBOARD'),
        (
            'Row.tsx',
            '<span role="button" onClick={open}>Open</span>\n',
            'CLICK-NO-KEYBOARD',
        ),
        (
            'Row.tsx',
            '<li role="button" tabIndex={0} onClick={open}>Open</li>\n',
            'CLICK-NO-KEYBOARD',
        ),
        (
            'page.html',
            '<span onclick="toggle()"><img src="c.png" alt="Agree"></span>\n',
            'CLICK-NO-ROLE',
        ),
        # 3.1.1 Language of Page
        (
            'index.html',
            '<!doctype html>\n<html>\n<head></head></html>\n',
            'HTML-NO-LANG',
        ),
        ('index.html', '<html lang="">\n</html>\n', 'HTML-NO-LANG'),
        (
            'layout.tsx',
            'return <html><body>{children}</body></html>;\n',
            'HTML-NO-LANG',
        ),
        # 4.1.2 / 3.3.2: form fields
        (
            'Form.tsx',
            '<input type="email" placeholder="Email" />\n',
            'INPUT-NO-LABEL',
        ),
        ('page.html', '<input name="q">\n', 'INPUT-NO-LABEL'),
        (
            'page.html',
            '<select name="size"><option>S</option></select>\n',
            'INPUT-NO-LABEL',
        ),
        ('page.html', '<textarea name="msg"></textarea>\n', 'INPUT-NO-LABEL'),
        (
            'page.html',
            '<label for="other">Name</label><input id="name">\n',
            'INPUT-NO-LABEL',
        ),
        # 2.5.8 Target Size (Minimum)
        (
            'site.css',
            '.icon-btn { width: 16px; height: 16px; }\n',
            'TARGET-SIZE-SMALL',
        ),
        (
            'site.css',
            'button.close {\n  height: 20px;\n}\n',
            'TARGET-SIZE-SMALL',
        ),
        (
            'site.css',
            'nav a { min-height: 1rem; height: 1rem; }\n',
            'TARGET-SIZE-SMALL',
        ),
        (
            'site.css',
            '[role="button"] { width: 1.25rem; height: 1.25rem; }\n',
            'TARGET-SIZE-SMALL',
        ),
        (
            'Icon.tsx',
            '<button className="h-4 w-4" aria-label="Close">x</button>\n',
            'TARGET-SIZE-SMALL',
        ),
        (
            'Icon.tsx',
            '<a href="/x" className="size-5" aria-label="X" />\n',
            'TARGET-SIZE-SMALL',
        ),
        # 1.4.4 / 1.4.10: zoom disabled
        (
            'index.html',
            '<meta name="viewport" content="width=100, user-scalable=no">\n',
            'VIEWPORT-NO-ZOOM',
        ),
        (
            'index.html',
            '<meta name="viewport" content="width=100, maximum-scale=1">\n',
            'VIEWPORT-NO-ZOOM',
        ),
        (
            'index.html',
            '<meta content="maximum-scale=1.5" name="viewport">\n',
            'VIEWPORT-NO-ZOOM',
        ),
        (
            'layout.tsx',
            'export const viewport = { width: 100, maximumScale: 1 };\n',
            'VIEWPORT-NO-ZOOM',
        ),
        (
            'layout.tsx',
            'export const viewport = { userScalable: false };\n',
            'VIEWPORT-NO-ZOOM',
        ),
        # 1.3.4 Orientation
        (
            'app.ts',
            'await screen.orientation.lock("portrait");\n',
            'ORIENTATION-LOCK',
        ),
        (
            'manifest.json',
            '{"name": "x", "orientation": "portrait"}\n',
            'ORIENTATION-LOCK',
        ),
        (
            'site.webmanifest',
            '{"orientation": "landscape-primary"}\n',
            'ORIENTATION-LOCK',
        ),
        (
            'site.css',
            (
                '@media (orientation: portrait) {\n'
                '  body { transform: rotate(90deg); }\n}\n'
            ),
            'ORIENTATION-LOCK',
        ),
        # 3.3.8 Accessible Authentication
        (
            'Login.tsx',
            '<input type="password" onPaste={(e) => e.preventDefault()} />\n',
            'PASTE-BLOCKED',
        ),
        (
            'login.html',
            '<input type="password" onpaste="return false">\n',
            'PASTE-BLOCKED',
        ),
        (
            'Otp.tsx',
            '<input inputMode="numeric" maxLength={1} aria-label="D1" />\n',
            'OTP-SPLIT',
        ),
        (
            'otp.html',
            '<input maxlength="1" aria-label="Digit 1">\n',
            'OTP-SPLIT',
        ),
    ],
)
def test_rule_fires(filename: str, text: str, rule: str) -> None:
    assert rule in rules_hit(filename, text)


@pytest.mark.parametrize(
    ('filename', 'text', 'rule'),
    [
        (
            'page.html',
            '<img src="cat.jpg" alt="A cat asleep">\n',
            'IMG-NO-ALT',
        ),
        ('page.html', '<img src="rule.png" alt="">\n', 'IMG-NO-ALT'),
        ('Card.tsx', '<img src={src} alt={user.name} />\n', 'IMG-NO-ALT'),
        (
            'Card.tsx',
            '<img src={src} aria-labelledby="cap" />\n',
            'IMG-NO-ALT',
        ),
        ('Card.tsx', '<img {...props} />\n', 'IMG-NO-ALT'),
        ('Card.tsx', '<Image src={src} alt="Logo" />\n', 'IMG-NO-ALT'),
        (
            'Nav.tsx',
            '<button onClick={close}>Close</button>\n',
            'BUTTON-NO-NAME',
        ),
        (
            'Nav.tsx',
            '<button aria-label="Close" onClick={close}><XIcon /></button>\n',
            'BUTTON-NO-NAME',
        ),
        ('Nav.tsx', '<button>{t("save")}</button>\n', 'BUTTON-NO-NAME'),
        (
            'Nav.tsx',
            (
                '<button><XIcon /><span className="sr-only">Close</span>'
                '</button>\n'
            ),
            'BUTTON-NO-NAME',
        ),
        (
            'page.html',
            '<button><img src="x.svg" alt="Close"></button>\n',
            'BUTTON-NO-NAME',
        ),
        (
            'page.html',
            '<button><svg><title>Menu</title><path d="M0"/></svg></button>\n',
            'BUTTON-NO-NAME',
        ),
        ('Nav.tsx', '<button {...rest} />\n', 'BUTTON-NO-NAME'),
        (
            'Nav.tsx',
            '<button aria-labelledby="h1"><XIcon /></button>\n',
            'BUTTON-NO-NAME',
        ),
        ('page.html', '<a href="/about">About</a>\n', 'LINK-NO-NAME'),
        ('page.html', '<a id="top"></a>\n', 'LINK-NO-NAME'),
        (
            'page.html',
            '<a href="/" tabindex="0">Home</a>\n',
            'TABINDEX-POSITIVE',
        ),
        ('page.html', '<div tabindex="-1">x</div>\n', 'TABINDEX-POSITIVE'),
        ('Form.tsx', '<div tabIndex={-1}>x</div>\n', 'TABINDEX-POSITIVE'),
        (
            'site.css',
            'button:focus { outline: none; box-shadow: 0 0 0 3px #1d4ed8; }\n',
            'OUTLINE-NONE',
        ),
        (
            'site.css',
            (
                ':focus { outline: none; }\n'
                ':focus-visible { outline: 2px solid #1d4ed8; }\n'
            ),
            'OUTLINE-NONE',
        ),
        (
            'site.css',
            'a:focus { outline: 2px solid currentColor; }\n',
            'OUTLINE-NONE',
        ),
        (
            'Button.tsx',
            (
                '<button className="focus:outline-none focus-visible:ring-2">'
                'Go</button>\n'
            ),
            'OUTLINE-NONE',
        ),
        (
            'site.css',
            '/* a11y-review: ignore */ .canvas:focus { outline: none; }\n',
            'OUTLINE-NONE',
        ),
        ('Row.tsx', '<button onClick={open}>Open</button>\n', 'CLICK-NO-ROLE'),
        (
            'Row.tsx',
            ROLE_BUTTON_DIV,
            'CLICK-NO-KEYBOARD',
        ),
        (
            'Row.tsx',
            ROLE_BUTTON_DIV,
            'CLICK-NO-ROLE',
        ),
        ('Row.tsx', '<Card onClick={open}>Open</Card>\n', 'CLICK-NO-ROLE'),
        ('index.html', '<html lang="en">\n</html>\n', 'HTML-NO-LANG'),
        ('layout.tsx', '<html lang={locale}>\n', 'HTML-NO-LANG'),
        (
            'Form.tsx',
            '<label>Email <input type="email" /></label>\n',
            'INPUT-NO-LABEL',
        ),
        (
            'Form.tsx',
            (
                '<label htmlFor="email">Email</label>\n'
                '<input id="email" type="email" />\n'
            ),
            'INPUT-NO-LABEL',
        ),
        (
            'Form.tsx',
            '<label htmlFor={id}>Email</label><input id={id} />\n',
            'INPUT-NO-LABEL',
        ),
        ('Form.tsx', '<input aria-label="Search" />\n', 'INPUT-NO-LABEL'),
        ('page.html', '<input type="hidden" name="csrf">\n', 'INPUT-NO-LABEL'),
        (
            'page.html',
            '<input type="submit" value="Send">\n',
            'INPUT-NO-LABEL',
        ),
        ('Form.tsx', '<input {...field} />\n', 'INPUT-NO-LABEL'),
        (
            'site.css',
            '.icon-btn { width: 24px; height: 24px; }\n',
            'TARGET-SIZE-SMALL',
        ),
        (
            'site.css',
            '.badge { width: 12px; height: 12px; }\n',
            'TARGET-SIZE-SMALL',
        ),
        (
            'site.css',
            '.icon-link svg { width: 18px; height: 18px; }\n',
            'TARGET-SIZE-SMALL',
        ),
        (
            'site.css',
            'button > .glyph, a span { width: 12px; height: 12px; }\n',
            'TARGET-SIZE-SMALL',
        ),
        ('site.css', 'button { line-height: 16px; }\n', 'TARGET-SIZE-SMALL'),
        ('site.css', 'button { min-height: 44px; }\n', 'TARGET-SIZE-SMALL'),
        (
            'Icon.tsx',
            '<button className="h-11 w-11" aria-label="Close">x</button>\n',
            'TARGET-SIZE-SMALL',
        ),
        ('Icon.tsx', '<span className="h-4 w-4" />\n', 'TARGET-SIZE-SMALL'),
        (
            'index.html',
            '<meta name="viewport" content="width=100, initial-scale=1">\n',
            'VIEWPORT-NO-ZOOM',
        ),
        (
            'index.html',
            '<meta name="viewport" content="width=100, maximum-scale=2">\n',
            'VIEWPORT-NO-ZOOM',
        ),
        (
            'index.html',
            '<meta name="viewport" content="user-scalable=yes">\n',
            'VIEWPORT-NO-ZOOM',
        ),
        ('manifest.json', '{"orientation": "any"}\n', 'ORIENTATION-LOCK'),
        (
            'site.css',
            '@media (orientation: portrait) { .side { display: none; } }\n',
            'ORIENTATION-LOCK',
        ),
        (
            'Login.tsx',
            '<input type="password" autoComplete="current-password" />\n',
            'PASTE-BLOCKED',
        ),
        (
            'Otp.tsx',
            '<input autoComplete="one-time-code" aria-label="Code" />\n',
            'OTP-SPLIT',
        ),
    ],
)
def test_rule_does_not_fire(filename: str, text: str, rule: str) -> None:
    assert rule not in rules_hit(filename, text)


def test_finding_points_at_the_tag_line() -> None:
    text = '<main>\n  <p>Hi</p>\n  <img\n    src="a.png"\n  >\n</main>\n'

    [finding] = scan_text('page.html', text)

    assert (finding.path, finding.line, finding.rule) == (
        'page.html',
        3,
        'IMG-NO-ALT',
    )


def test_jsx_arrow_in_attribute_does_not_end_the_tag() -> None:
    text = '<img onError={() => x > 1 && hide()} alt="Logo" src={s} />\n'

    assert 'IMG-NO-ALT' not in rules_hit('Logo.tsx', text)


def test_markup_rules_skip_css_files() -> None:
    assert rules_hit('site.css', '/* <img src="x"> */\n') == set()


def test_target_size_css_rule_skips_jsx_files() -> None:
    text = (
        'const s = { button: { width: 10 } };\nconst b = { height: "16px" };\n'
    )

    assert 'TARGET-SIZE-SMALL' not in rules_hit('styles.ts', text)


@pytest.mark.parametrize('rule', sorted(RULES))
def test_every_rule_has_a_known_criterion_and_w3c_link(rule: str) -> None:
    spec = RULES[rule]

    assert spec.criterion in CRITERIA
    assert spec.ref.startswith('https://www.w3.org/')
    assert spec.fix


def test_finding_carries_level_and_understanding_link() -> None:
    [finding] = scan_text('page.html', '<html>\n</html>\n')

    assert finding.criterion == '3.1.1'
    assert finding.level == 'A'
    assert finding.understanding == (
        'https://www.w3.org/WAI/WCAG22/Understanding/language-of-page.html'
    )


def test_new_in_22_criteria_are_marked() -> None:
    assert CRITERIA['2.5.8'].new_in_22
    assert not CRITERIA['1.1.1'].new_in_22


@pytest.mark.parametrize(
    ('files', 'args', 'code'),
    [
        ({'ok.html': '<html lang="en"><p>Hi</p></html>\n'}, [], EXIT_OK),
        ({'bad.html': '<img src="a.png">\n'}, [], EXIT_FINDINGS),
        ({'notes.txt': 'hello\n'}, [], EXIT_UNUSABLE),
    ],
)
def test_exit_codes(
    tmp_path: Path,
    files: dict[str, str],
    args: list[str],
    code: int,
) -> None:
    for name, body in files.items():
        (tmp_path / name).write_text(body)

    assert main([str(tmp_path), *args]) == code


def test_missing_path_is_unusable(tmp_path: Path) -> None:
    assert main([str(tmp_path / 'nope')]) == EXIT_UNUSABLE


def test_level_a_hides_aa_findings(tmp_path: Path) -> None:
    (tmp_path / 'site.css').write_text('a:focus { outline: none; }\n')

    assert main([str(tmp_path), '--level', 'A']) == EXIT_OK
    assert main([str(tmp_path), '--level', 'AA']) == EXIT_FINDINGS


def test_json_output(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / 'bad.html').write_text('<img src="a.png">\n')

    main([str(tmp_path), '--json'])
    data = json.loads(capsys.readouterr().out)

    [finding] = data['findings']
    assert finding['rule'] == 'IMG-NO-ALT'
    assert finding['criterion'] == '1.1.1'
    assert finding['level'] == 'A'
    assert data['files_scanned'] == 1


def test_text_report_groups_by_criterion(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / 'bad.html').write_text(
        '<html>\n<img src="a.png">\n<a href="/" tabindex="2">x</a>\n</html>\n',
    )

    main([str(tmp_path)])
    out = capsys.readouterr().out

    assert out.index('1.1.1 Non-text Content (A)') < out.index(
        '2.4.3 Focus Order (A)',
    )
    assert out.index('2.4.3 Focus Order (A)') < out.index(
        '3.1.1 Language of Page (A)',
    )
    assert 'bad.html:2' in out
    assert 'fix:' in out
    assert (
        'https://www.w3.org/WAI/WCAG22/Understanding/non-text-content.html'
        in out
    )
    assert '3 finding(s) (3 A, 0 AA)' in out


def test_directory_scan_skips_node_modules(tmp_path: Path) -> None:
    (tmp_path / 'node_modules' / 'lib').mkdir(parents=True)
    (tmp_path / 'node_modules' / 'lib' / 'x.html').write_text(
        '<img src="a">\n',
    )
    (tmp_path / 'ok.html').write_text('<html lang="en"></html>\n')

    report = scan_paths([tmp_path])

    assert report.findings == []
    assert report.files_scanned == 1


def test_explicit_vue_file_is_scanned(tmp_path: Path) -> None:
    target = tmp_path / 'Card.vue'
    target.write_text('<template><img src="a.png"></template>\n')

    report = scan_paths([target])

    assert [f.rule for f in report.findings] == ['IMG-NO-ALT']


@pytest.mark.parametrize(
    ('filename', 'text', 'rule'),
    [
        (
            'a.tsx',
            (
                "<Tip content={<span>Don't do that</span>}>hi</Tip>\n"
                '<img src="x.png" />\n'
            ),
            'IMG-NO-ALT',
        ),
        (
            'b.css',
            'button { background: #fff; border: 0; outline: none; }\n',
            'OUTLINE-NONE',
        ),
        ('b.css', '*:focus { outline: none !important; }\n', 'OUTLINE-NONE'),
        (
            'b.css',
            (
                ':focus { outline: none; }\n'
                'button:focus-visible { outline: 2px solid blue; }\n'
            ),
            'OUTLINE-NONE',
        ),
        (
            'c.tsx',
            '<button className="h-4 w-4 md:h-8 md:w-8" aria-label="X" />\n',
            'TARGET-SIZE-SMALL',
        ),
        ('e.html', '<IMG SRC="a.png">\n', 'IMG-NO-ALT'),
        ('e.html', '<BUTTON></BUTTON>\n', 'BUTTON-NO-NAME'),
    ],
)
def test_review_regressions_fire(filename: str, text: str, rule: str) -> None:
    assert rule in rules_hit(filename, text)


@pytest.mark.parametrize(
    ('filename', 'text', 'rule'),
    [
        (
            'g.js',
            "document.addEventListener('copy', (e) => e.preventDefault());\n",
            'PASTE-BLOCKED',
        ),
        (
            'b.css',
            (
                'button:focus { outline: none; }\n'
                'button:focus-visible { outline: 2px solid blue; }\n'
            ),
            'OUTLINE-NONE',
        ),
        (
            'Button.tsx',
            (
                "const s = { '&:focus': { outline: 'none' },\n"
                "  '&:focus-visible': { boxShadow: '0 0 0 2px blue' } };\n"
            ),
            'OUTLINE-NONE',
        ),
        ('Card.tsx', '<Button icon={<XIcon />} />\n', 'BUTTON-NO-NAME'),
    ],
)
def test_review_regressions_stay_quiet(
    filename: str,
    text: str,
    rule: str,
) -> None:
    assert rule not in rules_hit(filename, text)


def test_line_numbers_ignore_form_feeds() -> None:
    [finding] = scan_text(
        'd.html',
        '<html lang="en">x\x0cy\n<img src="a.png">\n',
    )

    assert finding.line == 2
    assert finding.snippet == '<img src="a.png">'


def test_explicit_non_ui_files_are_not_counted(tmp_path: Path) -> None:
    (tmp_path / 'notes.md').write_text('<img src="a.png">\n')

    assert main([str(tmp_path / 'notes.md')]) == EXIT_UNUSABLE
