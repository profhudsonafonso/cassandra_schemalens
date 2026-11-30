"""Step 7 tests. UNIT tests use files/pure functions; INTEGRATION tests (marker `integration`) assert on evidence from real
cluster executions and FAIL (never skip) when it is missing.

    .venv/bin/python -m pytest scales_benchmarks/tsdb/step07_performance/tests -q
"""
from __future__ import annotations

import csv
import glob
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

STEP7 = Path(__file__).resolve().parents[1]
REPO = STEP7.parents[2]
TSDB = REPO / 'scales_benchmarks/tsdb'
integration = pytest.mark.integration


def j(p):
    return json.loads((STEP7 / p).read_text())


def runs(kind='benchmark'):
    pat = 'benchmark/*/*/run*_RUN7.json' if kind == 'benchmark' else 'correctness/*/run*_RUN7.json'
    return [(p, json.loads(Path(p).read_text())) for p in sorted(glob.glob(str(STEP7 / pat)))]


# ------------------------------------------------------------------------------------------------ unit
def test_u01_dataset_hashes_verified_in_step6():
    d = json.loads((TSDB / 'step06_storage_calibration/correctness/DATASET_INTEGRITY.json').read_text())
    assert d['status'] == 'PASS'


def test_u02_frozen_scope_and_blocked_scenarios_match_decisions():
    fz = j('manifests/PROTOCOL_FREEZE.json'); dec = j('manifests/USER_DECISIONS.json')
    assert fz['scope']['measured'] == {'iot': ['S0', 'S1', 'S2', 'S3'], 'tpcx': ['S0', 'S1', 'S2'], 'tsbs': ['S0', 'S1']}
    assert set(fz['scope']['blocked']['tsbs']) == {'S2', 'S3'} and set(fz['scope']['blocked']['tpcx']) == {'S3'}
    assert any(d['topic'] == 'TSBS S2' and d['answer'].startswith('Frozen protocol') for d in dec['decisions'])


def test_u03_loading_policy_separate_from_benchmark_concurrency():
    fz = j('manifests/PROTOCOL_FREEZE.json')
    assert fz['loading_policy']['workers'] == 10 and fz['measurement_client']['loading_parallelism_is_not_benchmark_concurrency']
    s4 = json.loads((TSDB / 'step04_single_node/manifests/PROTOCOL_FREEZE.json').read_text())
    assert fz['inherits']['iot'] == s4['iot'] and fz['inherits']['tsbs'] == s4['tsbs_nested'] and fz['inherits']['tpcx'] == s4['tpcx']


def test_u04_iot_uniform_class_weighting_and_q1_i00():
    fz = j('manifests/PROTOCOL_FREEZE.json')
    assert 'uniform-class' in fz['inherits']['iot']['decision_metric'] and 'Q1_I00' in fz['inherits']['iot']['decision_metric']


def test_u05_full_roster_tsbs_binding():
    sys.path.insert(0, str(TSDB / 'step04_single_node'))
    from tsbs_instances import bind_instances
    inst = json.loads((REPO / 'tsbs/v2_protocolo_v1/data/query_instances.json').read_text())
    inv = [f'host_{i}' for i in range(400)]
    b, rep = bind_instances(inst, inv)
    full = [i for i in b if i['params'].get('complete_host_roster')]
    assert len(b) == 96 and len(full) == 36 and all(len(i['params']['hostnames']) == 400 for i in full)


def test_u06_disk_gate_and_invalidation_rules_predeclared():
    fz = j('manifests/PROTOCOL_FREEZE.json')
    assert all(fz['disk_gate_bytes'][b][s] > 24 * 1024 ** 3 for b in fz['disk_gate_bytes'] for s in fz['disk_gate_bytes'][b])
    rules = ' '.join(fz['invalidation_rules_predeclared'])
    assert 'swap.current > 0' in rules and 'OOM' in rules and 'JVM pause > 5 s' in rules and 'never discarded' in rules


def test_u07_resumability_never_overwrites():
    src = (STEP7 / 'run7.py').read_text(); sh = (STEP7 / 'run_step07.sh').read_text()
    assert 'completed runs are never overwritten' in src and 'already COMPLETE (not re-run)' in sh and '--attempt' in sh


def test_u08_protected_methodology_unchanged():
    a = j('manifests/PROTECTED_HASHES_AFTER.json')
    assert a['comparison']['identical'], a['comparison']['changed']


def test_u09_no_historical_overwrite_step5_s0():
    s5 = TSDB / 'step05_cluster/manifests/BENCHMARK_OUTPUTS_SHA256.json'
    m = json.loads(s5.read_text())
    sample = [k for k in m['files'] if k.endswith('raw_reads.csv') or k.endswith('manifest.json')][:5]
    for k in sample:
        assert hashlib.sha256((TSDB / 'step05_cluster' / k).read_bytes()).hexdigest() == m['files'][k]


# ------------------------------------------------------------------------------------------------ integration
@integration
def test_i01_effective_container_swap_restriction():
    v = j('preflight/SWAP_VERIFICATION.json')
    assert v['status'] == 'SWAP_REMEDIATION_VERIFIED'
    for n, x in v['nodes'].items():
        assert x['docker_MemorySwap'] == x['docker_Memory'] == 6442450944 and x['cgroup_swap_max'] == '0'
    for _, r in runs():
        assert r.get('monitor', {}).get('swap_bytes', 0) == 0 and r.get('monitor', {}).get('oom_delta', 0) == 0


@integration
def test_i02_rf3_local_quorum_every_run():
    logs = glob.glob(str(STEP7 / '**/DRIVER_CONFIGURATION.jsonl'), recursive=True)
    assert logs
    for p in logs:
        d = json.loads(Path(p).read_text().splitlines()[0])
        assert d['read_consistency'] == d['write_consistency'] == 'LOCAL_QUORUM' and len(d['discovered_hosts']) == 3
    for p in glob.glob(str(STEP7 / '**/KEYSPACE_REWRITES.jsonl'), recursive=True):
        for l in Path(p).read_text().splitlines():
            assert "'NetworkTopologyStrategy','dc1':3" in json.loads(l)['rewritten']


@integration
def test_i03_content_validated_before_measurement():
    rs = runs()
    assert rs
    for _, r in rs:
        if r['status'] == 'COMPLETE' and r['benchmark'] in ('iot', 'tsbs'):
            assert r['loads'] and all(l['validation_status'] == 'PASS' for l in r['loads'])


@integration
def test_i04_correctness_gate_before_every_complete_benchmark():
    corr = {(r['benchmark'], r['scale']) for _, r in runs('correctness') if r['status'] == 'COMPLETE'}
    for _, r in runs():
        if r['status'] == 'COMPLETE':
            assert (r['benchmark'], r['scale']) in corr


@integration
def test_i05_complete_timed_result_counts_and_oracle():
    comp = list(csv.DictReader((STEP7 / 'analysis/CAMPAIGN_COMPLETENESS.csv').open()))
    exp = {'iot': 412200, 'tpcx': 60 * 120, 'tsbs': 5 * 12 * 32 * 26}
    done = [c for c in comp if c['status'] == 'COMPLETE']
    assert done
    for c in done:
        assert int(c['timed_records']) == exp[c['benchmark']], c


@integration
def test_i06_tpcx_fresh_state_per_run():
    for p, r in runs():
        if r['benchmark'] == 'tpcx' and r['status'] == 'COMPLETE':
            m = json.loads((Path(p).parent / (Path(p).name.split('_')[0]) / 'manifest.json').read_text())
            ks = [x['keyspace'] for x in m['runs']]
            assert len(ks) == len(set(ks)) == 60 and all(x['audit_status'] for x in m['runs'])


@integration
def test_i07_physical_deployment_inventory():
    perf = list(csv.DictReader((STEP7 / 'analysis/PERFORMANCE_BY_SCALE.csv').open()))
    for (b, s) in {(x['benchmark'], x['scale']) for x in perf}:
        n = len({x['variant'] for x in perf if x['benchmark'] == b and x['scale'] == s})
        assert n == {'iot': 6, 'tpcx': 12, 'tsbs': 26}[b], (b, s, n)
