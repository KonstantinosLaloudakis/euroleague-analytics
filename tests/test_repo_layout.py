"""The root holds the live scripts and their inputs; round outputs go to outputs/rounds/."""
import os
import re
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT)

import round_files  # noqa: E402

# a round output named without round_path / round_out would be looked for in the root
OUTPUTS = ('adjusted_ratings', 'elo_ratings', 'gci_ratings', 'rapm_ratings', 'tpm_ratings', 'wir_ratings', 'wpa_ratings',
           'monte_carlo_results', 'oracle_accuracy', 'oracle_backtest_predictions', 'oracle_forecast_round_',
           'player_forecast_round_', 'mvp_rankings_')
DIRECT = re.compile(r"""(?:open\(|exists\(|read_json\(|to_json\(|load_json\(|= )f?['"](?:%s)[^'"]*\.(?:json|png)['"]""" % '|'.join(OUTPUTS))


def _root_files():
    names = subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8',
                           check=True).stdout.splitlines()
    return [n for n in names if '/' not in n]


def test_no_charts_or_round_outputs_in_the_root():
    bad = [n for n in _root_files() if n.endswith(('.png', '.gif', '.html')) or re.search(r'_R\d+\.', n)]
    assert not bad, f'move to outputs/rounds/ or legacy/: {bad}'


def test_sources_are_stored_once():
    """Shots in data/, play-by-play in data_cache/; both were once kept twice, and the copies drifted apart."""
    assert not [n for n in _root_files() if n.endswith('.csv')]
    names = subprocess.run(['git', 'ls-files', 'data'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    assert names and all(re.fullmatch(r'data/shot_data_(\d{4})_\1\.csv', n) for n in names)


def test_scripts_take_round_outputs_from_round_files():
    bad = []
    for name in _root_files():
        path = os.path.join(ROOT, name)
        if name.endswith('.py') and os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                bad += [f'{name}:{i}: {line.strip()}' for i, line in enumerate(f, 1) if DIRECT.search(line)]
    assert not bad, 'use round_path / round_out:\n' + '\n'.join(bad)


def test_nothing_live_uses_legacy():
    bad = []
    for name in _root_files():
        path = os.path.join(ROOT, name)
        if name.endswith('.py') and os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                if re.search(r"['\"]legacy[/'\"]", f.read()):
                    bad.append(name)
    assert not bad


def test_round_out_makes_the_folder_and_round_path_does_not(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = round_files.round_path('elo_ratings_R1.json')
    assert not os.path.exists(os.path.dirname(path))
    assert round_files.round_out('elo_ratings_R1.json') == path
    assert os.path.isdir(os.path.dirname(path))


def test_the_refresh_workflow_commits_the_round_outputs():
    with open(os.path.join(ROOT, '.github', 'workflows', 'refresh_data.yml'), encoding='utf-8') as f:
        adds = [line for line in f if 'git add' in line]
    assert any(' outputs/' in line for line in adds)
    assert not any('*.png' in line for line in adds)
