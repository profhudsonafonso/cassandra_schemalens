"""Tests of the Step 1 audit itself (counts recomputed independently from source files, not from the audit outputs).

    .venv/bin/python -m pytest scales_benchmarks/tsdb/step01_audit/tests -q
"""
from __future__ import annotations

import ast
import collections
import csv
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[2]
SCRIPT = HERE / 'run_step01_audit.py'
BENCH = {'iot': REPO / 'iot_benchmark', 'tpcx_iot': REPO / 'tpcx_iot', 'tsbs': REPO / 'tsbs'}
OUTPUTS = ['01_repository_state.json', '02_benchmark_inventory.csv', '03_workload_completeness.csv', '04_query_instance_inventory.csv',
           '05_data_scale_inventory.csv', '06_candidate_measurement_coverage.csv', '07_upstream_fidelity.json', '08_freeze_verification.json',
           '09_gaps_and_risks.csv', '10_step01_summary.json', 'STEP01_AUDIT_REPORT.md']
GAP_CLASSES = {'GAP_DATA_SCALE_ONLY', 'GAP_QUERY_INSTANCE_DIVERSITY', 'GAP_FROZEN_WORKLOAD_MEASUREMENT', 'GAP_DEPLOYMENT_MEASUREMENT',
               'GAP_UPSTREAM_WORKLOAD_SCOPE', 'GAP_UPSTREAM_FIDELITY', 'GAP_CORRECTNESS_VALIDATION', 'GAP_PROVENANCE', 'UNKNOWN_REQUIRES_INSPECTION'}


def rj(p):
    return json.loads(Path(p).read_text())


def rc(p):
    with Path(p).open(newline='') as f:
        return list(csv.DictReader(f))


def out(name):
    return HERE / name


def summary():
    return rj(out('10_step01_summary.json'))


def test_expected_benchmark_directories_exist():
    for b, d in BENCH.items():
        for g in ('original', 'v2_protocolo_v1', 'v3_unified'):
            assert (d / g).is_dir(), (b, g)
        assert (d / 'README.md').is_file()


def test_all_outputs_exist():
    for n in OUTPUTS:
        assert out(n).is_file(), n


def test_iot_query_counts_reproducible_from_source():
    qs = rj(BENCH['iot'] / 'v2_protocolo_v1/frozen_design_B/phase_a1/outputs/query_instances_pilot.json')
    per = collections.Counter(q['query_id'] for q in qs)
    assert sorted(per, key=lambda q: int(q[1:])) == [f'Q{i}' for i in range(1, 13)] and set(per.values()) == {1}
    cap = [json.loads(l) for l in (HERE / 'evidence/iot_campaignB_native_queries.jsonl').read_text().splitlines() if l.strip()]
    assert len(cap) == 12 and {e['sample_index'] for e in cap} == {0}
    assert hashlib.sha256((HERE / 'evidence/iot_campaignB_native_queries.jsonl').read_bytes()).hexdigest() == qs[0]['capture_sha256']
    raw = rc(BENCH['iot'] / 'v2_protocolo_v1/outputs/v1_run1/raw_latencies.csv')
    per_vq = collections.Counter((r['variant'], r['query_id']) for r in raw)
    assert set(per_vq.values()) == {300} and len({r['variant'] for r in raw}) == 8
    rows = [r for r in rc(out('03_workload_completeness.csv')) if r['benchmark'] == 'iot']
    assert len(rows) == 12 and all(r['distinct_parameter_instances'] == '1' for r in rows)


def test_iot_upstream_mapping_is_explicit():
    src = (BENCH['iot'] / 'v2_protocolo_v1/frozen_design_B/phase_a1/tools/official_query_capture.py').read_text()
    node = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'OPERATIONS')
    ops = ast.literal_eval(node.value)
    enum = dict(re.findall(r'^\s*([A-Z_]+)\("([A-Z_]+)"\)', (HERE / 'evidence/iot_upstream_62e0dc10_Operation.java').read_text(), re.M))
    assert sorted(ops.values(), key=lambda q: int(q[1:])) == [f'Q{i}' for i in range(1, 13)] and set(ops) <= set(enum)
    assert set(enum) - set(ops) == {'INGESTION', 'VERIFICATION_QUERY', 'DEVICE_QUERY'}


def test_tpcx_query_counts_reproducible_from_source():
    man = rc(BENCH['tpcx_iot'] / 'v2_protocolo_v1/frozen_design/inputs/workload/query_manifest.csv')
    assert [r['query_id'] for r in man] == ['Q_INGEST', 'Q_READ_2_WINDOWS']
    sql = sorted(p.stem for p in (BENCH['tpcx_iot'] / 'v2_protocolo_v1/frozen_design/inputs/workload/sql').glob('*.sql'))
    assert set(sql) - {r['query_id'] for r in man} == {'Q_READ_AVG', 'Q_READ_COUNT', 'Q_READ_MAX', 'Q_READ_MIN'}
    rows = {r['query_id']: r for r in rc(out('03_workload_completeness.csv')) if r['benchmark'] == 'tpcx_iot'}
    for q in ('Q_READ_AVG', 'Q_READ_COUNT', 'Q_READ_MAX', 'Q_READ_MIN'):
        assert rows[q]['present_in_frozen_workload'] == 'False' and rows[q]['status'].startswith('NOT_ACTIVE')
    raw = rc(BENCH['tpcx_iot'] / 'v2_protocolo_v1/outputs/v1_run1/raw_reads.csv')
    assert set(collections.Counter(r['variant'] for r in raw).values()) == {600} and {r['query_index'] for r in raw} == {str(i) for i in range(120)}
    assert rows['Q_READ_2_WINDOWS']['distinct_parameter_instances'] == '120'


def test_tsbs_query_counts_reproducible_from_source():
    man = rc(BENCH['tsbs'] / 'v2_protocolo_v1/frozen_design/inputs/workload/query_manifest.csv')
    inst = rj(BENCH['tsbs'] / 'v2_protocolo_v1/data/query_instances.json')
    assert len(man) == 16 and len(inst) == 96
    assert set(collections.Counter((i['query_id'], i['cohort']) for i in inst).values()) == {3}
    h = lambda p: hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest()
    per = collections.defaultdict(set)
    for i in inst:
        per[i['query_id']].add(h(i['params']))
    assert {q: len(s) for q, s in per.items()}['Q15'] == 1 and sum(len(s) for s in per.values()) == 91
    up = (HERE / 'evidence/tsbs_upstream_8323e59c_cmd_tsbs_generate_queries_main.go').read_text()
    assert 'useCaseMatrix["cpu-only"] = useCaseMatrix["devops"]' in up
    block = up.split('"devops": {', 1)[1].split('},', 1)[0]
    assert len(re.findall(r'devops\.Label\w+', block)) == 16
    assert summary()['tsbs']['counts']['templates_equal_upstream_cpu_only'] is True
    raw = rc(BENCH['tsbs'] / 'v3_unified/benchmark/run1/raw_latencies.csv')
    assert len(raw) == 49920 and len({r['variant'] for r in raw}) == 26 and all(r['oracle_ok'] == 'True' for r in raw)


def test_candidate_counts_reproducible():
    for b, n in (('iot', 3), ('tpcx_iot', 9), ('tsbs', 24)):
        assert len(rj(BENCH[b] / 'v3_unified/prebenchmark/06_complete_deployments.json')['complete_ids']) == n
    assert len(rj(BENCH['tpcx_iot'] / 'v2_protocolo_v1/frozen_design/outputs/tpcx_iot_stage8/52_complete_compatible_deployments.json')) == 9
    assert rj(BENCH['iot'] / 'v2_protocolo_v1/PREREGISTRATION_IOT_V1.json')['admissible_space_size'] == 6
    cov = rc(out('06_candidate_measurement_coverage.csv'))
    for b, n in (('iot', 3), ('tpcx_iot', 9), ('tsbs', 24)):
        viable = {r['v3_deployment_id'] for r in cov if r['benchmark'] == b and r['viable_in_v3'] == 'True' and r['A/A'] != 'True'}
        assert len(viable) == n, b
        measured = {r['v3_deployment_id'] for r in cov if r['benchmark'] == b and r['viable_in_v3'] == 'True' and r['A/A'] != 'True'
                    and (r['measured_v3'] == 'True' or r['measured_v3'] == 'REUSED_V2')}
        assert measured == viable, b
    s = summary()
    assert s['tsbs']['counts']['v2_admissible_space'] == 26 and s['tsbs']['counts']['v2_profiles'] == {'conditional_aligned': 24, 'conservative': 2}


def test_hbench_paths_exist_and_match():
    fz = rj(out('08_freeze_verification.json'))
    for b, rec in fz.items():
        hb = rj(REPO / rec['hbench_path'])
        assert [h['deployment_id'] for h in hb] == rec['hbench_v3']


def test_frozen_hashes_parseable():
    for b, d in BENCH.items():
        rec = rj(d / 'v3_unified/prebenchmark/FROZEN.sha256')
        vals = [v for sec in rec.values() if isinstance(sec, dict) for v in sec.values()]
        assert vals and all(isinstance(v, str) and re.fullmatch(r'[0-9a-f]{64}', v) for v in vals)
        assert re.fullmatch(r'[0-9a-f]{64}', rec['preregistration_sha256'])


def test_gap_classes_and_correction_classes_valid():
    for g in rc(out('09_gaps_and_risks.csv')):
        assert g['gap_class'] in GAP_CLASSES
        assert g['correction_class'] in ('SAFE_WITHOUT_REACTIVATION', 'REQUIRES_SCHEMA_REACTIVATION')


def test_full_concepts_never_collapsed():
    s = summary()
    for b in ('iot', 'tpcx_iot', 'tsbs'):
        assert 'full_relative_to_frozen_schemalens_workload' in s[b] and 'full_relative_to_upstream_benchmark' in s[b]
        assert s[b]['full_relative_to_upstream_benchmark'] is False
    assert s['tsbs']['upstream_profile_label'] == 'FULL_SELECTED_CPU_ONLY_PROFILE'
    fid = json.dumps(rj(out('07_upstream_fidelity.json'))).lower()
    assert 'certified benchmark' not in fid.replace('certified_benchmark', '')


def test_no_benchmark_runner_called_and_no_cassandra():
    tree = ast.parse(SCRIPT.read_text())
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | \
               {n.module or '' for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not any(m.startswith('cassandra') for m in imported)
    executed = []                                   # string constants of everything the audit executes
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and any(getattr(t, 'id', '') == 'code' for t in n.targets):
            executed += [c.value for c in ast.walk(n.value) if isinstance(c, ast.Constant) and isinstance(c.value, str)]
        if isinstance(n, ast.Call) and getattr(n.func, 'attr', '') in ('run', 'Popen', 'call', 'check_output', 'system'):
            executed += [c.value for c in ast.walk(n) if isinstance(c, ast.Constant) and isinstance(c.value, str)]
    blob = '\n'.join(executed)
    for forbidden in ('measure', 'stage9.tsbs_v3', 'stage9.rubis_v3', 'reproduce.sh', 'docker', 'start_container', 'run_all.sh', 'cassandra.cluster'):
        assert forbidden not in blob, forbidden
    assert executed and 'git' in blob                # the inspection really ran over the executed calls
    st = rj(out('01_repository_state.json'))
    assert st['cassandra_started'] is False and st['benchmark_runner_called'] is False
    assert st['git_status_porcelain_excluding_audit_area'] == []          # historical folders untouched
    if shutil.which('docker'):
        names = subprocess.run(['docker', 'ps', '-a', '--format', '{{.Names}}'], capture_output=True, text=True).stdout.split()
        assert not [n for n in names if 'scales' in n or 'step01' in n]
