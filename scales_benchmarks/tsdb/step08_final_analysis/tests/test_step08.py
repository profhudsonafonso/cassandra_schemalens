"""Step 8 tests (offline analysis). Unit tests check the formulas on known inputs; evidence tests check the produced files.

    .venv/bin/python -m pytest scales_benchmarks/tsdb/step08_final_analysis/tests -q
"""
from __future__ import annotations

import csv
import glob
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

S8 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S8 / 'partition_analysis')); sys.path.insert(0, str(S8 / 'pareto_analysis'))
import partition8 as P  # noqa: E402


def rcsv(p):
    return list(csv.DictReader((S8 / p).open()))


# ------------------------------------------------------------------------------------------------ unit: formulas
def test_u01_partition_statistics_nearest_rank_and_population_std():
    s = P.stats([1, 2, 3, 4, 100])
    assert s['n'] == 5 and s['min'] == 1 and s['max'] == 100 and s['p50'] == 3 and s['p95'] == 100 and s['p99'] == 100
    assert math.isclose(s['mean'], 22.0) and math.isclose(s['std_pop'], math.sqrt(sum((x - 22) ** 2 for x in [1, 2, 3, 4, 100]) / 5))
    assert math.isclose(s['cv'], s['std_pop'] / 22.0)


def test_u02_ddl_parser_partition_and_clustering_keys():
    t, part, clus, _ = P.parse_ddl('CREATE TABLE ts3_sensor_3600s (sensor_name text, bucket_start_ms bigint, event_ts bigint, driver_system_id text, '
                                   'event_id uuid, PRIMARY KEY ((sensor_name, bucket_start_ms), event_ts, driver_system_id, event_id));')
    assert t == 'ts3_sensor_3600s' and part == ['sensor_name', 'bucket_start_ms'] and clus == ['event_ts', 'driver_system_id', 'event_id']
    t, part, clus, _ = P.parse_ddl('CREATE TABLE IF NOT EXISTS r (device_id text, timestamp_ms bigint, m double, PRIMARY KEY ((device_id), timestamp_ms)) WITH x = 1;')
    assert part == ['device_id'] and clus == ['timestamp_ms']


def test_u03_capture_counts_rows_per_partition():
    c = P.CaptureSession()
    c.execute('CREATE TABLE t (a text, b bigint, c double, PRIMARY KEY ((a), b))')
    st = c.prepare('INSERT INTO t (a, b, c) VALUES (?, ?, ?)')
    for i in range(5):
        c.execute(st, ('x', i, 1.0))
    c.execute(st, ('y', 0, 2.0))
    assert c.rows['t'] == Counter({('x',): 5, ('y',): 1}) and c.lbytes['t'][('x',)] == 5 * (1 + 8 + 8)


def test_u04_strict_and_epsilon_dominance():
    import pareto8 as P8
    ME = P8.ME
    m = {'a': {'read': 1.0, 'storage': 10, 'write': 5}, 'b': {'read': 1.01, 'storage': 20, 'write': 6}, 'c': {'read': 0.5, 'storage': 30, 'write': 9}}
    assert ME.measured_pareto(m) == ['a', 'c']
    eps = {'read': 0.05, 'storage': 0.02, 'write': 0.1}
    assert P8.eps_dom(m['a'], m['b'], eps) and not P8.eps_dom(m['b'], m['a'], eps)
    assert not P8.eps_dom({'read': 1.0, 'storage': 10, 'write': 5}, {'read': 1.01, 'storage': 10.1, 'write': 5.2}, eps)   # all gaps within tolerance


def test_u05_dsr_and_dstr_are_distinct():
    r = rcsv('statistical_analysis/PRESERVATION_AUDIT.csv')
    for x in r:
        assert math.isclose(float(x['DSR_design_space_reduction']), 1 - len(x['hbench'].split(';')) / int(x['space_size']))
    d = rcsv('statistical_analysis/DSTR_AUDIT.csv')
    assert d and all('DStR' in x and 'DSR' not in [k for k in x if k == 'DSR'] for x in d)


# ------------------------------------------------------------------------------------------------ evidence
def test_e01_coverage_exact_and_no_estimated_performance():
    rows = rcsv('scalability_analysis/COVERAGE_MATRIX.csv')
    comp = [r for r in rows if r['performance_status'] == 'COMPLETE_MEASURED_UNIVERSE']
    assert len(comp) == 8 and all(r['count_exact'] == 'True' and r['oracle_ok_all'] == 'True' for r in comp)
    inc = {(r['benchmark'], r['scale']): r['performance_status'] for r in rows if r not in comp}
    assert inc == {('tpcx', 'S2'): 'FAILED_INFRASTRUCTURE', ('tpcx', 'S3'): 'BLOCKED_RUNTIME', ('tsbs', 'S2-N'): 'BLOCKED_RUNTIME', ('tsbs', 'S3-N'): 'BLOCKED_RUNTIME'}
    assert all(r['timed_records_recounted'] == '0' and r['evidence_dimension'] == 'STORAGE_ONLY' for r in rows if r not in comp)


def test_e02_partition_reconstruction_complete_and_validated():
    jobs = glob.glob(str(S8 / 'partition_analysis/jobs/*.json'))
    assert len(jobs) == 156                                   # 39 physical deployments x S0-S3
    v = rcsv('partition_analysis/RECONSTRUCTION_VALIDATION.csv')
    assert v and all(x['equal'] == 'True' for x in v)


def test_e03_bucket_metrics_not_applicable_when_no_temporal_bucket():
    inv = {(r['benchmark'], r['deployment'], r['table']): r for r in rcsv('partition_analysis/PARTITION_KEY_INVENTORY.csv')}
    for r in rcsv('partition_analysis/BUCKET_DISTRIBUTION.csv'):
        if inv[(r['benchmark'], r['deployment'], r['table'])]['temporal_bucket_columns'] == 'NOT_APPLICABLE':
            assert r['distinct_temporal_buckets'] == 'NOT_APPLICABLE'


def test_e04_byte_semantics_never_claim_exact_physical():
    for r in rcsv('partition_analysis/PARTITION_BYTE_STATISTICS.csv'):
        assert r['exact_physical_bytes_per_partition'] == 'UNAVAILABLE' and 'no Cassandra overhead' in r['logical_semantics']


def test_e05_pareto_reproduces_step7_and_noise_rule_predeclared():
    assert all(r['matches_step7'] == 'True' for r in rcsv('pareto_analysis/STRICT_FRONTIER.csv'))
    d = S8 / 'pareto_analysis/NOISE_AWARE_DEFINITION.json'; f = S8 / 'pareto_analysis/NOISE_AWARE_FRONTIER.csv'
    assert json.loads(d.read_text())['status'].startswith('PREDECLARED') and d.stat().st_mtime < f.stat().st_mtime


def test_e06_preservation_consistent_with_step7():
    assert all(r['equal'] == 'True' for r in rcsv('statistical_analysis/STEP7_METRIC_CONSISTENCY.csv'))


def test_e07_latex_en_pt_identical_numbers():
    pat = re.compile(r'(?<![A-Za-z])-?\d[\d\\,]*(?:\.\d+)?')       # a sentence-final full stop is not a decimal point
    def nums(lang):
        t = (S8 / f'publication/schemalens_tsdb_final_results_{lang}.tex').read_text()
        body = re.sub(r'\\(caption|label)\{[^}]*\}', '', t)
        return sorted(x for x in pat.findall(body))
    assert nums('EN') == nums('PT')


def test_e08_protected_methodology_unchanged():
    a = json.loads((S8 / 'manifests/PROTECTED_HASHES_AFTER.json').read_text())
    assert a['comparison']['identical'], a['comparison']['changed']


def test_e09_no_new_performance_campaign():
    assert not list(S8.rglob('raw_latencies.csv')) and not list(S8.rglob('raw_reads.csv'))
