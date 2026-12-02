"""Step 06 tests: raw integrity, preregistration precedes every raw file, oracle correctness, completeness, cleanup log scope."""
import csv, gzip, hashlib, json
from pathlib import Path
S6 = Path(__file__).resolve().parents[1]
DONE = ['A_SF1', 'C6R_SF1', 'R_SF1', 'B_SF1', 'ROB_SF1']


def test_t01_raw_hashes_match():
    for b in DONE + ['R_SF1_attempt1_CLIENT_DEFECT']:
        for rel, h in json.loads((S6 / b / 'RAW_SHA256.json').read_text()).items():
            assert hashlib.sha256((S6 / b / rel).read_bytes()).hexdigest() == h, (b, rel)


def test_t02_preregistration_precedes_raw():
    pr = (S6.parent / 'step05_mozaffari_space/PREREGISTRATION_MZF.json').stat().st_mtime
    assert all(p.stat().st_mtime > pr for p in S6.rglob('*.jsonl.gz'))


def test_t03_oracle_and_status():
    for b in DONE:
        st = json.loads((S6 / b / 'STATUS.json').read_text())
        assert st['status'] == 'COMPLETED' and not st['oracle_divergent_deployments']
        c = json.loads((S6 / b / 'CORRECTNESS.json').read_text())
        assert sum(v['bad'] for v in c.values()) == 0 and sum(v['errors'] for v in c.values()) == 0


def test_t04_completeness_and_corrections():
    rows = {r['block']: r['status'] for r in csv.DictReader((S6 / 'CAMPAIGN_COMPLETENESS.csv').open())}
    assert all(rows[b] == 'COMPLETED' for b in DONE)
    for b in ('A_SF2_H', 'A_SF4_H', 'A_SF6_H', 'A_SF8_H', 'A_SF10_H', 'A_SF10_V'):
        assert json.loads((S6 / b / 'STATUS_CORRECTION.json').read_text())['corrected_status'] == rows[b]


def test_t05_cleanup_only_campaign_resources():
    for e in json.loads((S6 / 'manifests/CLEANUP_LOG.json').read_text()):
        assert e['removed'].startswith('keyspace mzf_') and 'this campaign' in e['created_by']
