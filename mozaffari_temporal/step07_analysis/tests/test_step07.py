"""Step 07 tests: outputs present, H1 verdicts as computed, reproduction table covers the Employee rows, determinism of repro07."""
import csv, hashlib, json, subprocess, sys
from pathlib import Path
S7 = Path(__file__).resolve().parents[1]; OUT = S7 / 'out'


def test_t01_outputs():
    for n in ('MIX_METRIC.csv', 'H1_COMPARISONS.csv', 'REGRET.csv', 'AA_FLOOR.csv', 'PER_OPERATION.csv', 'STORAGE_FORM_B.csv', 'VERSION_CONTROL_A_vs_B.csv',
              'MZF_PROTOCOL_TOTALS.csv', 'MZF_PROTOCOL_PER_OP.csv', 'reported_vs_reproduced.csv', 'ROBUSTNESS_MATRIX.csv', 'PARETO.csv', 'MECHANISMS.csv',
              'MZF_DEF5_COST.json', 'ANALYSIS07.json', 'ROBUSTNESS_CLAIMS.json'):
        assert (OUT / n).exists() and (OUT / n).stat().st_size > 0, n


def test_t02_h1_all_mixes_evaluated():
    allr = [r for r in csv.DictReader((OUT / 'H1_COMPARISONS.csv').open()) if r['a_role'] == 'h1' and r['b_role'] == 'MZF' and r['block'] in ('A_SF1', 'B_SF1')]
    rows = [r for r in allr if r.get('metric', 'M') == 'M']
    assert len(rows) == 10 and all(r['verdict_H1'] in ('COMPETITIVE', 'NOT_COMPETITIVE', 'IDENTICAL_SCHEMA') for r in rows)
    # review sensitivity: M without Q1 for every mix with Q1 weight > 0 (W1-W4), both arms; H1 and A/B/E verdicts on every row
    semq1 = [r for r in allr if r.get('metric') == 'M_sem_Q1']
    assert len(semq1) == 8 and all(r['verdict_ABE'] in ('A_FASTER', 'B_FASTER', 'TIE') for r in allr)


def test_t03_reproduction_covers_employee_rows():
    rep = [r for r in csv.DictReader((S7.parent / 'source/reported/reported_results.csv').open()) if r['dataset'] == 'Employee']
    out = list(csv.DictReader((OUT / 'reported_vs_reproduced.csv').open()))
    assert len(out) == len(rep) and all(r['verdict'] for r in out)


def test_t04_repro_deterministic():
    h = hashlib.sha256((OUT / 'reported_vs_reproduced.csv').read_bytes()).hexdigest()
    subprocess.run([sys.executable, str(S7 / 'repro07.py')], check=True, capture_output=True)
    assert hashlib.sha256((OUT / 'reported_vs_reproduced.csv').read_bytes()).hexdigest() == h


def test_t05_cost_model_choice_is_cost_minimum():
    c = json.loads((OUT / 'MZF_DEF5_COST.json').read_text()); sp = json.loads((S7.parent / 'step05_mozaffari_space/MZF_SPACE.json').read_text())
    for w, cid in sp['MZF'].items():
        assert c[w][cid] == min(c[w][k] for k in sp['configurations'])
