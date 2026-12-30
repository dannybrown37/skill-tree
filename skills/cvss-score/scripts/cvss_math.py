#!/usr/bin/env python3
"""CVSS v4.0 and v3.1: parse a vector, score it, change one metric.

No network and no judgement: which value a metric gets is the caller's
call. v3.1 follows the equations in FIRST's specification; v4.0 follows
FIRST's reference calculator (see cvss_v4_table.py for its licence),
step for step, so rounding agrees with it.
"""

from __future__ import annotations

import math
import operator
from dataclasses import dataclass
from functools import reduce
from itertools import product
from typing import TYPE_CHECKING, NamedTuple

from cvss_v4_table import MACRO_SCORES

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

V4 = '4.0'
V31 = '3.1'

# Specification order: FIRST calls any other order invalid in v4.0.
# Values are listed most severe first within the base metrics.
BASE = {
    V4: {
        'AV': 'NALP',
        'AC': 'LH',
        'AT': 'NP',
        'PR': 'NLH',
        'UI': 'NPA',
        'VC': 'HLN',
        'VI': 'HLN',
        'VA': 'HLN',
        'SC': 'HLN',
        'SI': 'HLN',
        'SA': 'HLN',
    },
    V31: {
        'AV': 'NALP',
        'AC': 'LH',
        'PR': 'NLH',
        'UI': 'NR',
        'S': 'CU',
        'C': 'HLN',
        'I': 'HLN',
        'A': 'HLN',
    },
}
THREAT = {
    V4: {'E': 'XAPU'},
    V31: {'E': 'XHFPU', 'RL': 'XUWTO', 'RC': 'XCRU'},
}
REQUIREMENTS = {'CR': 'XHML', 'IR': 'XHML', 'AR': 'XHML'}
ENVIRONMENTAL = {
    version: REQUIREMENTS
    | {
        f'M{name}': f'X{values}' + ('S' if name in ('SI', 'SA') else '')
        for name, values in base.items()
    }
    for version, base in BASE.items()
}
SUPPLEMENTAL = {
    V4: {
        'S': 'XNP',
        'AU': 'XNY',
        'R': 'XAUI',
        'V': 'XDC',
        'RE': 'XLMH',
        'U': ('X', 'Clear', 'Green', 'Amber', 'Red'),
    },
    V31: {},
}
METRICS = {
    version: {
        name: tuple(values)
        for group in (BASE, THREAT, ENVIRONMENTAL, SUPPLEMENTAL)
        for name, values in group[version].items()
    }
    for version in (V4, V31)
}

BANDS = ((9.0, 'Critical'), (7.0, 'High'), (4.0, 'Medium'), (0.1, 'Low'))


class VectorError(ValueError):
    """A vector FIRST's specification does not allow."""


@dataclass(frozen=True)
class Vector:
    """A valid vector. `metrics` holds only what is set (never X)."""

    version: str
    metrics: dict[str, str]

    def text(self) -> str:
        """Write the vector in the specification's order."""
        parts = [
            f'{name}:{self.metrics[name]}'
            for name in METRICS[self.version]
            if name in self.metrics
        ]
        return '/'.join([f'CVSS:{self.version}', *parts])

    def uses(self, group: dict[str, dict[str, str]]) -> bool:
        """Whether any metric of the group is set."""
        return any(name in self.metrics for name in group[self.version])


class Score(NamedTuple):
    """A score with the name FIRST gives that kind of score."""

    label: str
    score: float
    band: str


def band(score: float) -> str:
    """Severity rating for a score; the scale is the same in both."""
    return next((name for floor, name in BANDS if score >= floor), 'None')


def reject_version(text: str) -> VectorError:
    """Explain why a vector without a supported prefix is refused."""
    if 'Au:' in text and not text.startswith('CVSS:'):
        msg = (
            'this is a CVSS v2 vector: it can be explained, not scored '
            'here. Score the hole again in 4.0.'
        )
    elif text.startswith('CVSS:3.0/'):
        msg = (
            'CVSS 3.0 is not scored here. 3.1 has the same metrics: check '
            'each answer against its clearer wording, then use CVSS:3.1.'
        )
    elif text.startswith('CVSS:'):
        version = text.removeprefix('CVSS:').partition('/')[0]
        msg = f'unknown CVSS version {version!r}: use 4.0 or 3.1'
    else:
        msg = 'not a vector: it must start with CVSS:4.0/ or CVSS:3.1/'
    return VectorError(msg)


def read_metric(version: str, part: str) -> tuple[str, str]:
    """Read one NAME:VALUE and check both against the version."""
    if not part:
        msg = 'empty metric: look for a doubled or trailing "/"'
        raise VectorError(msg)
    name, colon, value = part.partition(':')
    allowed = METRICS[version].get(name)
    if not colon or allowed is None:
        msg = f'{part!r} is not a CVSS {version} metric'
        raise VectorError(msg)
    if value not in allowed:
        msg = f'{part!r}: {name} must be one of {", ".join(allowed)}'
        raise VectorError(msg)
    return name, value


def read_metrics(version: str, parts: list[str]) -> dict[str, str]:
    """Read NAME:VALUE parts, refusing a metric given twice."""
    found: dict[str, str] = {}
    for part in parts:
        name, value = read_metric(version, part)
        if name in found:
            msg = f'{name} is given twice'
            raise VectorError(msg)
        found[name] = value
    return found


def without_defaults(metrics: dict[str, str]) -> dict[str, str]:
    """Drop X (Not Defined), which means the same as leaving it out."""
    return {name: value for name, value in metrics.items() if value != 'X'}


def parse(text: str) -> Vector:
    """Read a vector string, or say exactly what is wrong with it."""
    text = text.strip()
    prefix, _, rest = text.partition('/')
    version = prefix.removeprefix('CVSS:')
    if prefix not in (f'CVSS:{V4}', f'CVSS:{V31}'):
        raise reject_version(text)
    metrics = read_metrics(version, rest.split('/'))
    missing = [name for name in BASE[version] if name not in metrics]
    if missing:
        msg = f'missing base metric: {", ".join(missing)}'
        raise VectorError(msg)
    vector = Vector(version, without_defaults(metrics))
    in_order = [name for name in METRICS[version] if name in metrics]
    if version == V4 and list(metrics) != in_order:
        fixed = vector.text()
        msg = f'metrics are out of order, which 4.0 forbids. Use: {fixed}'
        raise VectorError(msg)
    return vector


def change(vector: Vector, text: str) -> Vector:
    """Apply one or more changes, such as `PR:N` or `PR:N,UI:N`."""
    changes = read_metrics(vector.version, text.split(','))
    unset = [
        name
        for name, value in changes.items()
        if value == 'X' and name in vector.metrics
    ]
    kept = {k: v for k, v in vector.metrics.items() if k not in unset}
    return Vector(vector.version, kept | without_defaults(changes))


def flips(vector: Vector) -> Iterator[tuple[str, Score]]:
    """Each single base answer that would move the severity band."""
    now = score(vector).band
    for name, values in BASE[vector.version].items():
        for value in values:
            if value == vector.metrics[name]:
                continue
            text = f'{name}:{value}'
            result = score(change(vector, text))
            if result.band != now:
                yield text, result


def score(vector: Vector) -> Score:
    """Score everything the vector sets, and label it to match."""
    if vector.version == V4:
        value = v4_score(vector.metrics)
        label = (
            'CVSS-B'
            + 'T' * vector.uses(THREAT)
            + 'E' * vector.uses(ENVIRONMENTAL)
        )
        return Score(label, value, band(value))
    base, temporal, environmental = v31_scores(vector)
    if vector.uses(ENVIRONMENTAL):
        return Score('Environmental', environmental, band(environmental))
    if vector.uses(THREAT):
        return Score('Temporal', temporal, band(temporal))
    return Score('Base', base, band(base))


def base_only(vector: Vector) -> Vector:
    """Drop everything but the base metrics."""
    names = BASE[vector.version]
    return Vector(vector.version, {n: vector.metrics[n] for n in names})


# --- v3.1, https://www.first.org/cvss/v3.1/specification-document section 7

V31_WEIGHTS = {
    'AV': {'N': 0.85, 'A': 0.62, 'L': 0.55, 'P': 0.2},
    'AC': {'L': 0.77, 'H': 0.44},
    'UI': {'N': 0.85, 'R': 0.62},
    'E': {'X': 1, 'H': 1, 'F': 0.97, 'P': 0.94, 'U': 0.91},
    'RL': {'X': 1, 'U': 1, 'W': 0.97, 'T': 0.96, 'O': 0.95},
    'RC': {'X': 1, 'C': 1, 'R': 0.96, 'U': 0.92},
}
V31_PRIVILEGES = {
    'U': {'N': 0.85, 'L': 0.62, 'H': 0.27},
    'C': {'N': 0.85, 'L': 0.68, 'H': 0.5},
}
V31_IMPACT = {'H': 0.56, 'L': 0.22, 'N': 0.0}
V31_REQUIREMENT = {'X': 1, 'H': 1.5, 'M': 1, 'L': 0.5}


def round_up(value: float) -> float:
    """Round up to one decimal, in integers as Appendix A advises."""
    scaled = math.floor(value * 100_000 + 0.5)
    if scaled % 10_000 == 0:
        return scaled / 100_000
    return (scaled // 10_000 + 1) / 10


def v31_exploitability(metrics: dict[str, str]) -> float:
    """Exploitability sub-score from (modified) base values."""
    return (
        8.22
        * V31_WEIGHTS['AV'][metrics['AV']]
        * V31_WEIGHTS['AC'][metrics['AC']]
        * V31_PRIVILEGES[metrics['S']][metrics['PR']]
        * V31_WEIGHTS['UI'][metrics['UI']]
    )


def v31_combine(impact: float, exploitability: float, scope: str) -> float:
    """Add the two sub-scores; no impact means no score."""
    if impact <= 0:
        return 0.0
    factor = 1.08 if scope == 'C' else 1
    return round_up(min(factor * (impact + exploitability), 10))


def v31_scores(vector: Vector) -> tuple[float, float, float]:
    """Base, Temporal and Environmental scores."""
    metrics = vector.metrics
    unmet = math.prod(1 - V31_IMPACT[metrics[name]] for name in 'CIA')
    iss = 1 - unmet
    impact = (
        7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15
        if metrics['S'] == 'C'
        else 6.42 * iss
    )
    base = v31_combine(impact, v31_exploitability(metrics), metrics['S'])
    threat = (
        V31_WEIGHTS['E'][metrics.get('E', 'X')]
        * V31_WEIGHTS['RL'][metrics.get('RL', 'X')]
        * V31_WEIGHTS['RC'][metrics.get('RC', 'X')]
    )

    modified = {n: metrics.get(f'M{n}', metrics[n]) for n in BASE[V31]}
    unmet = math.prod(
        1
        - V31_IMPACT[modified[name]]
        * V31_REQUIREMENT[metrics.get(f'{name}R', 'X')]
        for name in 'CIA'
    )
    miss = min(1 - unmet, 0.915)
    impact = (
        7.52 * (miss - 0.029) - 3.25 * (miss * 0.9731 - 0.02) ** 13
        if modified['S'] == 'C'
        else 6.42 * miss
    )
    environmental = v31_combine(
        impact,
        v31_exploitability(modified),
        modified['S'],
    )
    return base, round_up(base * threat), round_up(environmental * threat)


# --- v4.0, https://www.first.org/cvss/v4.0/specification-document section 8

# Severity steps below the worst value. SC has no Safety value, so its worst
# (H) sits one step down, level with SI:H and SA:H.
V4_LEVELS = {
    'AV': {'N': 0.0, 'A': 0.1, 'L': 0.2, 'P': 0.3},
    'PR': {'N': 0.0, 'L': 0.1, 'H': 0.2},
    'UI': {'N': 0.0, 'P': 0.1, 'A': 0.2},
    'AC': {'L': 0.0, 'H': 0.1},
    'AT': {'N': 0.0, 'P': 0.1},
    'VC': {'H': 0.0, 'L': 0.1, 'N': 0.2},
    'VI': {'H': 0.0, 'L': 0.1, 'N': 0.2},
    'VA': {'H': 0.0, 'L': 0.1, 'N': 0.2},
    'SC': {'H': 0.1, 'L': 0.2, 'N': 0.3},
    'SI': {'S': 0.0, 'H': 0.1, 'L': 0.2, 'N': 0.3},
    'SA': {'S': 0.0, 'H': 0.1, 'L': 0.2, 'N': 0.3},
    'CR': {'H': 0.0, 'M': 0.1, 'L': 0.2},
    'IR': {'H': 0.0, 'M': 0.1, 'L': 0.2},
    'AR': {'H': 0.0, 'M': 0.1, 'L': 0.2},
}
EQ1 = ('AV', 'PR', 'UI')
EQ2 = ('AC', 'AT')
EQ36 = ('VC', 'VI', 'VA', 'CR', 'IR', 'AR')
EQ4 = ('SC', 'SI', 'SA')

# Highest severity vectors of each level (Tables 24-30), values in the order
# of the metric names above.
EQ1_WORST = {0: ('NNN',), 1: ('ANN', 'NLN', 'NNP'), 2: ('PNN', 'ALP')}
EQ2_WORST = {0: ('LN',), 1: ('HN', 'LP')}
EQ36_WORST = {
    (0, 0): ('HHHHHH',),
    (0, 1): ('HHLMMH', 'HHHMMM'),
    (1, 0): ('LHHHHH', 'HLHHHH'),
    (1, 1): ('LHLHMH', 'LHHHMM', 'HLHMHM', 'HLLMHH', 'LLHHHM'),
    (2, 1): ('LLLHHH',),
}
EQ4_WORST = {0: ('HSS',), 1: ('HHH',), 2: ('LLL',)}

# How many severity steps each level spans, plus one.
EQ1_DEPTH = {0: 1, 1: 4, 2: 5}
EQ2_DEPTH = {0: 1, 1: 2}
EQ36_DEPTH = {(0, 0): 7, (0, 1): 6, (1, 0): 8, (1, 1): 8, (2, 1): 10}
EQ4_DEPTH = {0: 6, 1: 5, 2: 4}


def v4_effective(metrics: dict[str, str]) -> dict[str, str]:
    """Values the score uses: worst-case defaults, then overrides."""
    values = {n: metrics.get(f'M{n}', metrics[n]) for n in BASE[V4]}
    values['E'] = metrics.get('E', 'A')
    values |= {name: metrics.get(name, 'H') for name in REQUIREMENTS}
    return values


def v4_levels(v: dict[str, str]) -> tuple[int, int, int, int, int, int]:
    """Find the MacroVector: one level for each of EQ1 to EQ6."""
    open_doors = [v['AV'] == 'N', v['PR'] == 'N', v['UI'] == 'N']
    if all(open_doors):
        eq1 = 0
    elif any(open_doors) and v['AV'] != 'P':
        eq1 = 1
    else:
        eq1 = 2
    eq2 = 0 if v['AC'] == 'L' and v['AT'] == 'N' else 1
    if v['VC'] == 'H' and v['VI'] == 'H':
        eq3 = 0
    else:
        eq3 = 1 if 'H' in (v['VC'], v['VI'], v['VA']) else 2
    if 'S' in (v['SI'], v['SA']):
        eq4 = 0
    else:
        eq4 = 1 if 'H' in (v['SC'], v['SI'], v['SA']) else 2
    eq5 = 'APU'.index(v['E'])
    needed = any(v[f'{n}R'] == 'H' and v[f'V{n}'] == 'H' for n in 'CIA')
    return eq1, eq2, eq3, eq4, eq5, 0 if needed else 1


def add(numbers: Iterable[float]) -> float:
    """Add left to right, as FIRST's JavaScript does.

    Python's own sum() corrects float error from 3.12 on, which moves a few
    scores that sit on a rounding edge by 0.1.
    """
    return reduce(operator.add, numbers, 0.0)


def distances(
    values: dict[str, str],
    names: tuple[str, ...],
    worst: str,
) -> list[float]:
    """Severity steps from a highest severity vector, metric by metric."""
    return [
        V4_LEVELS[name][values[name]] - V4_LEVELS[name][top]
        for name, top in zip(names, worst, strict=True)
    ]


def v4_steps_down(
    values: dict[str, str],
    levels: tuple[int, int, int, int, int, int],
) -> tuple[float, ...]:
    """Distance below the first highest vector that is no milder."""
    eq1, eq2, eq3, eq4, _, eq6 = levels
    names = (EQ1, EQ2, EQ36, EQ4)
    for worst in product(
        EQ1_WORST[eq1],
        EQ2_WORST[eq2],
        EQ36_WORST[eq3, eq6],
        EQ4_WORST[eq4],
    ):
        steps = [
            distances(values, group, top)
            for group, top in zip(names, worst, strict=True)
        ]
        if all(step >= 0 for group in steps for step in group):
            return tuple(add(group) for group in steps)
    msg = f'no highest severity vector for {values}'
    raise AssertionError(msg)


def v4_score(metrics: dict[str, str]) -> float:
    """Score by MacroVector, then interpolate towards the next ones."""
    values = v4_effective(metrics)
    if all(values[name] == 'N' for name in ('VC', 'VI', 'VA', *EQ4)):
        return 0.0
    levels = v4_levels(values)
    eq1, eq2, eq3, eq4, eq5, eq6 = levels
    top = MACRO_SCORES[''.join(map(str, levels))]

    def lower(*level: int) -> float | None:
        return MACRO_SCORES.get(''.join(map(str, level)))

    # EQ3 and EQ6 move together; from 00 there are two ways down.
    joint = {
        (0, 0): [(0, 1), (1, 0)],
        (0, 1): [(1, 1)],
        (1, 0): [(1, 1)],
        (1, 1): [(2, 1)],
        (2, 1): [],
    }[eq3, eq6]
    joint_scores = [
        found
        for three, six in joint
        if (found := lower(eq1, eq2, three, eq4, eq5, six)) is not None
    ]
    steps = v4_steps_down(values, levels)
    # EQ5 has one metric, so nothing sits between its levels: distance 0.
    paths = (
        (lower(eq1 + 1, eq2, eq3, eq4, eq5, eq6), steps[0], EQ1_DEPTH[eq1]),
        (lower(eq1, eq2 + 1, eq3, eq4, eq5, eq6), steps[1], EQ2_DEPTH[eq2]),
        (max(joint_scores, default=None), steps[2], EQ36_DEPTH[eq3, eq6]),
        (lower(eq1, eq2, eq3, eq4 + 1, eq5, eq6), steps[3], EQ4_DEPTH[eq4]),
        (lower(eq1, eq2, eq3, eq4, eq5 + 1, eq6), 0.0, 1),
    )
    drops = [
        (top - below) * (step / (depth * 0.1))
        for below, step, depth in paths
        if below is not None
    ]
    mean = add(drops) / len(drops) if drops else 0.0
    value = min(max(top - mean, 0.0), 10.0)
    return math.floor(value * 10 + 0.5) / 10
