"""SCALES_BENCHMARKS - Step 1 of 8: TSDB benchmark consistency and completeness audit.

Descriptive audit only (IoT-Benchmark, TPCx-IoT, TSBS cpu-only):
    INPUTS (frozen design, workload, measurements, freezes, upstream evidence)
      -> AUDIT PROCESSING (counts recomputed from source files)
      -> CSV/JSON OUTPUTS (01..10)
      -> TESTS (tests/test_step01_audit.py)

It READS historical results only to establish WHAT was measured (counts, coverage, oracle flags). No latency value is
used for any decision. It never starts Cassandra, never calls a benchmark runner and never writes outside this folder.

    .venv/bin/python scales_benchmarks/tsdb/step01_audit/run_step01_audit.py [--controls controls.json]
"""
from __future__ import annotations

import argparse
import ast
import collections
import csv
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
EVID = HERE / 'evidence'
PY = sys.executable

# ------------------------------------------------------------------------------------------------ INPUTS
IOT = REPO / 'iot_benchmark'
IOT_B = IOT / 'v2_protocolo_v1/frozen_design_B'
TPCX = REPO / 'tpcx_iot'
TPCX_D = TPCX / 'v2_protocolo_v1/frozen_design'
TSBS = REPO / 'tsbs'
TSBS_D = TSBS / 'v2_protocolo_v1/frozen_design'
INPUTS = {
    'iot_query_instances': IOT_B / 'phase_a1/outputs/query_instances_pilot.json',
    'iot_operations': IOT_B / 'phase_a1/inputs/operations.json',
    'iot_scenario': IOT_B / 'phase_a1/inputs/scenario.json',
    'iot_a1_manifest': IOT_B / 'phase_a1/outputs/manifest.json',
    'iot_activation': IOT_B / 'phase_a1/outputs/activation_table.csv',
    'iot_capture_mapping_code': IOT_B / 'phase_a1/tools/official_query_capture.py',
    'iot_java_bridge': IOT_B / 'java_bridge/cn/edu/tsinghua/iot/benchmark/tools/SchemaLensQueryCapture.java',
    'iot_rev2_specs': IOT_B / 'outputs/v4_rev2_prebenchmark/stage4/10_v4_candidate_specs.json',
    'iot_rev3_plans': IOT_B / 'outputs/v4_rev3_planaware_prebenchmark/stage5/15_executable_plan_catalog.json',
    'iot_data_csv': IOT_B / 'phase_a1/outputs/normalized_double_readings.csv',
    'iot_generation_manifest': IOT / 'original/experiments/rev3_fase2/data/control_b/manifest.json',
    'iot_v2_prereg': IOT / 'v2_protocolo_v1/PREREGISTRATION_IOT_V1.json',
    'iot_v2_raw': IOT / 'v2_protocolo_v1/outputs/v1_run1/raw_latencies.csv',
    'tpcx_query_manifest': TPCX_D / 'inputs/workload/query_manifest.csv',
    'tpcx_sql_dir': TPCX_D / 'inputs/workload/sql',
    'tpcx_stage13_snapshot_manifest': TPCX_D / 'outputs/tpcx_iot_stage1_3/inputs_snapshot/inputs/workload/query_manifest.csv',
    'tpcx_activation': TPCX_D / 'outputs/tpcx_iot_stage1_3/03_ts_activation_matrix.csv',
    'tpcx_specs': TPCX_D / 'outputs/tpcx_iot_stage4/10_cassandra_candidate_specs.json',
    'tpcx_queryplans': TPCX_D / 'outputs/tpcx_iot_stage5/20_queryplans.json',
    'tpcx_writeplans': TPCX_D / 'outputs/tpcx_iot_stage6/30_writeplans.json',
    'tpcx_stage8_space': TPCX_D / 'outputs/tpcx_iot_stage8/52_complete_compatible_deployments.json',
    'tpcx_stage8_hbench': TPCX_D / 'outputs/tpcx_iot_stage8/54_hbench_selected.json',
    'tpcx_unit_test': TPCX_D / 'tests/test_tpcx_iot.py',
    'tpcx_v2_prereg': TPCX / 'v2_protocolo_v1/PREREGISTRATION_TPCX_V1.json',
    'tpcx_v2_raw': TPCX / 'v2_protocolo_v1/outputs/v1_run1/raw_reads.csv',
    'tpcx_v2_variant_summary': TPCX / 'v2_protocolo_v1/outputs/v1_run1/analysis/variant_summary.csv',
    'tsbs_query_manifest': TSBS_D / 'inputs/workload/query_manifest.csv',
    'tsbs_instances': TSBS / 'v2_protocolo_v1/data/query_instances.json',
    'tsbs_activation': TSBS_D / 'outputs/tsbs_run/04_tsdb_activation_matrix.csv',
    'tsbs_specs': TSBS_D / 'outputs/tsbs_stage4/10_cassandra_candidate_specs.json',
    'tsbs_queryplans': TSBS_D / 'outputs/tsbs_stage5/15_query_plans.json',
    'tsbs_generation': TSBS / 'v2_protocolo_v1/data/GENERATION.json',
    'tsbs_build_info': TSBS / 'v2_protocolo_v1/data/tsbs_build_info.txt',
    'tsbs_data': TSBS / 'v2_protocolo_v1/data/tsbs_cpu_only_cassandra_double.txt.gz',
    'tsbs_v2_prereg': TSBS / 'v2_protocolo_v1/PREREGISTRATION_TSBS_V1.json',
    'tsbs_v2_raw': TSBS / 'v2_protocolo_v1/outputs/v1_run1/raw_latencies.csv',
    'tsbs_v3_harness_registration': TSBS / 'v3_unified/benchmark/run1_HARNESS_REGISTRATION.json',
    'tsbs_v3_raw': TSBS / 'v3_unified/benchmark/run1/raw_latencies.csv',
    'tsbs_v3_manifest': TSBS / 'v3_unified/benchmark/run1/manifest.json',
    'tsbs_upstream_main_go': EVID / 'tsbs_upstream_8323e59c_cmd_tsbs_generate_queries_main.go',
    'iot_upstream_operation_java': EVID / 'iot_upstream_62e0dc10_Operation.java',
    'iot_capture_jsonl': EVID / 'iot_campaignB_native_queries.jsonl',
}
BENCH = {'iot': IOT, 'tpcx_iot': TPCX, 'tsbs': TSBS}


def rel(p):
    return str(Path(p).relative_to(REPO))


def rj(p):
    return json.loads(Path(p).read_text())


def rc(p):
    with Path(p).open(newline='') as f:
        return list(csv.DictReader(f))


def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def phash(obj):
    """Hash of a normalised parameter object (sorted keys)."""
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def v3(b, name):
    return rj(BENCH[b] / 'v3_unified/prebenchmark' / name)


def write_csv(path, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, default=str) + '\n')


# ------------------------------------------------------------------------------------------------ PROCESSING: IoT
IOT_PARAM_KEYS = ('devices', 'sensors', 'start_ms', 'end_ms_exclusive', 'point_ms', 'aggregation', 'value_lower', 'group_by_ms',
                  'set_op', 'set_children')


def iot_mapping():
    """Q-id -> upstream Operation, parsed from the OPERATIONS dict in official_query_capture.py."""
    src = INPUTS['iot_capture_mapping_code'].read_text()
    node = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'OPERATIONS')
    ops = ast.literal_eval(node.value)
    upstream = re.findall(r'^\s*([A-Z_]+)\("([A-Z_]+)"\)', INPUTS['iot_upstream_operation_java'].read_text(), re.M)
    return {q: op for op, q in ops.items()}, dict(upstream)


def audit_iot():
    qs = rj(INPUTS['iot_query_instances'])
    ops = {o['id']: o for o in rj(INPUTS['iot_operations'])}
    q2op, upstream_enum = iot_mapping()
    capture = [json.loads(l) for l in INPUTS['iot_capture_jsonl'].read_text().splitlines() if l.strip()]
    cap_ops = collections.Counter(e['operation'] for e in capture)
    act = {r['query_id']: r for r in rc(INPUTS['iot_activation'])}
    plans = rj(INPUTS['iot_rev3_plans'])
    plan_q = collections.Counter(p['query_id'] for p in plans if p.get('route_status') == 'DIRECT')
    raw = rc(INPUTS['iot_v2_raw'])
    timed = collections.Counter(r['query_id'] for r in raw)
    per_var_q = collections.Counter((r['variant'], r['query_id']) for r in raw)
    oracle_ok = collections.defaultdict(bool, {v: all(r['oracle_ok'] == 'True' for r in raw if r['variant'] == v) for v in {r['variant'] for r in raw}})
    variants = sorted({r['variant'] for r in raw})
    by_q = collections.defaultdict(set)
    for q in qs:
        by_q[q['query_id']].add(phash({k: q.get(k) for k in IOT_PARAM_KEYS}))
    workload, inst = [], []
    for q in sorted(qs, key=lambda x: int(x['query_id'][1:])):
        qid = q['query_id']
        op = q2op.get(qid)
        workload.append({
            'benchmark': 'iot', 'query_id': qid, 'query_name': ops[qid]['name'], 'operation': op,
            'present_in_frozen_workload': True, 'present_in_activation': qid in act and bool(act[qid]['ts_families']),
            'present_in_queryplan': plan_q[qid] > 0, 'present_in_measurement': timed[qid] > 0,
            'distinct_parameter_instances': len(by_q[qid]),
            'measured_repetitions': f"{timed[qid]} timed executions = {len(variants)} variants x {per_var_q[(variants[0], qid)]} (5 reps x 60 rounds) of the same instance",
            'upstream_mapping': f'{op} ("{upstream_enum.get(op)}") via GenerateQueryWorkLoad.{_iot_getter(op)}' if op in upstream_enum else None,
            'upstream_mapping_status': 'VERIFIED_EXPLICIT_CODE_MAPPING' if op in upstream_enum and cap_ops.get(op) == 1 else 'UNVERIFIED_UPSTREAM_MAPPING',
            'evidence_files': '; '.join(rel(INPUTS[k]) for k in ('iot_query_instances', 'iot_capture_mapping_code', 'iot_upstream_operation_java', 'iot_activation', 'iot_rev3_plans', 'iot_v2_raw')),
            'status': 'MEASURED_SINGLE_INSTANCE' if len(by_q[qid]) == 1 else 'MEASURED_MULTI_INSTANCE'})
        inst.append({'benchmark': 'iot', 'query_id': qid, 'cohort': 'n/a', 'unique_instances': len(by_q[qid]),
                     'instance_hashes': ';'.join(sorted(h[:16] for h in by_q[qid])), 'native_sample_index': q.get('native_sample_index'),
                     'parameter_origin': q.get('parameter_origin'), 'timed_executions_v2_total': timed[qid],
                     'timed_executions_per_variant_v2': per_var_q[(variants[0], qid)], 'timed_executions_v3': 'REUSED_V2',
                     'source': rel(INPUTS['iot_query_instances'])})
    excluded_upstream = sorted(set(upstream_enum) - set(q2op.values()))
    gen = rj(INPUTS['iot_generation_manifest'])
    rows = rc(INPUTS['iot_data_csv'])
    ts = sorted({int(r['timestamp']) for r in rows})
    scale = {'benchmark': 'iot', 'devices_or_hosts_or_stations': len({r['device_id'] for r in rows}),
             'sensors_or_metrics': len({r['sensor_name'] for r in rows}), 'time_points': len(ts),
             'interval': f"{gen['settings']['POINT_STEP'] // 1000} s (POINT_STEP={gen['settings']['POINT_STEP']} ms)",
             'duration': f"{(ts[-1] - ts[0]) / 86400000:.4f} days ({ts[0]} .. {ts[-1]} ms)",
             'logical_records': f"{gen['wide_rows']} wide rows (device,timestamp)", 'metric_cells': len(rows),
             'seed': f"DATA_SEED={gen['settings']['DATA_SEED']}; QUERY_SEED={gen['settings']['QUERY_SEED']}",
             'generator': f"{gen['generator']} @ {gen['java_upstream_commit']} (generateDataMode; DOUBLE only)",
             'data_file_hash': sha(INPUTS['iot_data_csv']), 'data_hash_matches_generation_manifest': sha(INPUTS['iot_data_csv']) == gen['csv_sha256'],
             'classification': 'PILOT_SCALE', 'source_files': f"{rel(INPUTS['iot_data_csv'])}; {rel(INPUTS['iot_generation_manifest'])}"}
    # deployments
    reg = rj(INPUTS['iot_v2_prereg'])
    families = {s['candidate_id']: s['family'] for s in rj(INPUTS['iot_rev2_specs'])}
    comp = {r['deployment_id']: r for r in v3('iot', '05_deployment_vectors.json')}
    v3_ids = set(v3('iot', '06_complete_deployments.json')['complete_ids'])
    v3_hb = [h['deployment_id'] for h in v3('iot', '09_hbench_v3.json')]
    cov = []
    aa_members = {x for p in reg['aa_pairs'] for x in p}
    for v in reg['variants']:
        tables = sorted(v.get('candidates') or [])
        v3id = next((i for i in v3_ids if comp[i]['tables'] == tables), None)
        cov.append({'benchmark': 'iot', 'deployment_id': v['label'], 'v3_deployment_id': v3id, 'tables': '+'.join(tables) or v['label'],
                    'families': '+'.join(sorted({families[t] for t in tables})) if tables else 'BASELINE',
                    'viable_in_v3': v3id is not None, 'in_hbench_v2': v['label'] in reg['hbench_ids_ranked'], 'in_hbench_v3': v3id in v3_hb,
                    'measured_v2': v['label'] in variants, 'measured_v3': 'REUSED_V2' if v3id else 'NOT_IN_V3_SPACE',
                    'baseline': v['kind'] == 'baseline', 'A/A': False,       # IoT V2 has no dedicated replica variant
                    'correctness_passed': oracle_ok[v['label']], 'raw_measurement_exists': v['label'] in variants,
                    'note': '; '.join(x for x in (
                        '' if v3id or v['kind'] == 'baseline' else 'excluded in V3 by D-V3-007 (TS4 serves no chosen route)',
                        ('member of V2 noise-floor pair(s) of DDL-identical deployments: ' + ', '.join('/'.join(p) for p in reg['aa_pairs'] if v['label'] in p))
                        if v['label'] in aa_members else '') if x)})
    ins = {'v2_admissible_space': reg['admissible_space_size'], 'v2_measured_covers': sum(1 for c in cov if c['measured_v2'] and not c['baseline']),
           'v3_viable': len(v3_ids), 'v3_viable_measured': sum(1 for c in cov if c['viable_in_v3'] and c['measured_v2']), 'v3_hbench': len(v3_hb),
           'baselines': sum(1 for c in cov if c['baseline']), 'variants_measured_v2': len(variants)}
    return {'workload': workload, 'instances': inst, 'scale': scale, 'coverage': cov, 'counts': ins,
            'excluded_upstream_operations': excluded_upstream, 'capture_events': len(capture), 'capture_ops': dict(cap_ops),
            'scenario': rj(INPUTS['iot_scenario']), 'a1_manifest': rj(INPUTS['iot_a1_manifest']), 'generation': gen}


def _iot_getter(op):
    m = re.search(rf'case {op}: return generator\.(\w+)\(\)', INPUTS['iot_java_bridge'].read_text())
    return m.group(1) if m else '?'


# ------------------------------------------------------------------------------------------------ PROCESSING: TPCx
def tpcx_probes():
    """Frozen read schedule of one execution, recomputed with the frozen deterministic generator (no Cassandra)."""
    code = ("import sys, json\n"
            f"sys.path.insert(0, {str(REPO / 'methodology')!r})\n"
            "from unified_stage7_v3.adapters import tpcx_iot as T\n"
            "bind, events, expected, make_probe, schedule, digest = T._imp(); W = T.W\n"
            "jobs = schedule(seed_steps=W['seed_steps'], bench_steps=W['bench_steps'], reads=W['read_operations'])\n"
            "ps = [make_probe(W['seed_steps'] + i, j, sensors=W['sensors'], tick_ms=W['tick_ms']) for i, js in sorted(jobs.items()) for j in js]\n"
            "ev = events(stations=W['stations'], sensors=W['sensors'], steps=W['seed_steps'] + W['bench_steps'], tick_ms=W['tick_ms'], pad_bytes=W['pad_bytes'])\n"
            "print(json.dumps({'W': W, 'events': len(ev), 'probes': [{'sensor': p['sensor_name'], 'recent': [p['recent'].start_ms, p['recent'].end_ms],"
            " 'historical': [p['historical'].start_ms, p['historical'].end_ms]} for p in ps]}))\n")
    r = subprocess.run([PY, '-c', code], capture_output=True, text=True, check=True, cwd=REPO)
    return json.loads(r.stdout.strip().splitlines()[-1])


def audit_tpcx():
    man = rc(INPUTS['tpcx_query_manifest'])
    snap = rc(INPUTS['tpcx_stage13_snapshot_manifest'])
    active = {r['query_id'] for r in man}
    sql = sorted(p.stem for p in INPUTS['tpcx_sql_dir'].glob('*.sql'))
    test_src = INPUTS['tpcx_unit_test'].read_text()
    act = {r['query_id']: r for r in rc(INPUTS['tpcx_activation'])}
    qp = rj(INPUTS['tpcx_queryplans']); wp = rj(INPUTS['tpcx_writeplans'])
    specs = rj(INPUTS['tpcx_specs'])
    raw = rc(INPUTS['tpcx_v2_raw'])
    variants = sorted({r['variant'] for r in raw})
    oracle_ok = {v: all(r['oracle_ok'] == 'True' for r in raw if r['variant'] == v) for v in variants}
    per_var = collections.Counter(r['variant'] for r in raw)
    vs = {r['variant']: r for r in rc(INPUTS['tpcx_v2_variant_summary'])}
    pr = tpcx_probes()
    uniq = collections.Counter(phash(p) for p in pr['probes'])
    sensors = collections.Counter(p['sensor'] for p in pr['probes'])
    W = pr['W']
    workload = []
    for q in sql:
        in_wl = q in active
        row = {'benchmark': 'tpcx_iot', 'query_id': q, 'query_name': next((r['query_name'] for r in man if r['query_id'] == q), ''),
               'operation': next((r['operation'] for r in man if r['query_id'] == q), 'SELECT (aggregate template)'),
               'present_in_frozen_workload': in_wl, 'present_in_activation': q in act,
               'present_in_queryplan': any(p['query_id'] == q for p in qp) or any(p['query_id'] == q for p in wp),
               'present_in_measurement': False, 'distinct_parameter_instances': None, 'measured_repetitions': None,
               'upstream_mapping': next((r['official_workload_operation'] for r in man if r['query_id'] == q), None),
               'upstream_mapping_status': next((f"{r['predicate_confidence']} (research adaptation; kit binding not verified)" for r in man if r['query_id'] == q),
                                               'NOT_PART_OF_FROZEN_WORKLOAD'),
               'evidence_files': f"{rel(INPUTS['tpcx_query_manifest'])}; {rel(INPUTS['tpcx_stage13_snapshot_manifest'])}; {rel(INPUTS['tpcx_sql_dir'] / (q + '.sql'))}"}
        if q == 'Q_READ_2_WINDOWS':
            row.update(present_in_measurement=True, distinct_parameter_instances=len(uniq),
                       measured_repetitions=f"{len(raw)} timed reads = {len(variants)} variants x {per_var[variants[0]]} (5 reps x {W['read_operations']} reads); each unique probe executed once per rep",
                       status='MEASURED_MULTI_INSTANCE')
        elif q == 'Q_INGEST':
            row.update(present_in_measurement=all(float(vs[v]['ingest_eps_mean']) > 0 for v in variants),
                       distinct_parameter_instances=pr['events'],
                       measured_repetitions=f"{pr['events']} events per execution (130 seed + 500 bench steps x 2 stations x 3 sensors), 5 reps per variant; measured as ingest throughput",
                       status='MEASURED_AS_INGESTION_THROUGHPUT')
        else:
            used_in_test = q in test_src and 'aggregate_templates' in test_src
            row.update(status='NOT_ACTIVE: alternative aggregate_templates variant (source SECONDARY_ACADEMIC), referenced only by unit test'
                       if used_in_test else 'NOT_ACTIVE: file present, not referenced by the frozen workload')
            row['evidence_files'] += f"; {rel(INPUTS['tpcx_unit_test'])}"
        workload.append(row)
    inst = [{'benchmark': 'tpcx_iot', 'query_id': 'Q_READ_2_WINDOWS', 'cohort': 'n/a', 'unique_instances': len(uniq),
             'instance_hashes': f'{len(uniq)} distinct (sensor, recent window, historical window) probes; max duplication {max(uniq.values())}',
             'native_sample_index': None, 'parameter_origin': 'frozen deterministic schedule (stage91 make_probe/schedule_by_step), sensors '
             + ', '.join(f'{k}={v}' for k, v in sorted(sensors.items())),
             'timed_executions_v2_total': len(raw), 'timed_executions_per_variant_v2': per_var[variants[0]], 'timed_executions_v3': 'REUSED_V2',
             'source': 'tpcx_iot/v2_protocolo_v1/frozen_design/methodology/tpcx_iot/stage91/experiment.py'},
            {'benchmark': 'tpcx_iot', 'query_id': 'Q_INGEST', 'cohort': 'n/a', 'unique_instances': pr['events'],
             'instance_hashes': 'one event per (station, sensor, step)', 'native_sample_index': None, 'parameter_origin': 'deterministic generator events()',
             'timed_executions_v2_total': f"{pr['events']} events x 5 reps x {len(variants)} variants (throughput)", 'timed_executions_per_variant_v2': None,
             'timed_executions_v3': 'REUSED_V2', 'source': 'tpcx_iot/v2_protocolo_v1/frozen_design/methodology/tpcx_iot/stage9/experiment.py'}]
    scale = {'benchmark': 'tpcx_iot', 'devices_or_hosts_or_stations': W['stations'], 'sensors_or_metrics': W['sensors'],
             'time_points': W['seed_steps'] + W['bench_steps'], 'interval': f"{W['tick_ms'] // 1000} s tick", 'duration': f"{W['seed_steps'] + W['bench_steps']} s",
             'logical_records': f"{pr['events']} events per execution ({W['pad_bytes']} B padding)", 'metric_cells': pr['events'],
             'seed': 'deterministic (no RNG seed; hash-based probe placement)', 'generator': 'in-project deterministic generator (stage9/experiment.py events()); TPCx-IoT kit not used',
             'data_file_hash': 'n/a (generated in memory per execution)', 'data_hash_matches_generation_manifest': None, 'classification': 'PILOT_SCALE',
             'source_files': 'methodology/unified_stage7_v3/adapters/tpcx_iot.py (W); tpcx_iot/v2_protocolo_v1/tpcx_v1/common_paths.py (WORKLOAD)'}
    reg = rj(INPUTS['tpcx_v2_prereg'])
    space = rj(INPUTS['tpcx_stage8_space'])
    fam = {s['candidate_id']: s['family'] for s in specs}
    v3_ids = set(v3('tpcx_iot', '06_complete_deployments.json')['complete_ids'])
    v3_hb = [h['deployment_id'] for h in v3('tpcx_iot', '09_hbench_v3.json')]
    aa = {x for p in reg['aa_pairs'] for x in p}
    cov = []
    for v in reg['variants']:
        cov.append({'benchmark': 'tpcx_iot', 'deployment_id': v['label'], 'v3_deployment_id': v['label'] if v['label'] in v3_ids else None,
                    'tables': '+'.join(v['tables']), 'families': '+'.join(sorted({fam.get(t, 'BASELINE') for t in v['tables']})),
                    'viable_in_v3': v['label'] in v3_ids, 'in_hbench_v2': v['label'] in reg['hbench_ids_ranked'], 'in_hbench_v3': v['label'] in v3_hb,
                    'measured_v2': v['label'] in variants, 'measured_v3': 'REUSED_V2' if v['label'] in v3_ids else 'n/a',
                    'baseline': v['label'].startswith('b_'),
                    'A/A': v['kind'] == 'aa_replica', 'correctness_passed': oracle_ok.get(v['label'], False),
                    'raw_measurement_exists': v['label'] in variants, 'note': ''})
    ins = {'stage8_complete_space': len(space), 'v2_hbench': len(rj(INPUTS['tpcx_stage8_hbench'])), 'v3_viable': len(v3_ids),
           'v3_viable_measured': sum(1 for c in cov if c['deployment_id'] in v3_ids and c['measured_v2']),
           'v3_hbench': len(v3_hb), 'variants_measured_v2': len(variants), 'specs': len(specs), 'queryplans': len(qp), 'writeplans': len(wp),
           'activation_rows': len(act), 'sql_files': len(sql), 'active_queries': sorted(active), 'snapshot_manifest_equals_inputs': snap == man}
    return {'workload': workload, 'instances': inst, 'scale': scale, 'coverage': cov, 'counts': ins}


# ------------------------------------------------------------------------------------------------ PROCESSING: TSBS
def tsbs_v2_space():
    code = ("import sys, json\n"
            f"sys.path[:0] = [{str(TSBS / 'v2_protocolo_v1/tsbs_v1')!r}, {str(TSBS_D)!r}]\n"
            "from freeze import admissible\n"
            "print(json.dumps([{'deployment_id': d['deployment_id'], 'tables': sorted(d['candidate_ids']), 'profile': d['profile']} for d in admissible()]))\n")
    r = subprocess.run([PY, '-c', code], capture_output=True, text=True, check=True, cwd=REPO)
    return json.loads(r.stdout.strip().splitlines()[-1])


def tsbs_upstream_templates():
    src = INPUTS['tsbs_upstream_main_go'].read_text()
    block = src.split('"devops": {', 1)[1].split('},', 1)[0]
    labels = {'LabelSingleGroupby': 'single-groupby', 'LabelMaxAll': 'cpu-max-all', 'LabelDoubleGroupby': 'double-groupby',
              'LabelGroupbyOrderbyLimit': 'groupby-orderby-limit', 'LabelHighCPU': 'high-cpu', 'LabelLastpoint': 'lastpoint'}
    out = []
    for m in re.finditer(r'devops\.(Label\w+)(?:\s*\+\s*"([^"]+)")?\s*:', block):
        out.append(labels[m.group(1)] + (m.group(2) or ''))
    use_cases = re.findall(r'^\t"([a-z-]+)": \{', src, re.M) + re.findall(r'useCaseMatrix\["([a-z-]+)"\] = ', src)
    cpu_only_alias = 'useCaseMatrix["cpu-only"] = useCaseMatrix["devops"]' in src
    return out, sorted(set(use_cases)), cpu_only_alias


def audit_tsbs():
    man = rc(INPUTS['tsbs_query_manifest'])
    inst = rj(INPUTS['tsbs_instances'])
    act = {r['query_id']: r for r in rc(INPUTS['tsbs_activation'])}
    plans = rj(INPUTS['tsbs_queryplans'])
    plan_q = collections.Counter(p['query_id'] for p in plans)
    raw2 = rc(INPUTS['tsbs_v2_raw']); raw3 = rc(INPUTS['tsbs_v3_raw'])
    up, use_cases, alias = tsbs_upstream_templates()
    by_t = collections.defaultdict(set); by_tc = collections.defaultdict(set)
    for i in inst:
        h = phash(i['params'])
        by_t[i['query_id']].add(h); by_tc[(i['query_id'], i['cohort'])].add(h)
    keys_per = collections.Counter((i['query_id'], i['cohort']) for i in inst)
    t3 = collections.Counter(r['instance_id'] for r in raw3)
    v3_var = {r['variant'] for r in raw3}; v2_var = {r['variant'] for r in raw2}
    t3_q = collections.Counter(r['instance_id'][2:5] for r in raw3)
    t2_q = collections.Counter(r['query_id'][1:] for r in raw2)
    workload, rows_inst = [], []
    for r in man:
        q = r['query_id']
        workload.append({'benchmark': 'tsbs', 'query_id': q, 'query_name': r['query_name'], 'operation': r['kind'],
                         'present_in_frozen_workload': True, 'present_in_activation': q in act and act[q]['active_families'] not in ('', '[]'),
                         'present_in_queryplan': plan_q[q] > 0, 'present_in_measurement': t3_q[q] > 0 and t2_q[q] > 0,
                         'distinct_parameter_instances': len(by_t[q]),
                         'measured_repetitions': (f"V3: {t3_q[q]} timed = {len(v3_var)} variants x 6 instance keys x 20 executions; "
                                                  f"V2: {t2_q[q]} timed ({len(v2_var)} variants)"),
                         'upstream_mapping': f"tsbs_generate_queries devops/cpu-only '{r['query_name']}'",
                         'upstream_mapping_status': 'VERIFIED_UPSTREAM_TEMPLATE_NAME' if r['query_name'] in up else 'UNVERIFIED_UPSTREAM_MAPPING',
                         'evidence_files': f"{rel(INPUTS['tsbs_query_manifest'])}; {rel(INPUTS['tsbs_instances'])}; {rel(INPUTS['tsbs_upstream_main_go'])}; "
                                           f"{rel(INPUTS['tsbs_activation'])}; {rel(INPUTS['tsbs_queryplans'])}; {rel(INPUTS['tsbs_v3_raw'])}",
                         'status': 'MEASURED_SINGLE_INSTANCE (template has no free parameter)' if len(by_t[q]) == 1 else 'MEASURED_MULTI_INSTANCE'})
        for coh in ('natural', 'aligned'):
            rows_inst.append({'benchmark': 'tsbs', 'query_id': q, 'cohort': coh, 'unique_instances': len(by_tc[(q, coh)]),
                              'instance_keys': keys_per[(q, coh)], 'instance_hashes': ';'.join(sorted(h[:16] for h in by_tc[(q, coh)])),
                              'native_sample_index': None, 'parameter_origin': 'in-project generator stage9/instances.generate_instances (seed 20261118), not tsbs_generate_queries',
                              'timed_executions_v2_total': sum(v for k, v in collections.Counter(r['query_id'] for r in raw2).items() if k == ('N' if coh == 'natural' else 'A') + q),
                              'timed_executions_per_variant_v2': None,
                              'timed_executions_v3': sum(t3[k] for k in t3 if k.startswith(('N_' if coh == 'natural' else 'A_') + q + '_')),
                              'source': rel(INPUTS['tsbs_instances'])})
    gen = rj(INPUTS['tsbs_generation']) if INPUTS['tsbs_generation'].exists() else {}
    reg2 = rj(INPUTS['tsbs_v2_prereg'])
    d = reg2['data']
    scale = {'benchmark': 'tsbs', 'devices_or_hosts_or_stations': d['hosts'], 'sensors_or_metrics': d['metric_cells'] // d['observations'],
             'time_points': d['observations'] // d['hosts'], 'interval': d['generator']['log_interval'],
             'duration': f"{d['generator']['timestamp_start']} .. {d['generator']['timestamp_end']} (36 h)",
             'logical_records': f"{d['observations']} observations", 'metric_cells': d['metric_cells'], 'seed': d['generator']['seed'],
             'generator': f"official tsbs_generate_data @ {d['tsbs_commit']} (use-case {d['generator']['use_case']}, scale {d['generator']['scale']})",
             'data_file_hash': sha(INPUTS['tsbs_data']), 'data_hash_matches_generation_manifest': sha(INPUTS['tsbs_data']) == d['sha256'],
             'classification': 'PILOT_SCALE', 'source_files': f"{rel(INPUTS['tsbs_data'])}; {rel(INPUTS['tsbs_v2_prereg'])}; {rel(INPUTS['tsbs_build_info'])}"}
    # deployments
    v2space = tsbs_v2_space()
    hreg = rj(INPUTS['tsbs_v3_harness_registration'])
    v3_ids = set(v3('tsbs', '06_complete_deployments.json')['complete_ids'])
    v3_hb = [h['deployment_id'] for h in v3('tsbs', '09_hbench_v3.json')]
    vec = {r['deployment_id']: r for r in v3('tsbs', '05_deployment_vectors.json')}
    fam = {s['candidate_id']: s['family'] for s in rj(INPUTS['tsbs_specs'])}
    ok3 = {v: all(r['oracle_ok'] == 'True' for r in raw3 if r['variant'] == v) for v in v3_var}
    ok2 = {v: all(r['oracle_ok'] == 'True' for r in raw2 if r['variant'] == v) for v in v2_var}
    v2_by_tables = collections.defaultdict(list)
    for x in v2space:
        v2_by_tables['+'.join(x['tables'])].append(x)
    cov = []
    for v in hreg['variants']:
        did = v.get('v3_deployment_id')
        tables = '+'.join(sorted(v['candidates']))
        v2m = [x['deployment_id'] for x in v2_by_tables.get(tables, []) if x['deployment_id'] in v2_var]
        cov.append({'benchmark': 'tsbs', 'deployment_id': v['label'], 'v3_deployment_id': did, 'tables': tables,
                    'families': '+'.join(sorted({fam.get(t, 'BASELINE') for t in v['candidates']})),
                    'viable_in_v3': did in v3_ids, 'in_hbench_v2': bool(set(x['deployment_id'] for x in v2_by_tables.get(tables, [])) & set(reg2['hbench_ids_ranked'])),
                    'in_hbench_v3': did in v3_hb, 'measured_v2': bool(v2m) or (v['kind'] == 'baseline' and 'B_tsbs_series_bigint' in v2_var),
                    'measured_v3': v['label'] in v3_var, 'baseline': v['kind'] == 'baseline', 'A/A': v['kind'] == 'aa_replica',
                    'correctness_passed': ok3.get(v['label'], False), 'raw_measurement_exists': v['label'] in v3_var,
                    'note': (f"V2 variants with same tables: {','.join(v2m)}" if v2m else '')})
    for tables, xs in sorted(v2_by_tables.items()):           # V2-only admissible deployments (profile duplicates)
        for x in xs:
            if not any(c['tables'] == tables for c in cov if c['viable_in_v3']) or x['profile'] == 'conservative':
                cov.append({'benchmark': 'tsbs', 'deployment_id': x['deployment_id'], 'v3_deployment_id': None, 'tables': tables,
                            'families': '+'.join(sorted({fam.get(t) for t in x['tables']})), 'viable_in_v3': False,
                            'in_hbench_v2': x['deployment_id'] in reg2['hbench_ids_ranked'], 'in_hbench_v3': False,
                            'measured_v2': x['deployment_id'] in v2_var, 'measured_v3': False, 'baseline': False, 'A/A': False,
                            'correctness_passed': ok2.get(x['deployment_id']) if x['deployment_id'] in v2_var else None,
                            'raw_measurement_exists': x['deployment_id'] in v2_var,
                            'note': f"V2 profile {x['profile']} (V3 has no profiles: per-instance runtime guard instead)"})
    ins = {'templates': len(man), 'instances_total': len(inst), 'instance_keys_per_template_cohort': sorted(set(keys_per.values())),
           'unique_param_objects_per_template': {q: len(s) for q, s in sorted(by_t.items())},
           'unique_template_param_pairs': sum(len(s) for s in by_t.values()), 'unique_param_objects_global': len({phash(i['params']) for i in inst}),
           'upstream_cpu_only_templates': up, 'upstream_use_cases': use_cases, 'cpu_only_is_devops_alias': alias,
           'templates_equal_upstream_cpu_only': sorted(r['query_name'] for r in man) == sorted(up),
           'v2_admissible_space': len(v2space), 'v2_profiles': dict(collections.Counter(x['profile'] for x in v2space)),
           'v2_variants_measured': len(v2_var), 'v3_viable': len(v3_ids), 'v3_hbench': len(v3_hb), 'v3_variants_measured': len(v3_var),
           'v3_viable_measured': sum(1 for c in cov if c['viable_in_v3'] and c['measured_v3'] and not c['A/A']),
           'v3_raw_rows': len(raw3), 'v2_raw_rows': len(raw2), 'v3_isolation_all_passed': all(r['isolation_guard']['passed'] for r in rj(INPUTS['tsbs_v3_manifest'])['repetitions']),
           'v3_repetitions': len(rj(INPUTS['tsbs_v3_manifest'])['repetitions'])}
    return {'workload': workload, 'instances': rows_inst, 'scale': scale, 'coverage': cov, 'counts': ins}


# ------------------------------------------------------------------------------------------------ freeze verification
def freezes():
    out = {}
    code = ("import sys, json\n"
            f"sys.path.insert(0, {str(REPO / 'methodology')!r})\n"
            "from unified_stage7_v3 import freeze as F\n"
            "res = {}\n"
            "for b in ('iot', 'tpcx_iot', 'tsbs'):\n"
            "    try:\n        F.verify(b, rerun=False); F.verify_prereg(b); res[b] = 'VERIFIED'\n"
            "    except SystemExit as e:\n        res[b] = f'ABORT: {e}'\n"
            "print(json.dumps(res))\n")
    r = subprocess.run([PY, '-c', code], capture_output=True, text=True, cwd=REPO)
    verdict = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {}
    att = rj(REPO / 'methodology/unified_stage7_v3/RELOCATION_ATTESTATION.json')
    for b, d in BENCH.items():
        fz = d / 'v3_unified/prebenchmark/FROZEN.sha256'
        rec = rj(fz)
        pre = rj(d / 'v3_unified/PREREGISTRATION_V3.json')
        out[b] = {'frozen_file': rel(fz), 'frozen_utc': rec['frozen_utc'], 'parseable': True,
                  'sections': sorted(k for k in rec if isinstance(rec[k], dict)), 'n_hashes': sum(len(v) for v in rec.values() if isinstance(v, dict)),
                  'preregistration': rel(d / 'v3_unified/PREREGISTRATION_V3.json'), 'preregistration_sha256_matches': sha(d / 'v3_unified/PREREGISTRATION_V3.json') == rec['preregistration_sha256'],
                  'hbench_v3': pre['hbench_v3_ranked'], 'hbench_path': rel(d / 'v3_unified/prebenchmark/09_hbench_v3.json'),
                  'measurement_decision': pre['measurement_decision'], 'verify_result_offline': verdict.get(b, 'NOT_RUN'),
                  'relocation_attestation': {'all_checks_passed': att['ALL_CHECKS_PASSED'], **{k: att['benchmarks'][b][k] for k in ('frozen_files_identical', 'stage7_8_rerun_identical')}},
                  'v2_preregistration': rel(next((d / 'v2_protocolo_v1').glob('PREREGISTRATION_*_V1.json')))}
    return out


# ------------------------------------------------------------------------------------------------ static judgements (evidence-backed)
def fidelity(iot, tpcx, tsbs):
    return {
        'iot': {'official_source': 'YES - thulab/iot-benchmark @ 62e0dc100e56443978c8b4c66472b1d8a7ef0238',
                'official_generator': 'YES (data): generateDataMode of the pinned commit; CSV hash equals the generation manifest',
                'official_query_semantics': ('PARTIAL: parameter objects sampled from the official GenerateQueryWorkLoad Java API (1 sample per operation, '
                                             'QUERY_SEED 531107), then translated to Cassandra; "dialect SQL equivalence not independently verified" '
                                             '(query_instances_pilot.json correctness_status); native_query_seed_replayed=false (A1 manifest)'),
                'custom_cassandra_adapter': 'YES (SchemaLens Cassandra tables TS0/TS2/TS4 + reference table; iot_v1/measure.py)',
                'custom_fixed_query_replay': 'YES: the same 12 parameter objects are replayed 300 times per variant',
                'upstream_use_case_subset': (f"12 of 15 upstream Operation values; excluded: {', '.join(iot['excluded_upstream_operations'])}; "
                                             'DOUBLE-only data (INSERT_DATATYPE_PROPORTION 0:0:0:0:1:...); table dialect'),
                'research_adaptation': 'YES', 'certified_benchmark': 'NOT_APPLICABLE (IoT-Benchmark has no certification)',
                'classification': 'OFFICIAL_KIT_ADAPTED'},
        'tpcx_iot': {'official_source': 'NO - the TPCx-IoT kit is not used; Stage 1-3 workload hypothesis "sensor-name-only / raw_read"',
                     'official_generator': 'NO - in-project deterministic generator (stage9/experiment.py events())',
                     'official_query_semantics': 'NO/UNVERIFIED - Q_READ_2_WINDOWS predicate_confidence=ASSUMPTION_TO_VERIFY_IN_KIT (query_manifest.csv)',
                     'custom_cassandra_adapter': 'YES (stage9 CQL driver, SQLite outbox)', 'custom_fixed_query_replay': 'YES (frozen probe schedule)',
                     'upstream_use_case_subset': 'research adaptation of one ingest + one two-window read', 'research_adaptation': 'YES',
                     'certified_benchmark': 'NO - repository states it "must not be represented as compliant TPCx-IoT 2.1.2"',
                     'classification': 'RESEARCH_REIMPLEMENTATION'},
        'tsbs': {'official_source': 'YES - timescale/tsbs @ 8323e59c74027b108f4ad5ec5d3e498b0101a02e',
                 'official_generator': 'YES (data): tsbs_generate_data built from the pinned module (tsbs_build_info.txt), series_bigint -> series_double lossless adapter',
                 'official_query_semantics': ('PARTIAL: the 16 template names/definitions are the official cpu-only/devops set, but query instances come from the '
                                              'in-project generator (stage9/instances.py) and are executed as SchemaLens CQL plans; tsbs_generate_queries is not used'),
                 'custom_cassandra_adapter': 'YES (SchemaLens tables + original series_bigint baseline)', 'custom_fixed_query_replay': 'YES (96 frozen instance keys)',
                 'upstream_use_case_subset': (f"selected_upstream_use_case = cpu-only; upstream use cases at the commit: {', '.join(tsbs['counts']['upstream_use_cases'])} "
                                              '(cpu-only is an alias of devops queries); iot use case not used'),
                 'research_adaptation': 'YES (Cassandra target, instance generator, oracle)', 'certified_benchmark': 'NOT_APPLICABLE',
                 'classification': 'OFFICIAL_KIT_ADAPTED'},
    }


GAPS = [
    ('iot', 'GAP_QUERY_INSTANCE_DIVERSITY', 'HIGH', '1 parameter object per class (12 total, native_sample_index 0); 300 timed executions repeat it',
     'query_instances_pilot.json; evidence/iot_campaignB_native_queries.jsonl (12 events)', 'Capture N>1 samples per Operation with the same bridge (repetitions arg)', 'SAFE_WITHOUT_REACTIVATION'),
    ('iot', 'GAP_DATA_SCALE_ONLY', 'HIGH', '9 devices x 2 sensors x 3000 points (54 000 cells, 20.8 days)', 'control_b/manifest.json', 'Increase DEVICE_NUMBER/LOOP with the same generator and query semantics', 'SAFE_WITHOUT_REACTIVATION'),
    ('iot', 'GAP_UPSTREAM_WORKLOAD_SCOPE', 'MEDIUM', 'INGESTION, VERIFICATION_QUERY, DEVICE_QUERY excluded; DOUBLE-only data; no measured operation mix', 'SchemaLensQueryCapture.java; iot_benchmark_pilot.properties',
     'Adding INGESTION/DEVICE_QUERY as workload classes or other data types', 'REQUIRES_SCHEMA_REACTIVATION'),
    ('iot', 'GAP_CORRECTNESS_VALIDATION', 'MEDIUM', 'Oracle = pipeline logical evaluator (source_oracle) over source rows; equivalence to IoTDB table-dialect SQL not verified',
     'native_reference_v3.py; query_instances_pilot.json correctness_status', 'Validate oracle against IoTDB/official SQL semantics', 'SAFE_WITHOUT_REACTIVATION'),
    ('iot', 'GAP_PROVENANCE', 'LOW', 'Query capture JSONL and upstream Java checkout live outside the repository (copied now to step01_audit/evidence/)',
     'schemalens_rev3_new_java_B_20261105_193618/java_work', 'Version capture + generation config with the benchmark', 'SAFE_WITHOUT_REACTIVATION'),
    ('tpcx_iot', 'GAP_UPSTREAM_FIDELITY', 'HIGH', 'TPCx-IoT kit not used; research adaptation; read predicate ASSUMPTION_TO_VERIFY_IN_KIT', 'query_manifest.csv; tpcx_iot/original/README.md',
     'Bind to the official kit workload/semantics', 'REQUIRES_SCHEMA_REACTIVATION'),
    ('tpcx_iot', 'GAP_DATA_SCALE_ONLY', 'HIGH', '2 stations x 3 sensors, 630 s, 3 780 events per execution', 'adapters/tpcx_iot.py W; tpcx_v1/common_paths.py',
     'More stations/sensors/steps with the same two queries', 'SAFE_WITHOUT_REACTIVATION'),
    ('tpcx_iot', 'GAP_QUERY_INSTANCE_DIVERSITY', 'LOW', '120 distinct probes per execution but only 3 sensors (40 each); fixed schedule replayed in every repetition',
     'stage91/experiment.py make_probe', 'More reads/sensors in the same schedule generator', 'SAFE_WITHOUT_REACTIVATION'),
    ('tpcx_iot', 'GAP_PROVENANCE', 'LOW', 'Q_READ_AVG/COUNT/MIN/MAX.sql present in inputs/workload/sql but NOT in the frozen workload (alternative aggregate_templates variant, unit test only)',
     'query_manifest.csv; tests/test_tpcx_iot.py', 'Document or move the alternative templates; activating them would add query classes', 'REQUIRES_SCHEMA_REACTIVATION'),
    ('tsbs', 'GAP_DATA_SCALE_ONLY', 'HIGH', '40 hosts, 600 s interval, 36 h (8 640 observations, 86 400 cells); upstream default scale much larger',
     'PREREGISTRATION_TSBS_V1.json data', 'Larger --scale / longer period / shorter --log-interval with the same 16 templates', 'SAFE_WITHOUT_REACTIVATION'),
    ('tsbs', 'GAP_QUERY_INSTANCE_DIVERSITY', 'MEDIUM', '3 instances per template per cohort (6 per template; lastpoint 1 unique); each executed 20x per variant',
     'data/query_instances.json', 'Generate more instances with the same template semantics (prefer official tsbs_generate_queries parameters)', 'SAFE_WITHOUT_REACTIVATION'),
    ('tsbs', 'GAP_UPSTREAM_WORKLOAD_SCOPE', 'MEDIUM', 'Only the cpu-only use case (TSBS also defines devops and iot); devops shares the same 16 query types but a different data model (9 measurements)',
     'evidence/tsbs_upstream_8323e59c_cmd_tsbs_generate_queries_main.go', 'Changing the use case (devops data / iot)', 'REQUIRES_SCHEMA_REACTIVATION'),
    ('tsbs', 'GAP_UPSTREAM_FIDELITY', 'LOW', 'Instances generated in-project, not by tsbs_generate_queries; semantics checked by an independent in-repo oracle',
     'stage9/instances.py; tsbs_v1/oracle.py', 'Replay instances emitted by tsbs_generate_queries for the same templates', 'SAFE_WITHOUT_REACTIVATION'),
    ('tsbs', 'GAP_DEPLOYMENT_MEASUREMENT', 'LOW', 'V2 space (26 = 2 conservative + 24 conditional) only 10 covers measured in V2; V3 then measured all 24 V3-viable deployments',
     'tsbs_v1/freeze.py admissible(); PREREGISTRATION_TSBS_V1.json', 'none needed for V3 (full)', 'SAFE_WITHOUT_REACTIVATION'),
]


# ------------------------------------------------------------------------------------------------ OUTPUTS
def repo_state(controls):
    git = lambda *a: subprocess.run(['git', *a], cwd=REPO, capture_output=True, text=True).stdout.strip()
    return {'audited_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'commit': git('rev-parse', 'HEAD'), 'branch': git('branch', '--show-current'),
            'base_branch': 'reorg/estrutura-reprodutivel', 'base_commit': git('rev-parse', 'reorg/estrutura-reprodutivel'),
            'origin_base_commit': git('rev-parse', 'origin/reorg/estrutura-reprodutivel'),
            'git_status_porcelain_excluding_audit_area': [l for l in git('status', '--porcelain').splitlines() if 'scales_benchmarks/' not in l],
            'reproduction_controls': controls, 'cassandra_started': False, 'benchmark_runner_called': False}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--controls', default=str(HERE / 'reproduction_controls.json'))
    ap.add_argument('--out', default=str(HERE))
    a = ap.parse_args(argv)
    out = Path(a.out)
    missing = [k for k, p in INPUTS.items() if not Path(p).exists()]
    if missing:
        raise SystemExit(f'missing inputs: {missing}')
    controls = rj(a.controls) if Path(a.controls).exists() else None
    iot, tpcx, tsbs = audit_iot(), audit_tpcx(), audit_tsbs()
    dump(out / '01_repository_state.json', repo_state(controls))
    inv = [
        {'benchmark': 'iot', 'upstream_project': 'thulab/iot-benchmark', 'upstream_version_or_commit': iot['generation']['java_upstream_commit'],
         'selected_use_case': 'IoTDB table dialect, 12 query operations (Q1-Q12), DOUBLE sensors', 'generator_type': 'official Java generateDataMode + GenerateQueryWorkLoad sample',
         'original_experiment_path': 'iot_benchmark/original', 'v2_path': 'iot_benchmark/v2_protocolo_v1', 'v3_path': 'iot_benchmark/v3_unified',
         'frozen_workload_path': rel(INPUTS['iot_query_instances']), 'activation_path': rel(INPUTS['iot_activation']),
         'hbench_path': 'iot_benchmark/v3_unified/prebenchmark/09_hbench_v3.json', 'measurement_path': rel(INPUTS['iot_v2_raw']),
         'oracle_path': 'iot_benchmark/v2_protocolo_v1/frozen_design_B/SchemaLens_Native_Reference_V3_Addon/iot_pipeline/native_reference_v3.py (source_oracle)'},
        {'benchmark': 'tpcx_iot', 'upstream_project': 'TPCx-IoT (TPC) - kit NOT used', 'upstream_version_or_commit': 'n/a (spec 2.1.2 referenced, not bound)',
         'selected_use_case': 'research adaptation: Q_INGEST + Q_READ_2_WINDOWS (sensor-name-only / raw_read)', 'generator_type': 'in-project deterministic generator',
         'original_experiment_path': 'tpcx_iot/original', 'v2_path': 'tpcx_iot/v2_protocolo_v1', 'v3_path': 'tpcx_iot/v3_unified',
         'frozen_workload_path': rel(INPUTS['tpcx_query_manifest']), 'activation_path': rel(INPUTS['tpcx_activation']),
         'hbench_path': 'tpcx_iot/v3_unified/prebenchmark/09_hbench_v3.json', 'measurement_path': rel(INPUTS['tpcx_v2_raw']),
         'oracle_path': 'tpcx_iot/v2_protocolo_v1/frozen_design/methodology/tpcx_iot/stage91/experiment.py (expected_rows_from_watermark)'},
        {'benchmark': 'tsbs', 'upstream_project': 'timescale/tsbs', 'upstream_version_or_commit': '8323e59c74027b108f4ad5ec5d3e498b0101a02e',
         'selected_use_case': 'cpu-only', 'generator_type': 'official tsbs_generate_data (Go) + in-project query instance generator',
         'original_experiment_path': 'tsbs/original', 'v2_path': 'tsbs/v2_protocolo_v1', 'v3_path': 'tsbs/v3_unified',
         'frozen_workload_path': f"{rel(INPUTS['tsbs_query_manifest'])}; {rel(INPUTS['tsbs_instances'])}", 'activation_path': rel(INPUTS['tsbs_activation']),
         'hbench_path': 'tsbs/v3_unified/prebenchmark/09_hbench_v3.json', 'measurement_path': rel(INPUTS['tsbs_v3_raw']),
         'oracle_path': 'tsbs/v2_protocolo_v1/tsbs_v1/oracle.py (independent, no planner/runtime imports)'}]
    write_csv(out / '02_benchmark_inventory.csv', inv)
    write_csv(out / '03_workload_completeness.csv', iot['workload'] + tpcx['workload'] + tsbs['workload'])
    write_csv(out / '04_query_instance_inventory.csv', iot['instances'] + tpcx['instances'] + tsbs['instances'])
    write_csv(out / '05_data_scale_inventory.csv', [iot['scale'], tpcx['scale'], tsbs['scale']])
    write_csv(out / '06_candidate_measurement_coverage.csv', iot['coverage'] + tpcx['coverage'] + tsbs['coverage'])
    fid = fidelity(iot, tpcx, tsbs)
    dump(out / '07_upstream_fidelity.json', fid)
    fz = freezes()
    dump(out / '08_freeze_verification.json', fz)
    write_csv(out / '09_gaps_and_risks.csv', [dict(zip(('benchmark', 'gap_class', 'severity', 'finding', 'evidence', 'possible_correction', 'correction_class'), g)) for g in GAPS])
    summary = {
        'iot': {'upstream_source_fidelity': fid['iot']['classification'], 'workload_class_coverage': 'FULL_FROZEN_WORKLOAD',
                'upstream_workload_scope': 'SUBSET_OF_UPSTREAM_PROFILE', 'query_instance_coverage': {'classes': 12, 'unique_instances_per_class': 1, 'timed_executions_per_class_per_variant': 300},
                'data_scale_status': 'PILOT_SCALE', 'candidate_space_coverage': 'FULL_VIABLE_SPACE_KNOWN', 'measurement_coverage': 'FULL_VIABLE_SPACE_MEASURED',
                'correctness_status': 'INTERNAL_ORACLE', 'full_relative_to_frozen_schemalens_workload': True, 'full_relative_to_upstream_benchmark': False,
                'counts': iot['counts']},
        'tpcx_iot': {'upstream_source_fidelity': fid['tpcx_iot']['classification'], 'workload_class_coverage': 'FULL_FROZEN_WORKLOAD',
                     'upstream_workload_scope': 'RESEARCH_ADAPTATION', 'query_instance_coverage': {'classes': 2, 'Q_READ_2_WINDOWS_unique_probes': tpcx['instances'][0]['unique_instances'],
                                                                                                'Q_INGEST_events_per_execution': tpcx['instances'][1]['unique_instances'], 'repetitions': 5},
                     'data_scale_status': 'PILOT_SCALE', 'candidate_space_coverage': 'FULL_VIABLE_SPACE_KNOWN', 'measurement_coverage': 'FULL_VIABLE_SPACE_MEASURED',
                     'correctness_status': 'INDEPENDENT_ORACLE', 'full_relative_to_frozen_schemalens_workload': True, 'full_relative_to_upstream_benchmark': False,
                     'counts': tpcx['counts']},
        'tsbs': {'upstream_source_fidelity': fid['tsbs']['classification'], 'workload_class_coverage': 'FULL_FROZEN_WORKLOAD',
                 'upstream_workload_scope': 'FULL_SELECTED_UPSTREAM_PROFILE' if tsbs['counts']['templates_equal_upstream_cpu_only'] else 'SUBSET_OF_UPSTREAM_PROFILE',
                 'upstream_profile_label': 'FULL_SELECTED_CPU_ONLY_PROFILE' if tsbs['counts']['templates_equal_upstream_cpu_only'] else None,
                 'query_instance_coverage': {'templates': 16, 'instance_keys': 96, 'unique_template_param_pairs': tsbs['counts']['unique_template_param_pairs'],
                                             'executions_per_instance_key_per_variant_v3': 20},
                 'data_scale_status': 'PILOT_SCALE', 'candidate_space_coverage': 'FULL_VIABLE_SPACE_KNOWN', 'measurement_coverage': 'FULL_VIABLE_SPACE_MEASURED',
                 'correctness_status': 'INDEPENDENT_ORACLE', 'full_relative_to_frozen_schemalens_workload': True, 'full_relative_to_upstream_benchmark': False,
                 'selected_upstream_use_case': 'cpu-only', 'counts': tsbs['counts']},
        'freeze_status': {b: v['verify_result_offline'] for b, v in fz.items()},
        'step': 'SCALES_BENCHMARKS STEP 1 OF 8', 'progress': '12.5% complete, 87.5% remaining'}
    dump(out / '10_step01_summary.json', summary)
    print(json.dumps({b: {k: summary[b][k] for k in ('upstream_source_fidelity', 'workload_class_coverage', 'measurement_coverage', 'data_scale_status')}
                      for b in ('iot', 'tpcx_iot', 'tsbs')}, indent=1))


if __name__ == '__main__':
    main()
