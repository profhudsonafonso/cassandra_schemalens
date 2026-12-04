"""Step 05 tests: 16 configurations from their code, MZF choices, equivalence, measured set and the preregistration."""
import csv, hashlib, json
from pathlib import Path
S5 = Path(__file__).resolve().parents[1]
J = lambda n: json.loads((S5 / n).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


def test_t01_sixteen_configurations_and_paper_choices():
    sp = J('MZF_SPACE.json')
    assert len(sp['configurations']) == 16 and sp['REF'] == 'RRRR' and sp['DEN'] == 'DDDD'
    assert sp['MZF'] == {'W1': 'DDDD', 'W2': 'DDDR', 'W3': 'DDRR', 'W4': 'DRRR', 'W5': 'RRRR'}
    assert all(v for v in sp['paper_check'].values())
    assert all(v['structurally_identical'] for v in sp['MZF_DDL_identical_to_step00_cost_runs'].values())


def test_t02_equivalence_and_measured_set():
    rows = list(csv.DictReader((S5 / 'EQUIVALENCE.csv').open()))
    assert len(rows) == 6 * 16 and not [r for r in rows if r['lambda_equal'] == 'True']
    m = J('MEASURED_SET.json')
    assert len(m['mozaffari']) == 16 and len(m['schemalens']) == 6 and len(m['aa_copies']) == 8
    assert 'MZFSL_5deb421c87~DDRR' in m['access_pattern_equal_pairs']


def test_t03_preregistration_exclusive_and_hashed():
    p = J('PREREGISTRATION_MZF.json')
    assert p['status'] == 'PREREGISTERED_BEFORE_ANY_MEASUREMENT'
    assert p['measured_set_sha256'] == sha(S5 / 'MEASURED_SET.json') and p['equivalence_sha256'] == sha(S5 / 'EQUIVALENCE.csv')
    for c, v in p['measured_set']['mozaffari'].items():
        assert sha(S5 / 'configs' / c / 'generated.cql') == v['cql_sha256']
    s6 = S5.parent / 'step06_measurement'
    raw = [f.stat().st_mtime for f in s6.rglob('*.jsonl.gz')] if s6.exists() else []
    assert not raw or (S5 / 'PREREGISTRATION_MZF.json').stat().st_mtime < min(raw)
