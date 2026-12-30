#!/usr/bin/env python3
"""Score CVSS v4.0 and v3.1 vectors, and look up a public CVE.

Scoring works offline and sends nothing. `--cve` sends the CVE id, and only
that, to cve.org, NVD and FIRST; CISA's KEV list is downloaded whole.
"""

from __future__ import annotations

import argparse
import http.client
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple

import cvss_math

if TYPE_CHECKING:
    from collections.abc import Callable

EXIT_BAD_USE = 2
EXIT_INCOMPLETE = 3

CVE_ID = re.compile(r'CVE-\d{4}-\d{4,19}', re.IGNORECASE)
CVE_URL = 'https://cveawg.mitre.org/api/cve/'
NVD_URL = 'https://services.nvd.nist.gov/rest/json/cves/2.0?cveId='
EPSS_URL = 'https://api.first.org/data/v1/epss?cve='
KEV_URL = (
    'https://www.cisa.gov/sites/default/files/feeds/'
    'known_exploited_vulnerabilities.json'
)
CALCULATOR = 'https://www.first.org/cvss/calculator/'
TIMEOUT_SECONDS = 30
NOT_FOUND = 404
MAX_FIELD = 300

EPILOG = """\
examples:
  cvss-score CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N
  cvss-score VECTOR --try PR:N --try AV:A,UI:P
  cvss-score VECTOR --flips
  cvss-score --cve CVE-2021-44228

exit: 0 done; 2 bad vector or bad use; 3 a lookup source did not answer
"""


def version() -> str:
    """This checkout's plugin version, or `unknown` outside one."""
    root = Path(__file__).resolve().parents[3]
    try:
        manifest = (root / '.claude-plugin' / 'plugin.json').read_text()
        return str(json.loads(manifest)['version'])
    except (OSError, ValueError, KeyError):
        return 'unknown'


def build_parser() -> argparse.ArgumentParser:
    """Command line for both modes."""
    parser = argparse.ArgumentParser(
        prog='cvss-score',
        description=__doc__,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        '-V',
        '--version',
        action='version',
        version=f'cvss-score {version()}',
    )
    parser.add_argument(
        'vectors',
        metavar='VECTOR',
        nargs='*',
        help='CVSS:4.0/... or CVSS:3.1/...',
    )
    parser.add_argument(
        '--try',
        dest='tries',
        metavar='CHANGE',
        action='append',
        default=[],
        help='also score with other answers, such as PR:N or PR:N,UI:N',
    )
    parser.add_argument(
        '--flips',
        action='store_true',
        help='list each single base answer that would change the band',
    )
    parser.add_argument(
        '--link',
        action='store_true',
        help="add a link to FIRST's calculator (public holes only)",
    )
    parser.add_argument(
        '--cve',
        metavar='ID',
        help='published scores, EPSS and KEV for a public CVE',
    )
    parser.add_argument('--json', action='store_true', help='JSON output')
    return parser


# --- scoring


def show(result: cvss_math.Score) -> str:
    """One score, always with its label."""
    return f'{result.label} {result.score} {result.band}'


def score_lines(vector: cvss_math.Vector) -> list[str]:
    """Every score the vector has: one in v4.0, up to three in v3.1."""
    result = cvss_math.score(vector)
    if vector.version == cvss_math.V4 or result.label == 'Base':
        return [show(result)]
    base, temporal, _ = cvss_math.v31_scores(vector)
    lines = [f'Base {base} {cvss_math.band(base)}']
    if vector.uses(cvss_math.THREAT):
        lines.append(f'Temporal {temporal} {cvss_math.band(temporal)}')
    if vector.uses(cvss_math.ENVIRONMENTAL):
        lines.append(show(result))
    return lines


def score_report(
    vector: cvss_math.Vector,
    args: argparse.Namespace,
) -> dict[str, Any]:
    """Everything asked for about one vector."""
    result = cvss_math.score(vector)
    changes = [
        (text, cvss_math.score(cvss_math.change(vector, text)))
        for text in args.tries
    ]
    if args.flips:
        changes += cvss_math.flips(vector)
    report = {
        'vector': vector.text(),
        **result._asdict(),
        'no_impact': cvss_math.score(cvss_math.base_only(vector)).score == 0,
        'lines': score_lines(vector),
        'try': [
            {
                'change': text,
                **other._asdict(),
                'band_changes': other.band != result.band,
            }
            for text, other in changes
        ],
    }
    if args.link:
        report['link'] = f'{CALCULATOR}{vector.version}#{vector.text()}'
    return report


def print_score(report: dict[str, Any], *, flips: bool) -> None:
    """Print one vector's report for a person."""
    print(report['vector'])
    for line in report['lines']:
        print(f'  {line}')
    if report['no_impact']:
        print(
            '  0.0 means no security impact: a bug, or a missing safeguard, '
            'not a scorable hole.',
        )
    for item in report['try']:
        note = 'BAND CHANGES' if item['band_changes'] else 'same band'
        print(
            f'  with {item["change"]}: {item["label"]} {item["score"]} '
            f'{item["band"]} ({note})',
        )
    if flips and not any(item['band_changes'] for item in report['try']):
        print('  no single base answer changes the band')
    if 'link' in report:
        print(f'  {report["link"]}')


# --- lookup


class Published(NamedTuple):
    """One score somebody published for a CVE."""

    source: str
    vector: str
    score: float
    recomputed: float | None


def fetch(url: str) -> Any:  # noqa: ANN401  (JSON from outside)
    """GET one of the fixed https URLs above as JSON."""
    request = urllib.request.Request(  # noqa: S310
        url,
        headers={'User-Agent': 'cvss-score'},
    )
    with urllib.request.urlopen(  # noqa: S310
        request,
        timeout=TIMEOUT_SECONDS,
    ) as response:
        return json.load(response)


def clean(text: object) -> str:
    """Make outside text safe to print: one line, no control characters."""
    kept = ''.join(c if c.isprintable() else ' ' for c in str(text))
    return kept[:MAX_FIELD]


def published(source: str, data: dict[str, Any]) -> Published:
    """Read one published score and work it out again from its vector."""
    vector = str(data['vectorString'])
    stated = float(data['baseScore'])
    try:
        parsed = cvss_math.parse(vector)
    except cvss_math.VectorError:
        recomputed = None
    else:
        # Some sources put Threat metrics in the vector, and some of those
        # still state the Base score. Either is a correct number.
        full = cvss_math.score(parsed).score
        base = cvss_math.score(cvss_math.base_only(parsed)).score
        recomputed = base if stated == base else full
    return Published(clean(source), clean(vector), stated, recomputed)


def read_cve(cve: str) -> tuple[list[Published], list[str]]:
    """Scores in the CVE record: the vendor's (CNA) and CISA's (ADP)."""
    try:
        record = fetch(CVE_URL + cve)
    except urllib.error.HTTPError as error:
        if error.code != NOT_FOUND:
            raise
        return [], ['CVE record: none with this id']
    if record['cveMetadata']['state'] != 'PUBLISHED':
        state = clean(record['cveMetadata']['state'])
        return [], [f'CVE record: {state}. Do not score it as a hole.']
    containers = record['containers']
    sources = [('CNA', containers['cna'])]
    sources += [('ADP', extra) for extra in containers.get('adp', [])]
    found = [
        published(f'{part["providerMetadata"]["shortName"]} ({kind})', data)
        for kind, part in sources
        for metric in part.get('metrics', [])
        for name, data in metric.items()
        if name.startswith('cvssV')
    ]
    notes = [] if found else ['CVE record: no CVSS score in it']
    return found, notes


def read_nvd(cve: str) -> tuple[list[Published], list[str]]:
    """NVD's own scores; the ones it copies are read at the source."""
    records = fetch(NVD_URL + cve)['vulnerabilities']
    if not records:
        return [], ['NVD: no record']
    record = records[0]['cve']
    found = [
        published('NVD', metric['cvssData'])
        for name, metrics in record.get('metrics', {}).items()
        if name.startswith('cvssMetric')
        for metric in metrics
        if metric['source'] == 'nvd@nist.gov'
    ]
    status = clean(record.get('vulnStatus', 'unknown'))
    notes = [] if found else [f'NVD: no score of its own (status: {status})']
    return found, notes


def read_epss(cve: str) -> tuple[list[Published], list[str]]:
    """EPSS: the chance of exploitation activity in the next 30 days."""
    rows = fetch(EPSS_URL + cve)['data']
    if not rows:
        return [], ['EPSS: no score for this CVE']
    row = rows[0]
    chance = float(row['epss'])
    percentile = float(row['percentile']) * 100
    line = (
        f'EPSS: {chance:g} ({chance:.1%}) chance of exploitation in the next '
        f'30 days, percentile {percentile:.1f} ({clean(row["date"])})'
    )
    return [], [line]


def read_kev(cve: str) -> tuple[list[Published], list[str]]:
    """CISA's list of holes known to be exploited."""
    catalog = fetch(KEV_URL)
    for row in catalog['vulnerabilities']:
        if row['cveID'] == cve:
            used = clean(row.get('knownRansomwareCampaignUse', 'Unknown'))
            added = clean(row['dateAdded'])
            return [], [f'KEV: listed since {added}, ransomware use: {used}']
    return [], [
        f'KEV: not listed (catalog {clean(catalog["catalogVersion"])})',
    ]


SOURCES: tuple[
    tuple[str, Callable[[str], tuple[list[Published], list[str]]]],
    ...,
] = (
    ('CVE record', read_cve),
    ('NVD', read_nvd),
    ('EPSS', read_epss),
    ('KEV', read_kev),
)


def look_up(cve: str) -> dict[str, Any]:
    """Ask every source; one that fails is named, never guessed."""
    scores: list[Published] = []
    notes: list[str] = []
    failed: list[str] = []
    for name, read in SOURCES:
        try:
            found, said = read(cve)
        except (OSError, http.client.HTTPException) as error:
            reason = clean(getattr(error, 'reason', error))
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            reason = 'unexpected answer'
        else:
            scores += found
            notes += said
            continue
        failed.append(name)
        notes.append(f'{name}: NOT LOOKED UP ({reason})')
    return {
        'cve': cve,
        'scores': [score._asdict() for score in scores],
        'differences': differences(scores),
        'notes': notes,
        'not_looked_up': failed,
    }


def differences(scores: list[Published]) -> list[str]:
    """Metrics on which two sources using the same version disagree."""
    lines = []
    for number in (cvss_math.V4, cvss_math.V31):
        parsed = [
            (score.source, cvss_math.parse(score.vector).metrics)
            for score in scores
            if score.recomputed is not None
            and score.vector.startswith(f'CVSS:{number}/')
        ]
        for name in cvss_math.BASE[number]:
            answers = [(source, m[name]) for source, m in parsed]
            if len({value for _, value in answers}) > 1:
                told = ', '.join(f'{who} {value}' for who, value in answers)
                lines.append(f'v{number} {name}: {told}')
    return lines


def show_published(item: dict[str, Any]) -> str:
    """One published score, checked against its own vector."""
    source, vector, stated = item['source'], item['vector'], item['score']
    if item['recomputed'] is None:
        return f'{source}: {stated} published, not checked  {vector}'
    if item['recomputed'] != stated:
        return (
            f'{source}: {stated} published, but its vector gives '
            f'{item["recomputed"]}  {vector}'
        )
    return f'{source}: {stated} {cvss_math.band(stated)}  {vector}'


def print_lookup(report: dict[str, Any]) -> None:
    """Print a CVE lookup for a person."""
    print(report['cve'])
    for item in report['scores']:
        print(f'  {show_published(item)}')
    for line in report['differences']:
        print(f'  differ on {line}')
    for line in report['notes']:
        print(f'  {line}')


# --- entry


def usage_problem(args: argparse.Namespace) -> str | None:
    """What is wrong with this mix of arguments, if anything."""
    if args.cve is None:
        return None if args.vectors else 'give a vector, or --cve ID'
    if args.vectors or args.tries or args.flips or args.link:
        return '--cve goes alone (or with --json)'
    if not CVE_ID.fullmatch(args.cve):
        return '--cve takes a public CVE id, such as CVE-2021-44228'
    return None


def main(argv: list[str]) -> int:
    """Run one of the two modes and return the exit code."""
    parser = build_parser()
    if not argv:
        parser.print_help(sys.stderr)
        return EXIT_BAD_USE
    args = parser.parse_args(argv)
    problem = usage_problem(args)
    if problem is not None:
        print(f'cvss-score: {problem}', file=sys.stderr)
        return EXIT_BAD_USE

    if args.cve:
        found = look_up(args.cve.upper())
        if args.json:
            print(json.dumps(found, indent=2))
        else:
            print_lookup(found)
        return EXIT_INCOMPLETE if found['not_looked_up'] else 0

    try:
        reports = [
            score_report(cvss_math.parse(text), args) for text in args.vectors
        ]
    except cvss_math.VectorError as error:
        print(f'cvss-score: {error}', file=sys.stderr)
        return EXIT_BAD_USE
    if args.json:
        print(json.dumps(reports, indent=2))
        return 0
    for report in reports:
        print_score(report, flips=args.flips)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
