"""Review item 6 tests: intermittent DDL keys, per-SF choices recorded, SF1 Stage 7/8 rerun equals the frozen choice, scale block integrity."""
import csv, hashlib, json
from pathlib import Path
S9 = Path(__file__).resolve().parents[1]


def test_t01_intermittent_copy_tables_keyed_by_start_time():
    sp = json.loads((S9 / 'MZF_INTERMITTENT_SPACE.json').read_text())
    assert len(sp['configurations']) == 16
    for t, k in sp['copy_table_keys']['DDDD'].items():
        assert any('StartTime' in c for c in k), t


def test_t02_choices_by_scale_recorded():
    rows = list(csv.DictReader((S9 / 'MZF_CHOICES_BY_SCALE.csv').open()))
    assert len(rows) == 3 * 5 * 2
    sl = json.loads((S9 / 'SL_CHOICES_BY_SCALE.json').read_text())
    assert all(not v['h1_changes_vs_frozen'] for v in sl['SF1'].values())          # sanity: SF1 rerun = frozen selection


def test_t03_scale_blocks_integrity():
    for b in ('A_SF2_H', 'A_SF4_H'):
        p = S9 / b / 'STATUS.json'
        if not p.exists():
            continue
        for rel, h in json.loads((S9 / b / 'RAW_SHA256.json').read_text()).items():
            assert hashlib.sha256((S9 / b / rel).read_bytes()).hexdigest() == h
        c = json.loads((S9 / b / 'CORRECTNESS.json').read_text())
        assert sum(v['bad'] for v in c.values()) == 0
