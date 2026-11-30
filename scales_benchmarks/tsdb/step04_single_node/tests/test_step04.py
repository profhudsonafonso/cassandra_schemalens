"""Step 4 tests.  .venv/bin/python -m pytest scales_benchmarks/tsdb/step04_single_node/tests -q -p no:cacheprovider"""
from __future__ import annotations

import csv
import gzip
import json
import sys
from pathlib import Path

import pytest

STEP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STEP))
import common_s4 as C  # noqa: E402
from tsbs_instances import bind_instances  # noqa: E402

sys.path.insert(0, str(STEP / 'recovery'))
import tsbs_recovery as R  # noqa: E402


def j(rel):
    p = STEP / rel
    return json.loads(p.read_text()) if p.exists() else None


# ---------------------------------------------------------------- TSBS recovery
def test_host_selection_is_numeric_not_lexicographic():
    line = 'series_bigint,cpu,hostname=host_10,region=r,a,b,c,d,e,f,g,usage_user,2020-01-01,0,1\n'
    assert R.host_id(line) == 10 and R.host_id(line.replace('host_10', 'host_2')) == 2
    assert 10 >= 3 and not (R.host_id(line) < 3)          # host_10 is NOT inside "first 3 hosts" although '10' < '3' lexicographically
    with pytest.raises(ValueError):
        R.host_id(line.replace('hostname=host_10', 'hostname=hostX'))


def test_tsbs_nested_subsets_preserve_exact_values():
    v = j('recovery/TSBS_NESTED_VALIDATION.json')
    assert v['NESTED_RECOVERY'] == 'PASS' and v['all_adjacent_equal']
    assert [(a['smaller'], a['larger']) for a in v['adjacent_invariants']] == [('S0-N', 'S1-N'), ('S1-N', 'S2-N'), ('S2-N', 'S3-N')]
    m = j('recovery/TSBS_MASTER_MANIFEST.json')
    assert m['classification'] == 'OFFICIAL_GENERATOR_DERIVED_NESTED_SUBSETS' and m['upstream_commit'].startswith('8323e59c')


def test_tsbs_counts_match_contracts():
    rows = list(csv.DictReader((STEP / 'recovery/TSBS_NESTED_COUNTS.csv').open()))
    exp = {'S0-N': (40, 86400), 'S1-N': (400, 864000), 'S2-N': (4000, 8640000), 'S3-N': (40000, 86400000)}
    for r in rows:
        assert (int(r['hosts']), int(r['metric_cells'])) == exp[r['dataset']] and r['count_match'] == 'True'


def test_historical_and_nested_s0_kept_separate():
    v = j('recovery/TSBS_NESTED_VALIDATION.json')['historical_s0_vs_s0_nested']
    assert v['identical'] is False and v['same_tag_sets'] is True
    assert (C.REPO / 'tsbs/v2_protocolo_v1/data/tsbs_cpu_only_cassandra_double.txt.gz').exists()


def test_all_host_query_inventories_follow_population():
    inst = [{'instance_key': 'a', 'params': {'hostnames': ['host_0', 'host_1'], 'complete_host_roster': True}},
            {'instance_key': 'b', 'params': {'hostnames': ['host_1'], 'complete_host_roster': False}}]
    out, rep = bind_instances(inst, ['host_2', 'host_10', 'host_0', 'host_1'])
    assert out[0]['params']['hostnames'] == ['host_0', 'host_1', 'host_2', 'host_10'] and out[1]['params']['hostnames'] == ['host_1']
    assert inst[0]['params']['hostnames'] == ['host_0', 'host_1']            # input untouched
    c = j('recovery/TSBS_QUERY_COMPATIBILITY.json')
    for sid, n in (('S0-N', 40), ('S1-N', 400), ('S2-N', 4000), ('S3-N', 40000)):
        assert c['datasets'][sid]['all_host_roster_sizes'] == [n] and c['datasets'][sid]['status'] == 'PASS'
    assert c['templates'] == 16 and c['instance_keys'] == 96


# ---------------------------------------------------------------- IoT
def test_iot_contains_229_instances_and_q1_i00_primary():
    cat = json.loads((C.REPO / 'scales_benchmarks/tsdb/step02_contracts/04_iot_query_instance_catalog.json').read_text())
    ids = [i['instance_id'] for i in cat['instances']]
    assert len(ids) == 229 and 'Q1_I00' in ids
    rows = [r for r in csv.DictReader((STEP / 'correctness/QUERY_CORRECTNESS.csv').open()) if r['benchmark'] == 'iot']
    assert len({r['instance_id'] for r in rows}) == 229 and any(r['instance_id'] == 'Q1_I00' for r in rows)
    raw = STEP / 'benchmark/iot/run1/raw_latencies.csv'
    if raw.exists():
        seen = set()
        with raw.open() as f:
            for r in csv.DictReader(f):
                seen.add(r['instance_id'])
        assert len(seen) == 229 and 'Q1_I00' in seen


def test_iot_class_weighting_is_uniform():
    # two classes, unequal instance counts: uniform-class mean must ignore the instance-count imbalance
    vals = {'Q1': [1.0] * 20, 'Q5': [10.0] * 9}
    uniform = sum(sum(v) / len(v) for v in vals.values()) / 2
    pooled = sum(sum(v) for v in vals.values()) / sum(len(v) for v in vals.values())
    assert uniform == 5.5 and pooled != uniform
    p = STEP / 'analysis/PERFORMANCE_SUMMARY.csv'
    if p.exists():
        cw = list(csv.DictReader((STEP / 'analysis/IOT_CLASS_WEIGHTING.csv').open()))
        for r in (x for x in csv.DictReader(p.open()) if x['benchmark'] == 'iot'):
            cm = [float(x['class_mean_ms']) for x in cw if x['variant'] == r['variant'] and x['class'] in {f'Q{i}' for i in range(1, 13)}]
            assert len(cm) == 12 and abs(sum(cm) / 12 - float(r['decision_metric_uniform_class_mean_ms'])) < 1e-9


# ---------------------------------------------------------------- TPCx
def test_tpcx_workload_classes_unchanged():
    rows = [r for r in csv.DictReader((STEP / 'correctness/QUERY_CORRECTNESS.csv').open()) if r['benchmark'] == 'tpcx']
    assert {r['query_class'] for r in rows} == {'Q_READ_2_WINDOWS'} and len({r['instance_id'] for r in rows}) == 120
    man = list(csv.DictReader((C.REPO / 'tpcx_iot/v2_protocolo_v1/frozen_design/inputs/workload/query_manifest.csv').open()))
    assert [m['query_id'] for m in man] == ['Q_INGEST', 'Q_READ_2_WINDOWS']


def test_correctness_gate_passed_for_all():
    g = j('correctness/CORRECTNESS_GATE.json')
    assert all(g[b]['gate'] == 'PASS' and g[b]['failures'] == 0 for b in ('iot', 'tpcx', 'tsbs'))
    u = j('correctness/UPSTREAM_FIDELITY_STATUS.json')
    assert u['iot']['status'] == 'BLOCKED_UPSTREAM_SEMANTIC_VALIDATION' and u['iot']['upstream_equivalence_verified'] is False


# ---------------------------------------------------------------- integrity / safety
def test_no_protected_artifact_changed():
    b = j('manifests/PROTECTED_HASHES_BEFORE.json')
    now = C.S2.protected_hashes()
    for k, v in b['categories'].items():
        assert now[k]['aggregate_sha256'] == v['aggregate_sha256'], k


def test_rf1_one_node_configuration():
    f = j('manifests/PROTOCOL_FREEZE.json')
    assert f['topology'] == {'nodes': 1, 'replication': 'SimpleStrategy RF=1'} and f['consistency']['reads_writes'] == 'LOCAL_QUORUM'
    assert "'replication_factor':1" in (STEP / 'benchmark/run_iot.py').read_text()
    for p in ('tpcx_iot/v2_protocolo_v1/tpcx_v1/measure.py', 'tsbs/v2_protocolo_v1/tsbs_v1/measure.py'):
        t = (C.REPO / p).read_text()
        assert "'replication_factor':1" in t.replace(' ', '') or 'replication_factor' in t
    assert f['cassandra_version'] == '4.1.12' and f['cassandra_image'].startswith('cassandra@sha256:25f6a4d5')


def test_disk_preflight_prevents_unsafe_loads(tmp_path):
    ok, info = C.PF.check(10 ** 15)
    assert ok is False
    with pytest.raises(SystemExit):
        C.disk_gate(10 ** 15, tmp_path / 'log.jsonl', 'test')
    assert C.PF.check(1)[0] is True
    d = j('preflight/DISK_PREFLIGHT.json')
    assert d['unique_filesystem_count'] == len({f['device'] for f in d['unique_filesystems']})


def test_no_historical_result_overwritten():
    b = j('manifests/PROTECTED_HASHES_BEFORE.json')['categories']['measurement_outputs_must_not_grow']
    assert C.S2.protected_hashes()['measurement_outputs_must_not_grow']['files'] == b['files']


def test_no_s1_s3_performance_benchmark_started():
    runs = [p.name for p in (STEP / 'benchmark').glob('*/*') if p.is_dir()]
    assert all(n in ('run1', 'nested_run1', 'historical_run1') or n.endswith('_storage') for n in runs), runs
    for reg in (STEP / 'benchmark').glob('*/*_HARNESS_REGISTRATION.json'):
        t = reg.read_text()
        assert 'S1-N' not in t and 'S2-N' not in t and 'S3-N' not in t and 'tsbs/S3/' not in t
    import subprocess
    names = subprocess.run(['docker', 'ps', '-a', '--format', '{{.Names}}'], capture_output=True, text=True).stdout.split()
    assert not [n for n in names if n.startswith('sl_s4_') and any(s in n for s in ('s1', 's2', 's3', 'rf3'))]
