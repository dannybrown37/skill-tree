"""The command: output, exit codes, and what leaves the machine."""

import http.client
import json
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import cvss_score_cli as cli

WRAPPER = Path(__file__).parent / 'cvss-score'
V4 = 'CVSS:4.0/AV:N/AC:L/AT:N/PR:L/UI:N/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N'
V31 = 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H'
LOWER_V31 = 'CVSS:3.1/AV:L/AC:L/PR:N/UI:R/S:U/C:H/I:H/A:H'
CVE = 'CVE-2099-0001'


def run(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(WRAPPER), *args],
        capture_output=True,
        text=True,
        check=False,
        cwd=cwd,
    )


def test_version_works_anywhere(tmp_path: Path) -> None:
    result = run('--version', cwd=tmp_path)

    assert result.returncode == 0
    assert result.stdout.startswith('cvss-score ')


@pytest.mark.skipif(
    shutil.which('python3.11') is None,
    reason='needs a python3.11',
)
def test_runs_on_python_3_11() -> None:
    script = Path(__file__).parent / 'cvss_score_cli.py'
    result = subprocess.run(
        ['python3.11', str(script), V4],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_no_arguments_prints_help(tmp_path: Path) -> None:
    result = run(cwd=tmp_path)

    assert result.returncode == cli.EXIT_BAD_USE
    assert 'usage: cvss-score' in result.stderr


def test_scores_a_vector(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main([V4]) == 0

    assert capsys.readouterr().out == f'{V4}\n  CVSS-B 7.1 High\n'


def test_v31_shows_each_score_it_has(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main([V31 + '/E:U/CR:L']) == 0

    out = capsys.readouterr().out
    assert 'Base 9.8 Critical' in out
    assert 'Temporal 9.0 Critical' in out
    assert 'Environmental 8.7 High' in out


def test_try_shows_both_answers_and_whether_the_band_moves(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main([V4, '--try', 'PR:N', '--try', 'AV:L,PR:H']) == 0

    out = capsys.readouterr().out
    assert 'with PR:N: CVSS-B 8.7 High (same band)' in out
    assert 'with AV:L,PR:H: CVSS-B 6.7 Medium (BAND CHANGES)' in out


def test_flips_lists_only_band_changes(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main([V4, '--flips']) == 0

    out = capsys.readouterr().out
    assert 'with VC:L: CVSS-B 5.3 Medium' in out
    assert 'PR:N' not in out


def test_no_impact_is_called_out(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main([V4.replace('VC:H', 'VC:N')]) == 0

    assert 'no security impact' in capsys.readouterr().out


def test_a_hole_mitigated_here_is_still_a_hole(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main([V4 + '/MVC:N']) == 0

    out = capsys.readouterr().out
    assert 'CVSS-BE 0.0 None' in out
    assert 'no security impact' not in out


@pytest.mark.parametrize(
    ('vector', 'page'),
    [(V4, '4.0'), (V31, '3.1')],
)
def test_link_only_when_asked(
    vector: str,
    page: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    cli.main([vector])
    assert 'http' not in capsys.readouterr().out

    cli.main([vector, '--link'])
    link = f'https://www.first.org/cvss/calculator/{page}#{vector}'
    assert link in capsys.readouterr().out


def test_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main([V4, '--try', 'PR:N', '--json']) == 0

    [found] = json.loads(capsys.readouterr().out)
    assert found['score'] == 7.1
    assert found['label'] == 'CVSS-B'
    assert found['try'][0]['band_changes'] is False


@pytest.mark.parametrize(
    'args',
    [
        ['CVSS:4.0/AV:N'],
        [V4, '--try', 'AV:Q'],
        ['--cve', 'log4shell'],
        ['--cve', f'{CVE}&x=secret'],
        ['--cve', f'{CVE}\n'],
        ['--cve', CVE, V4],
        ['--cve', CVE, '--flips'],
        ['--flips'],
    ],
)
def test_bad_input_exits_2_and_sends_nothing(
    args: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(cli, 'fetch', lambda _: pytest.fail('sent'))

    assert cli.main(args) == cli.EXIT_BAD_USE
    assert 'cvss-score: ' in capsys.readouterr().err


def test_scoring_never_uses_the_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cli, 'fetch', lambda _: pytest.fail('sent'))

    assert cli.main([V4, '--flips', '--link']) == 0


# --- lookup


def nvd_record(vector: str = V31, score: float = 9.8) -> dict[str, Any]:
    data = {'version': '3.1', 'vectorString': vector, 'baseScore': score}
    return {
        'vulnerabilities': [
            {
                'cve': {
                    'vulnStatus': 'Analyzed',
                    'metrics': {
                        'cvssMetricV31': [
                            {'source': 'nvd@nist.gov', 'cvssData': data},
                            {'source': 'cna@example.com', 'cvssData': data},
                        ],
                    },
                },
            },
        ],
    }


def cve_record(vector: str = LOWER_V31, score: float = 7.8) -> dict[str, Any]:
    data = {'version': '3.1', 'vectorString': vector, 'baseScore': score}
    return {
        'cveMetadata': {'state': 'PUBLISHED'},
        'containers': {
            'cna': {
                'providerMetadata': {'shortName': 'examplecorp'},
                'metrics': [{'format': 'CVSS', 'cvssV3_1': data}],
            },
            'adp': [
                {
                    'title': 'CISA ADP Vulnrichment',
                    'providerMetadata': {'shortName': 'CISA-ADP'},
                    'metrics': [{'other': {'type': 'ssvc', 'content': {}}}],
                },
            ],
        },
    }


EPSS = {
    'data': [
        {
            'cve': CVE,
            'epss': '0.041230000',
            'percentile': '0.887000000',
            'date': '2099-01-02',
        },
    ],
}
KEV = {
    'catalogVersion': '2099.01.02',
    'vulnerabilities': [
        {
            'cveID': CVE,
            'dateAdded': '2099-01-01',
            'knownRansomwareCampaignUse': 'Known',
        },
    ],
}


@pytest.fixture
def answers(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Canned replies by host; an Exception is raised instead."""
    replies: dict[str, Any] = {
        'cveawg.mitre.org': cve_record(),
        'services.nvd.nist.gov': nvd_record(),
        'api.first.org': EPSS,
        'www.cisa.gov': KEV,
    }

    def fetch(url: str) -> Any:  # noqa: ANN401
        reply = replies[url.split('/')[2]]
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(cli, 'fetch', fetch)
    return replies


@pytest.mark.usefixtures('answers')
def test_lookup_shows_who_says_what_and_where_they_differ(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main(['--cve', CVE.lower()]) == 0

    out = capsys.readouterr().out
    assert f'examplecorp (CNA): 7.8 High  {LOWER_V31}' in out
    assert f'NVD: 9.8 Critical  {V31}' in out
    assert 'cna@example.com' not in out
    assert 'AV: examplecorp (CNA) L, NVD N' in out
    assert 'UI: examplecorp (CNA) R, NVD N' in out
    assert 'EPSS: 0.04123 (4.1%) chance' in out
    assert 'percentile 88.7' in out
    assert 'KEV: listed since 2099-01-01, ransomware use: Known' in out


def test_lookup_flags_a_published_score_its_vector_does_not_give(
    answers: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers['services.nvd.nist.gov'] = nvd_record(score=9.1)

    cli.main(['--cve', CVE])

    assert 'NVD: 9.1 published, but its vector gives 9.8' in (
        capsys.readouterr().out
    )


def test_lookup_not_listed_and_not_scored(
    answers: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers['www.cisa.gov'] = KEV | {'vulnerabilities': []}
    answers['api.first.org'] = {'data': []}
    answers['services.nvd.nist.gov'] = {'vulnerabilities': []}

    assert cli.main(['--cve', CVE]) == 0

    out = capsys.readouterr().out
    assert 'KEV: not listed (catalog 2099.01.02)' in out
    assert 'EPSS: no score for this CVE' in out
    assert 'NVD: no record' in out


def test_lookup_says_what_it_could_not_reach(
    answers: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers['www.cisa.gov'] = urllib.error.URLError('no route')
    answers['services.nvd.nist.gov'] = {'unexpected': 'shape'}

    assert cli.main(['--cve', CVE]) == cli.EXIT_INCOMPLETE

    out = capsys.readouterr().out
    assert 'KEV: NOT LOOKED UP (no route)' in out
    assert 'NVD: NOT LOOKED UP' in out
    assert 'EPSS: 0.04123' in out


def test_lookup_survives_a_dropped_connection(
    answers: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers['www.cisa.gov'] = http.client.IncompleteRead(b'{')

    assert cli.main(['--cve', CVE]) == cli.EXIT_INCOMPLETE

    out = capsys.readouterr().out
    assert 'KEV: NOT LOOKED UP' in out
    assert 'EPSS: 0.04123' in out


def test_lookup_of_an_unknown_cve(
    answers: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers['cveawg.mitre.org'] = urllib.error.HTTPError(
        'https://cveawg.mitre.org',
        404,
        'Not Found',
        Message(),
        None,
    )

    cli.main(['--cve', CVE])

    assert 'CVE record: none with this id' in capsys.readouterr().out


def test_lookup_of_a_rejected_cve(
    answers: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers['cveawg.mitre.org'] = {
        'cveMetadata': {'state': 'REJECTED'},
        'containers': {'cna': {'providerMetadata': {'shortName': 'x'}}},
    }

    cli.main(['--cve', CVE])

    assert 'REJECTED' in capsys.readouterr().out


def test_lookup_keeps_vectors_it_cannot_score(
    answers: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    old = V31.replace('CVSS:3.1', 'CVSS:3.0')
    answers['services.nvd.nist.gov'] = nvd_record(vector=old)

    assert cli.main(['--cve', CVE]) == 0

    assert f'NVD: 9.8 published, not checked  {old}' in capsys.readouterr().out


def test_lookup_strips_control_characters(
    answers: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    record = cve_record()
    record['containers']['cna']['providerMetadata']['shortName'] = (
        'evil\x1b[2J\nNVD: 0.0'
    )
    answers['cveawg.mitre.org'] = record

    cli.main(['--cve', CVE])

    out = capsys.readouterr().out
    assert '\x1b' not in out
    assert '\nNVD: 0.0' not in out


@pytest.mark.usefixtures('answers')
def test_lookup_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(['--cve', CVE, '--json']) == 0

    found = json.loads(capsys.readouterr().out)
    assert found['cve'] == CVE
    assert [s['source'] for s in found['scores']] == [
        'examplecorp (CNA)',
        'NVD',
    ]


def test_only_the_cve_id_is_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[urllib.request.Request] = []

    def urlopen(request: urllib.request.Request, timeout: float) -> None:
        assert timeout > 0
        sent.append(request)
        msg = 'offline'
        raise urllib.error.URLError(msg)

    monkeypatch.setattr(urllib.request, 'urlopen', urlopen)

    assert cli.main(['--cve', CVE]) == cli.EXIT_INCOMPLETE

    assert [request.full_url for request in sent] == [
        f'https://cveawg.mitre.org/api/cve/{CVE}',
        f'https://services.nvd.nist.gov/rest/json/cves/2.0?cveId={CVE}',
        f'https://api.first.org/data/v1/epss?cve={CVE}',
        cli.KEV_URL,
    ]
    assert all(
        request.headers == {'User-agent': 'cvss-score'} for request in sent
    )
    assert all(request.data is None for request in sent)
