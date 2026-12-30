"""The maths against FIRST's published scores and reference calculators."""

import ast
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import cvss_math

FIRST = json.loads(
    (Path(__file__).parent / 'test_first_scores.json').read_text(),
)
V4_BASE = 'CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N'
V31_BASE = 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N'


# From https://www.first.org/cvss/v4.0/user-guide, /examples and /faq.
@pytest.mark.parametrize(
    ('metrics', 'label', 'score', 'band'),
    [
        (
            'AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N',
            'CVSS-B',
            8.7,
            'High',
        ),
        (
            'AV:L/AC:L/AT:N/PR:L/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N',
            'CVSS-B',
            8.5,
            'High',
        ),
        (
            'AV:N/AC:L/AT:P/PR:N/UI:P/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N/E:U',
            'CVSS-BT',
            5.2,
            'Medium',
        ),
        (
            (
                'AV:N/AC:L/AT:P/PR:N/UI:N/VC:H/VI:L/VA:L/SC:N/SI:N/SA:N'
                '/CR:H/IR:L/AR:L/MAV:N/MAC:H/MVC:H/MVI:L/MVA:L'
            ),
            'CVSS-BE',
            8.1,
            'High',
        ),
        (
            'AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N/E:A',
            'CVSS-BT',
            9.3,
            'Critical',
        ),
        (
            'AV:P/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:H/SA:N/S:P/V:D',
            'CVSS-B',
            8.3,
            'High',
        ),
        (
            'AV:N/AC:L/AT:N/PR:N/UI:N/VC:N/VI:N/VA:N/SC:N/SI:N/SA:N',
            'CVSS-B',
            0.0,
            'None',
        ),
    ],
)
def test_v4_published_scores(
    metrics: str,
    label: str,
    score: float,
    band: str,
) -> None:
    result = cvss_math.score(cvss_math.parse(f'CVSS:4.0/{metrics}'))

    assert (result.label, result.score, result.band) == (label, score, band)


# From https://www.first.org/cvss/v3.1/examples and /v4.0/examples.
@pytest.mark.parametrize(
    ('metrics', 'label', 'score', 'band'),
    [
        ('AV:N/AC:L/PR:L/UI:N/S:C/C:L/I:L/A:N', 'Base', 6.4, 'Medium'),
        ('AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N', 'Base', 3.1, 'Low'),
        ('AV:N/AC:L/PR:L/UI:N/S:C/C:H/I:H/A:H', 'Base', 9.9, 'Critical'),
        ('AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N', 'Base', 7.5, 'High'),
        (
            'AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N/E:F/RL:O/RC:C',
            'Temporal',
            7.0,
            'High',
        ),
        ('AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H', 'Base', 10.0, 'Critical'),
    ],
)
def test_v31_published_scores(
    metrics: str,
    label: str,
    score: float,
    band: str,
) -> None:
    result = cvss_math.score(cvss_math.parse(f'CVSS:3.1/{metrics}'))

    assert (result.label, result.score, result.band) == (label, score, band)


def test_v4_matches_the_first_calculator() -> None:
    ours = {v: cvss_math.score(cvss_math.parse(v)).score for v in FIRST['v4']}

    assert ours == FIRST['v4']


def test_v4_adds_floats_as_the_first_calculator_does() -> None:
    vector = (
        'CVSS:4.0/AV:L/AC:L/AT:P/PR:H/UI:P/VC:N/VI:L/VA:N/SC:L/SI:H/SA:H'
        '/E:U/IR:L/AR:M/MAV:P/MAC:H/MPR:H/MUI:N/MVC:H/MVI:N/MSC:N/MSI:N'
        '/MSA:L'
    )

    assert cvss_math.score(cvss_math.parse(vector)).score == 0.4


def test_v31_matches_the_first_calculator() -> None:
    ours = {v: cvss_math.v31_scores(cvss_math.parse(v)) for v in FIRST['v31']}

    assert ours == {v: tuple(scores) for v, scores in FIRST['v31'].items()}


@pytest.mark.skipif(
    'CVSS_RESOURCES' not in os.environ,
    reason='set CVSS_RESOURCES to a clone of FIRSTdotorg/cvss-resources',
)
@pytest.mark.parametrize(
    'name',
    ['macro-scores', 'reference-scores', 'base-threat-scores'],
)
def test_v4_matches_the_first_reference_set(name: str) -> None:
    folder = Path(os.environ['CVSS_RESOURCES']) / 'vectorFiles'
    vectors = (folder / name.replace('scores', 'vectors')).read_text()
    scores = (folder / name).read_text()
    wrong = []
    for vector, line in zip(
        vectors.splitlines(),
        scores.splitlines(),
        strict=True,
    ):
        if line.startswith('Invalid') or "'score': 'error'" in line:
            with pytest.raises(cvss_math.VectorError):
                cvss_math.parse(vector)
            continue
        expected = ast.literal_eval(line)['score']
        ours = cvss_math.score(cvss_math.parse(vector)).score
        if ours != expected:
            wrong.append((vector, ours, expected))

    assert wrong == []


@pytest.mark.parametrize(
    ('vector', 'message'),
    [
        (V4_BASE.replace('AV:N', 'AV:F'), 'AV'),
        (V4_BASE + '/E:A/E:X', 'twice'),
        (V4_BASE.replace('UI:N', 'ui:N'), 'ui'),
        (V4_BASE.removeprefix('CVSS:4.0/'), 'CVSS:4.0'),
        (V4_BASE.replace('/VA:N', ''), 'VA'),
        (V4_BASE + '/', 'empty'),
        (V4_BASE + '/E', 'E'),
        (V31_BASE + '/VC:H', 'VC'),
        (V31_BASE.replace('/S:U', ''), 'S'),
        ('CVSS:3.0' + V31_BASE.removeprefix('CVSS:3.1'), '3.0'),
        ('AV:N/AC:M/Au:N/C:C/I:C/A:C', 'v2'),
        ('(AV:N/AC:M/Au:N/C:C/I:C/A:C)', 'v2'),
        ('CVSS:5.0/AV:N', '5.0'),
        ('', 'vector'),
    ],
)
def test_invalid_vectors_say_what_is_wrong(vector: str, message: str) -> None:
    with pytest.raises(cvss_math.VectorError, match=message):
        cvss_math.parse(vector)


def test_v4_wrong_order_is_invalid_and_offers_the_right_one() -> None:
    swapped = V4_BASE.replace('AV:N/AC:L', 'AC:L/AV:N')

    with pytest.raises(cvss_math.VectorError, match=V4_BASE):
        cvss_math.parse(swapped)


def test_v31_accepts_any_order() -> None:
    vector = 'CVSS:3.1/S:U/AV:N/AC:L/PR:H/UI:N/C:L/I:L/A:N/E:F/RL:X'

    assert cvss_math.parse(vector).text() == (
        'CVSS:3.1/AV:N/AC:L/PR:H/UI:N/S:U/C:L/I:L/A:N/E:F'
    )


@pytest.mark.parametrize(
    ('extra', 'label'),
    [
        ('', 'CVSS-B'),
        ('/E:X/CR:X', 'CVSS-B'),
        ('/E:P', 'CVSS-BT'),
        ('/CR:L', 'CVSS-BE'),
        ('/E:P/MAV:A', 'CVSS-BTE'),
        ('/AU:Y/U:Red', 'CVSS-B'),
    ],
)
def test_v4_label_names_only_the_groups_used(extra: str, label: str) -> None:
    assert cvss_math.score(cvss_math.parse(V4_BASE + extra)).label == label


@pytest.mark.parametrize(
    ('change', 'score'),
    [('AV:L', 6.9), ('VI:H,VA:H', 9.3), ('E:P', 7.7)],
)
def test_change_replaces_or_adds_metrics(change: str, score: float) -> None:
    changed = cvss_math.change(cvss_math.parse(V4_BASE), change)

    assert cvss_math.score(changed).score == score


@pytest.mark.parametrize('change', ['AV:Z', 'S:C', 'PR', '', 'AV:L,AV:P'])
def test_change_rejects_what_the_version_does_not_have(change: str) -> None:
    with pytest.raises(cvss_math.VectorError):
        cvss_math.change(cvss_math.parse(V4_BASE), change)


def test_flips_are_single_base_changes_that_move_the_band() -> None:
    vector = cvss_math.parse(V31_BASE)
    flips = dict(cvss_math.flips(vector))

    assert flips['C:L'].band == 'Medium'
    assert 'PR:N' not in flips
    assert all(result.band != 'High' for result in flips.values())
