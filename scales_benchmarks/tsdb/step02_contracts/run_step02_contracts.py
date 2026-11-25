"""SCALES_BENCHMARKS — Step 2 of 8: frozen workload enrichment + scale contract definition (TSDB only).

Offline only: no Cassandra, no benchmark, no dataset generation for S1-S3, no change to SchemaLens design artefacts.

    python run_step02_contracts.py before   # 01 integrity of Step 1, 02 protected hashes (+ container snapshot)
    python run_step02_contracts.py build    # 03-10 (needs iot_capture/ and tsbs_fidelity/ outputs)
    python run_step02_contracts.py after    # 11 hashes again, 12 summary; exit 1 if any protected artefact changed
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import subprocess
import sys
from collections import Counter, OrderedDict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
STEP1 = REPO / 'scales_benchmarks/tsdb/step01_audit'
IOT_B = REPO / 'iot_benchmark/v2_protocolo_v1/frozen_design_B'
TPCX_F = REPO / 'tpcx_iot/v2_protocolo_v1/frozen_design'
TSBS_V2 = REPO / 'tsbs/v2_protocolo_v1'
TSBS_F = TSBS_V2 / 'frozen_design'
IOT_CAPTURE = HERE / 'iot_capture/native_queries_rounds.jsonl'
IOT_FROZEN_CAPTURE = STEP1 / 'evidence/iot_campaignB_native_queries.jsonl'
TSBS_OFFICIAL = HERE / 'tsbs_fidelity/official_queries.json'
TSBS_COMMIT = '8323e59c74027b108f4ad5ec5d3e498b0101a02e'
IOT_COMMIT = '62e0dc100e56443978c8b4c66472b1d8a7ef0238'
INSTANCES_PER_CLASS = 20
BASE_QUERY_SEED = 531107
CONTRACT_VERSION = 'SCALE_CONTRACT_V1'
NOT_V20_V60 = 'S0/S1/S2/S3 != V20/V60: calibration points only; V20/V60 will be derived later from observed Cassandra storage usage'

PROTECTED = OrderedDict([
    ('stage7_8_code_unified_v3', ['methodology/unified_stage7_v3']),
    ('iot_frozen_design_stage3_6', ['iot_benchmark/v2_protocolo_v1/frozen_design_B']),
    ('iot_v3_stage7_8_and_hbench_freeze', ['iot_benchmark/v3_unified/prebenchmark', 'iot_benchmark/v3_unified/PREREGISTRATION_V3.json',
                                           'iot_benchmark/v3_unified/V3_PREBENCHMARK_SCENARIO.json']),
    ('tpcx_frozen_design_stage3_6', ['tpcx_iot/v2_protocolo_v1/frozen_design']),
    ('tpcx_v3_stage7_8_and_hbench_freeze', ['tpcx_iot/v3_unified/prebenchmark', 'tpcx_iot/v3_unified/PREREGISTRATION_V3.json',
                                            'tpcx_iot/v3_unified/V3_PREBENCHMARK_SCENARIO.json']),
    ('tsbs_frozen_design_stage3_6', ['tsbs/v2_protocolo_v1/frozen_design', 'tsbs/v2_protocolo_v1/data/query_instances.json',
                                     'tsbs/v2_protocolo_v1/data/tsbs_cpu_only_cassandra_double.txt.gz']),
    ('tsbs_v3_stage7_8_and_hbench_freeze', ['tsbs/v3_unified/prebenchmark', 'tsbs/v3_unified/PREREGISTRATION_V3.json',
                                            'tsbs/v3_unified/V3_PREBENCHMARK_SCENARIO.json']),
    ('measurement_outputs_must_not_grow', ['iot_benchmark/v3_unified/benchmark', 'tpcx_iot/v3_unified/benchmark', 'tsbs/v3_unified/benchmark',
                                           'iot_benchmark/v2_protocolo_v1/outputs', 'tpcx_iot/v2_protocolo_v1/outputs', 'tsbs/v2_protocolo_v1/outputs']),
])


# ------------------------------------------------------------------------------------------------ helpers
def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


def sha_obj(o):
    return hashlib.sha256(json.dumps(o, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def dump(name, obj):
    (HERE / name).write_text(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, default=str) + '\n', encoding='utf8')


def read(p):
    return json.loads(Path(p).read_text(encoding='utf8'))


def write_csv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def use_snapshot(path):
    """Each frozen snapshot ships its own top-level `methodology` package: isolate imports per snapshot."""
    for k in [k for k in sys.modules if k == 'methodology' or k.startswith('methodology.')]:
        del sys.modules[k]
    for other in (TSBS_F, TPCX_F):
        while str(other) in sys.path:
            sys.path.remove(str(other))
    sys.path.insert(0, str(path))


def now():
    return datetime.now(timezone.utc).isoformat()


def rel(p):
    return str(Path(p).relative_to(REPO))


def protected_hashes():
    out = {}
    for cat, roots in PROTECTED.items():
        files = {}
        for r in roots:
            p = REPO / r
            if p.is_file():
                files[r] = sha(p)
            elif p.is_dir():
                for f in sorted(p.rglob('*')):
                    if f.is_file() and '__pycache__' not in f.parts and '.pytest_cache' not in f.parts:
                        files[rel(f)] = sha(f)
            else:
                files[r] = 'MISSING'
        out[cat] = {'n_files': len(files), 'aggregate_sha256': sha_obj(files), 'files': files}
    return out


def containers():
    r = subprocess.run(['docker', 'ps', '-a', '--no-trunc', '--format', '{{.ID}}\t{{.Names}}\t{{.Image}}\t{{.State}}\t{{.CreatedAt}}'],
                       capture_output=True, text=True)
    rows = []
    for line in r.stdout.splitlines():
        i, n, img, st, cr = line.split('\t')
        rows.append({'id': i, 'name': n, 'image': img, 'state': st, 'created': cr})
    return {'docker_available': r.returncode == 0, 'containers': rows}


# ------------------------------------------------------------------------------------------------ phase BEFORE
def before():
    files = sorted(p for p in STEP1.glob('*') if p.is_file())
    t = subprocess.run([sys.executable, '-m', 'pytest', str(STEP1 / 'tests'), '-q', '-p', 'no:cacheprovider'],
                       capture_output=True, text=True, cwd=REPO)
    summary = read(STEP1 / '10_step01_summary.json')
    integrity = {
        'step': 'SCALES_BENCHMARKS STEP 2 - integrity verification of Step 1 (not a redo)',
        'created_utc': now(), 'step01_dir': rel(STEP1),
        'step01_files_sha256': {p.name: sha(p) for p in files},
        'step01_evidence_sha256': {p.name: sha(p) for p in sorted((STEP1 / 'evidence').glob('*'))},
        'step01_tests': {'command': 'python -m pytest scales_benchmarks/tsdb/step01_audit/tests -q', 'returncode': t.returncode,
                         'tail': t.stdout.strip().splitlines()[-1] if t.stdout.strip() else t.stderr[-300:]},
        'facts_used_by_step02': {
            'iot': summary['iot']['query_instance_coverage'], 'iot_correctness': summary['iot']['correctness_status'],
            'tpcx': summary['tpcx_iot']['query_instance_coverage'], 'tpcx_active_queries': summary['tpcx_iot']['counts']['active_queries'],
            'tsbs': summary['tsbs']['query_instance_coverage'], 'tsbs_use_case': summary['tsbs']['selected_upstream_use_case'],
            'freeze_status': summary['freeze_status']},
        'iot_frozen_capture_sha256': sha(IOT_FROZEN_CAPTURE),
        'iot_frozen_capture_matches_query_instances': sha(IOT_FROZEN_CAPTURE) == read(IOT_B / 'phase_a1/outputs/query_instances_pilot.json')[0]['capture_sha256'],
        'status': 'VERIFIED' if t.returncode == 0 else 'STEP01_TESTS_FAILED',
    }
    dump('01_step01_integrity_check.json', integrity)
    dump('02_frozen_design_hashes_before.json', {'created_utc': now(), 'git_head': git_head(), 'categories': protected_hashes(),
                                                 'environment_snapshot': containers()})
    print('BEFORE done:', integrity['status'])


def git_head():
    return subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, cwd=REPO).stdout.strip()


# ------------------------------------------------------------------------------------------------ IoT
IOT_ORDER = {'Q8': 'LATEST_POINT', 'Q9': 'TIME_DESC', 'Q10': 'TIME_DESC', 'Q11': 'TIME_DESC'}


def iot_data():
    devices, sensors, ts = set(), set(), []
    rows = []
    with (IOT_B / 'phase_a1/outputs/normalized_double_readings.csv').open() as f:
        for r in csv.DictReader(f):
            devices.add(r['device_id']); sensors.add(r['sensor_name']); t = int(r['timestamp']); ts.append(t)
            rows.append((r['device_id'], r['sensor_name'], t, float(r['value_double'])))
    return {'devices': sorted(devices), 'sensors': sorted(sensors), 'min_timestamp': min(ts), 'max_timestamp': max(ts)}, rows


def iot_signature(q, op):
    """Structural signature: everything except runtime parameter VALUES (device ids, time offsets, point timestamp)."""
    ch = q.get('set_children')
    return {
        'query_id': q['query_id'], 'upstream_operation': op, 'ordering': IOT_ORDER.get(q['query_id'], 'TIME_ASC_OR_UNORDERED'),
        'device_count': len(q['devices']), 'sensor_count': len(q['sensors']),
        'time_predicate': 'POINT' if q['query_id'] == 'Q1' else 'RANGE', 'window_ms': q['end_ms_exclusive'] - q['start_ms'],
        'value_predicate': None if q['value_lower'] is None else {'op': '>', 'threshold': q['value_lower']},
        'aggregation': q['aggregation'], 'group_by_ms': q['group_by_ms'], 'set_op': q['set_op'],
        'set_children': None if ch is None else {'n': len(ch), 'device_counts': [len(c['devices']) for c in ch],
                                                 'sensor_counts': [len(c['sensors']) for c in ch],
                                                 'window_ms': sorted({c['end_ms_exclusive'] - c['start_ms'] for c in ch})},
    }


def iot_params(q):
    """Runtime parameter object (normalised): what may differ between instances of the same class."""
    p = {'devices': sorted(q['devices']), 'sensors': sorted(q['sensors']), 'start_ms': q['start_ms'], 'end_ms_exclusive': q['end_ms_exclusive']}
    if q['query_id'] == 'Q1':
        p['point_ms'] = q['point_ms']
    if q['set_children']:
        p['set_children'] = [{'devices': sorted(c['devices']), 'start_ms': c['start_ms'], 'end_ms_exclusive': c['end_ms_exclusive']}
                             for c in q['set_children']]
    return p


def iot_rows_in_scope(q, rows):
    """Offline count of source rows addressed by the instance (device/sensor/time); not a timing, not the oracle."""
    if q['query_id'] == 'Q1':
        return sum(1 for d, s, t, _ in rows if d in q['devices'] and s in q['sensors'] and t == q['point_ms'])
    if q['set_children']:
        return sum(sum(1 for d, s, t, _ in rows if d in c['devices'] and s in c['sensors'] and c['start_ms'] <= t < c['end_ms_exclusive'])
                   for c in q['set_children'])
    return sum(1 for d, s, t, _ in rows if d in q['devices'] and s in q['sensors'] and q['start_ms'] <= t < q['end_ms_exclusive'])


def build_iot():
    sys.path.insert(0, str(IOT_B))
    from phase_a1.tools.official_query_capture import OPERATIONS, representative_queries, validate
    inv = {v: k for k, v in OPERATIONS.items()}
    operations = read(IOT_B / 'phase_a1/inputs/operations.json')
    pilot = read(IOT_B / 'phase_a1/outputs/query_instances_pilot.json')
    props = dict(l.split('=', 1) for l in (HERE / 'iot_capture/java_config/config.properties').read_text().splitlines()
                 if '=' in l and not l.lstrip().startswith('#'))
    lines = IOT_CAPTURE.read_text(encoding='utf8').splitlines()
    frozen_lines = IOT_FROZEN_CAPTURE.read_text(encoding='utf8').splitlines()
    round0_identical = lines[:12] == frozen_lines
    byq, counts = validate(IOT_CAPTURE, [f'Q{i}' for i in range(1, 13)])
    rounds = len(lines) // 12
    data, rows = iot_data()
    per_round = []
    for r in range(rounds):
        ev = {q: [e for e in byq[q] if e['sample_index'] == r] for q in byq}
        qs = representative_queries(ev, data, {}, operations, IOT_CAPTURE)
        for q in qs:                                                # run_a1.py guards, unchanged
            assert len(q['sensors']) == int(props['QUERY_SENSOR_NUM'])
            if q['query_id'] in {'Q4', 'Q5', 'Q6', 'Q7', 'Q11'}:
                assert q['aggregation'] == props['QUERY_AGGREGATE_FUN']
            if q['query_id'] in {'Q7', 'Q11'}:
                assert q['group_by_ms'] == int(props['GROUP_BY_TIME_UNIT'])
        per_round.append(qs)
    strip = lambda q: {k: v for k, v in q.items() if k != 'capture_sha256'}
    round0_equals_frozen_objects = [strip(a) for a in per_round[0]] == [strip(b) for b in pilot]
    frozen_sig = {q['query_id']: iot_signature(q, inv[q['query_id']]) for q in pilot}
    catalog, rejected, plan_rows = [], [], []
    for qid in [f'Q{i}' for i in range(1, 13)]:
        seen, chosen, dup = set(), [], 0
        for r, qs in enumerate(per_round):
            q = next(x for x in qs if x['query_id'] == qid)
            sig = iot_signature(q, inv[qid])
            if sig != frozen_sig[qid]:
                rejected.append({'query_id': qid, 'native_sample_index': r, 'reason': 'STRUCTURAL_SIGNATURE_MISMATCH',
                                 'diff': {k: [frozen_sig[qid][k], sig[k]] for k in sig if sig[k] != frozen_sig[qid][k]}})
                continue
            p = iot_params(q); h = sha_obj(p)
            if h in seen:
                dup += 1
                continue
            if len(chosen) < INSTANCES_PER_CLASS:
                seen.add(h)
                chosen.append({'query_id': qid, 'upstream_operation': inv[qid], 'instance_id': f'{qid}_I{len(chosen):02d}',
                               'native_sample_index': r, 'parameter_hash': h, 'parameters': p, 'schemalens_query_object': q,
                               'structural_signature': sig, 'structural_signature_hash': sha_obj(sig),
                               'semantic_equivalence_status': 'STRUCTURAL_SIGNATURE_EQUAL_TO_FROZEN',
                               'is_frozen_v2_v3_instance': r == 0, 'rows_in_scope_s0': iot_rows_in_scope(q, rows),
                               'requires_upstream_semantic_validation': True,
                               'source': {'generator': f'thulab/iot-benchmark GenerateQueryWorkLoad @ {IOT_COMMIT}',
                                          'bridge': 'SchemaLensQueryCaptureRounds (round-robin; round 0 = frozen capture)',
                                          'translation': 'phase_a1/tools/official_query_capture.py::representative_queries (unchanged)',
                                          'QUERY_SEED': int(props['QUERY_SEED']), 'client_id': 0, 'round': r,
                                          'capture_sha256': sha(IOT_CAPTURE)}})
        catalog += chosen
        possible = len(seen)
        plan_rows.append({'benchmark': 'iot_benchmark', 'query_class': qid, 'upstream_operation': inv[qid],
                          'current_unique_instances': 1, 'target_unique_instances': INSTANCES_PER_CLASS,
                          'prepared_unique_instances': len(chosen),
                          'status': 'TARGET_REACHED' if len(chosen) == INSTANCES_PER_CLASS else 'UNAVAILABLE_DISTINCT_SAMPLES',
                          'distinct_parameter_domain_note': '' if len(chosen) == INSTANCES_PER_CLASS else
                          f'only {possible} distinct parameter objects in {rounds} generator rounds (parameter domain exhausted)',
                          'source': 'official GenerateQueryWorkLoad (QUERY_SEED 531107, client 0), round-robin capture',
                          'semantic_guard': 'structural_signature == frozen signature', 'stage7_reselection': False,
                          'adds_workload_operation': False})
    out = {'benchmark': 'iot_benchmark', 'created_utc': now(), 'frozen_query_classes': [f'Q{i}' for i in range(1, 13)],
           'instance_count_target_per_class': INSTANCES_PER_CLASS, 'instances': catalog,
           'counts': {'prepared_total': len(catalog), 'by_class': dict(Counter(c['query_id'] for c in catalog)),
                      'generator_rounds': rounds, 'native_events': len(lines), 'rejected_structural': len(rejected)},
           'rejected': rejected,
           'checks': {'round0_capture_byte_identical_to_frozen_capture': round0_identical,
                      'round0_translated_objects_equal_frozen_query_instances_pilot': round0_equals_frozen_objects,
                      'all_instances_signature_equal_frozen': all(c['structural_signature'] == frozen_sig[c['query_id']] for c in catalog),
                      'excluded_operations_not_added': ['INGESTION', 'VERIFICATION_QUERY', 'DEVICE_QUERY'],
                      'operations_in_capture': sorted({e['operation'] for es in byq.values() for e in es})},
           'selection_rule': 'per class, the first 20 DISTINCT normalised parameter objects in generator round order; round 0 (the frozen V2/V3 instance) is always I00. Rounds are generated in a single deterministic JVM run.',
           'seed_scheme': {'BASE_QUERY_SEED': BASE_QUERY_SEED, 'how': 'GenerateQueryWorkLoad(clientId=0) seeds queryDeviceRandom and querySensorRandom with QUERY_SEED + 0; '
                           'per-instance seeds do not exist upstream, so instance identity = (QUERY_SEED, client 0, round index); the bridge iterates round-major so that round 0 reproduces the frozen capture'},
           'frozen_signatures': frozen_sig,
           'correctness_follow_up': {
               'requires_upstream_semantic_validation': True, 'current_status': 'INTERNAL_ORACLE (iot_benchmark_sql_verified = false)',
               'not_blocking_scale_contract': True,
               'future_task_requirements': [
                   'execute the 240 parameter objects as IoTDB table-dialect SQL produced by the upstream IoTDB client (iotdb-2.0 module, same commit) on an IoTDB instance loaded with the same generated data',
                   'compare per instance the IoTDB result set with source_oracle (native_reference_v3.py) after the documented end+1 exclusive-bound translation',
                   'pay special attention to Q8 (LATEST_POINT projection/null handling) and Q12 (SET_OPERATION union semantics and duplicate handling)',
                   'record a per-class equivalence verdict; any mismatch requires fixing the oracle, not the workload or the HBench']}}
    return out, plan_rows


# ------------------------------------------------------------------------------------------------ TSBS
TSBS_EXPECT = {  # project templates (frozen) -> expected upstream structure
    'single-groupby-1-1-1': dict(metrics=1, hosts=1, window_h=1, agg='max', bucket='1 minute'),
    'single-groupby-1-1-12': dict(metrics=1, hosts=1, window_h=12, agg='max', bucket='1 minute'),
    'single-groupby-1-8-1': dict(metrics=1, hosts=8, window_h=1, agg='max', bucket='1 minute'),
    'single-groupby-5-1-1': dict(metrics=5, hosts=1, window_h=1, agg='max', bucket='1 minute'),
    'single-groupby-5-1-12': dict(metrics=5, hosts=1, window_h=12, agg='max', bucket='1 minute'),
    'single-groupby-5-8-1': dict(metrics=5, hosts=8, window_h=1, agg='max', bucket='1 minute'),
    'cpu-max-all-1': dict(metrics=10, hosts=1, window_h=8, agg='max', bucket='1 hour'),
    'cpu-max-all-8': dict(metrics=10, hosts=8, window_h=8, agg='max', bucket='1 hour'),
    'cpu-max-all-32-24': dict(metrics=10, hosts=32, window_h=24, agg='max', bucket='1 hour'),
    'double-groupby-1': dict(metrics=1, hosts=0, window_h=12, agg='avg', bucket='1 hour'),
    'double-groupby-5': dict(metrics=5, hosts=0, window_h=12, agg='avg', bucket='1 hour'),
    'double-groupby-all': dict(metrics=10, hosts=0, window_h=12, agg='avg', bucket='1 hour'),
    'high-cpu-1': dict(metrics=10, hosts=1, window_h=12, agg=None, bucket=None),
    'high-cpu-all': dict(metrics=10, hosts=0, window_h=12, agg=None, bucket=None),
    'lastpoint': dict(metrics=10, hosts=0, window_h=None, agg=None, bucket=None),
    'groupby-orderby-limit': dict(metrics=1, hosts=0, window_h=None, agg='max', bucket='1 minute'),
}


def build_tsbs():
    use_snapshot(TSBS_F)
    from methodology.tsbs.workload import METRICS, TEMPLATES
    off = read(TSBS_OFFICIAL)
    inst = read(TSBS_V2 / 'data/query_instances.json')
    by_type = {}
    for q in off['queries']:
        by_type.setdefault(q['query_type'], []).append(q)
    results = []
    for t in TEMPLATES:
        e = TSBS_EXPECT[t.query_type]
        oq = by_type.get(t.query_type, [])
        proj = [i for i in inst if i['query_id'] == t.query_id]
        obs = {'n_official_samples': len(oq)}
        checks = {}
        if oq:
            hosts = {len(q['parsed']['hosts']) for q in oq}
            mets = {tuple(q['parsed']['metrics']) for q in oq}
            wins = {q['parsed']['window_hours'] for q in oq}
            obs.update({'host_counts': sorted(hosts), 'metric_sets': [list(m) for m in mets], 'window_hours': sorted(w for w in wins if w is not None) or None,
                        'aggregations': sorted({q['parsed']['aggregation'] or '' for q in oq}), 'buckets': sorted({q['parsed']['bucket'] or '' for q in oq}),
                        'predicates': sorted({q['parsed']['predicate'] or '' for q in oq}), 'order_limit': sorted({q['parsed']['order_limit'] or '' for q in oq}),
                        'start_alignment_ns': sorted({q['parsed']['start_alignment'] for q in oq}),
                        'example_sql': oq[0]['sql'][:600]})
            checks['host_count'] = hosts == {e['hosts']} if e['hosts'] else hosts == {0}
            checks['metrics_are_first_n_cpu_metrics'] = mets == {tuple(METRICS[:e['metrics']])}
            checks['window'] = (wins == {e['window_h']}) if e['window_h'] else True
            checks['aggregation'] = {q['parsed']['aggregation'] for q in oq} == {e['agg']}
            checks['bucket'] = {q['parsed']['bucket'] for q in oq} == {e['bucket']}
            if t.kind == 'high':
                checks['predicate_usage_user_gt_90'] = {q['parsed']['predicate'] for q in oq} == {'usage_user > 90.0'}
            if t.kind == 'toprollup':
                checks['order_by_minute_desc_limit_5'] = {q['parsed']['order_limit'] for q in oq} == {'ORDER BY minute DESC LIMIT 5'}
                checks['upper_time_bound_only'] = all(q['parsed']['start'] is None and "time < '" in q['sql'] for q in oq)
            if t.kind == 'lastpoint':
                checks['no_time_window_latest_row_per_host'] = all(q['parsed']['start'] is None and 'DISTINCT ON (t.hostname)' in q['sql']
                                                                   and 'ORDER BY time DESC LIMIT 1' in q['sql'] for q in oq)
        pobs = {'project_instances': len(proj), 'project_distinct_params': len({sha_obj(i['params']) for i in proj}),
                'project_host_counts': sorted({len(i['params']['hostnames']) if not i['params']['complete_host_roster'] else 0 for i in proj}),
                'project_window_hours': sorted({(i['params']['end_ns'] - i['params']['start_ns']) / 3.6e12 for i in proj if 'start_ns' in i['params']}) or None,
                'project_cohorts': sorted({i['cohort'] for i in proj})}
        structural_ok = bool(oq) and all(checks.values())
        if not oq:
            cls = 'UNVERIFIED'
        elif not structural_ok:
            cls = 'SEMANTIC_DIFFERENCE'
        else:
            same_param = (t.kind in ('lastpoint',))
            cls = 'SEMANTICALLY_EQUIVALENT' if same_param else 'PARAMETERIZATION_DIFFERENT_BUT_SAFE'
        notes = []
        if t.kind not in ('lastpoint',) and oq:
            notes.append('official windows start at arbitrary nanosecond offsets drawn by the Go PRNG; project natural cohort draws whole seconds '
                         'and the aligned cohort (minute/hour boundaries) is a project-specific controlled cohort; host sampling: official '
                         'random distinct hosts vs project random.sample (sorted) — same distribution family, different PRNG')
        if t.kind == 'toprollup':
            notes.append('official groupby-orderby-limit draws a random END (no start bound) and keeps the 5 most recent minute buckets; the project draws a random end the same way')
        if t.kind == 'lastpoint':
            notes.append('no free parameter upstream or in the project (1 distinct instance)')
        results.append({'query_id': t.query_id, 'query_type': t.query_type, 'classification': cls, 'structural_checks': checks,
                        'official': obs, 'project': pobs, 'notes': notes})
    n = Counter(r['classification'] for r in results)
    all_safe = all(r['classification'] in ('SEMANTICALLY_EQUIVALENT', 'PARAMETERIZATION_DIFFERENT_BUT_SAFE') for r in results)
    return {'benchmark': 'tsbs', 'created_utc': now(), 'selected_use_case': 'cpu-only', 'upstream_commit': TSBS_COMMIT,
            'official_generator_run': off['run'], 'templates': results, 'classification_counts': dict(n),
            'all_16_generatable_with_equivalent_structure': all_safe,
            'recommendation': {'future_query_instance_source': 'OFFICIAL_TSBS_QUERY_GENERATOR' if all_safe else 'FROZEN_PROJECT_GENERATOR',
                               'activated': False,
                               'note': 'RECOMMENDATION ONLY. The Step 2 scale contract keeps the frozen project instances '
                                       '(data/query_instances.json); any switch belongs to a later explicit freeze step and would need '
                                       'the alignment-cohort policy (TS5/TS6 runtime guards) to be re-declared.'},
            'project_generator': 'tsbs/v2_protocolo_v1/frozen_design/methodology/tsbs/stage9/instances.py (seed 20261118)'}


# ------------------------------------------------------------------------------------------------ TPCx
def build_tpcx():
    use_snapshot(TPCX_F)
    from methodology.tpcx_iot.stage9 import experiment as E9
    from methodology.tpcx_iot.stage91 import experiment as E91
    reg = read(REPO / 'tpcx_iot/v2_protocolo_v1/PREREGISTRATION_TPCX_V1.json')
    W = reg['workload']
    manifest = list(csv.DictReader((TPCX_F / 'inputs/workload/query_manifest.csv').open()))
    sql = (TPCX_F / 'inputs/workload/sql/Q_READ_2_WINDOWS.sql').read_text()
    jobs = E91.schedule_by_step(seed_steps=W['seed_steps'], bench_steps=W['bench_steps'], reads=W['read_operations'])
    probes = [E91.make_probe(W['seed_steps'] + i, j, sensors=W['sensors'], tick_ms=W['tick_ms']) for i, js in sorted(jobs.items()) for j in js]
    gaps = [p['recent'].start_ms - p['historical'].end_ms for p in probes]
    s0_events = len(E9.events(stations=W['stations'], sensors=W['sensors'], steps=W['seed_steps'] + W['bench_steps'],
                              tick_ms=W['tick_ms'], pad_bytes=W['pad_bytes']))
    contract = {
        'benchmark': 'tpcx_iot', 'created_utc': now(), 'fidelity': 'RESEARCH_REIMPLEMENTATION (not TPCx-IoT 2.1.2 compliant)',
        'frozen_query_classes': [m['query_id'] for m in manifest],
        'query_manifest': manifest, 'q_read_2_windows_logical_sql': sql,
        'forbidden_not_activated': {'templates': ['Q_READ_AVG', 'Q_READ_COUNT', 'Q_READ_MIN', 'Q_READ_MAX'],
                                    'status': 'present in inputs/workload/sql as the unused aggregate_templates alternative; NOT in query_manifest.csv; activating them requires SchemaLens reactivation'},
        'official_kit_connected': False,
        'read_parameterization': {'parameters': ['sensor_name', 'recent window (closed)', 'historical window (closed)'],
                                  'station_scope': 'complete station roster (sensor-name-only predicate over every station)',
                                  'window_width_ms': 5000, 'window_bounds': 'inclusive (ClosedWindow)',
                                  'recent_window': '[watermark - 5 s, watermark]',
                                  'historical_window': 'ends gap ms before recent.start, gap = sha256(f"{index}:{step}:lookback") mod (min(1 795 000, recent.start - BASE - 5 000) + 1)',
                                  'history_horizon_ms': 1_800_000, 'unique_probes_per_execution': len({(p['sensor_name'], p['recent'], p['historical']) for p in probes}),
                                  'probe_gap_ms_min_max': [min(gaps), max(gaps)]},
        'probe_schedule_rule': {'function': 'stage91.experiment.schedule_by_step', 'reads': W['read_operations'],
                                'rule': 'read j is issued after committed bench step max(0, (j+1)*bench_steps//reads - 1); sensor = sensor_{j mod sensors}',
                                'replayed_identically_in_every_repetition': True},
        'writer_read_concurrency': {'read_threads': W['read_threads'], 'warmup_reads': W['warmup_reads'],
                                    'semantics': 'reads issued against a watermark of fully committed steps while ingestion continues (completed_during_ingestion recorded)'},
        'ingest': {'class': 'Q_INGEST', 'events_per_execution': s0_events, 'formula': 'stations x sensors x (seed_steps + bench_steps)',
                   'seed_steps': W['seed_steps'], 'bench_steps': W['bench_steps'], 'tick_ms': W['tick_ms']},
        'padding_bytes': W['pad_bytes'],
        'sensor_identity': {'station_id': 'ST{station:03}', 'sensor_name': 'sensor_{sensor:03}', 'event_ts': 'BASE_MS + step*tick_ms',
                            'BASE_MS': E9.BASE_MS, 'value': 'station*100 + sensor*10 + (step mod 37)/10', 'source_record_id': 'research:{station}:{sensor}:{step}'},
        'oracle': {'method': 'stage91.experiment.expected_rows_from_watermark', 'type': 'INDEPENDENT_ORACLE (regenerates events for the probe windows; no plans, no tables)',
                   'bound': 'at most 15 001 steps per window'},
        'generator_limits_found': {'stage9.experiment.events': '1 <= stations <= 500 and 1 <= sensors <= 200 (guard in frozen code)',
                                   'stage91.cli': '1 <= stations <= 500'},
    }
    return contract, W, s0_events, E9


# ------------------------------------------------------------------------------------------------ scale contracts
def frozen_refs(b):
    pre = REPO / b / 'v3_unified/prebenchmark'
    hb = read(pre / '09_hbench_v3.json'); comp = read(pre / '06_complete_deployments.json')
    return {'frozen_hbench': {'source': rel(pre / '09_hbench_v3.json'), 'sha256': sha(pre / '09_hbench_v3.json'),
                              'ids': [h['deployment_id'] for h in hb], 'size': len(hb)},
            'candidate_space': {'source': rel(pre / '06_complete_deployments.json'), 'sha256': sha(pre / '06_complete_deployments.json'),
                                'complete_deployments': comp['complete'], 'enumerated': comp['enumerated']},
            'freeze_file': {'source': rel(pre / 'FROZEN.sha256'), 'sha256': sha(pre / 'FROZEN.sha256')},
            'stage7_reselection': False}


def common_contract(b):
    return {'benchmark': b, 'contract_version': CONTRACT_VERSION, 'created_utc': now(), 'campaign_type': 'FROZEN_SELECTION_ROBUSTNESS',
            'campaign_definition': 'original V3 HBench + same workload classes + larger data; Stage 7/8 are NOT rerun',
            'out_of_scope': 'SCALE_AWARE_RESELECTION (re-running Stage 7/8 at each scale) is a separate, future study',
            'scale_naming': NOT_V20_V60, 'future_topology_documented_only': {'primary': '3 nodes, RF=3', 'optional': '6 nodes, RF=3', 'implemented': False},
            'performance_measurement': False, 'datasets_generated_for_S1_S3': False, **frozen_refs(b)}


def build_contracts(iot_cat, tpcx_c, tpcx_W, tpcx_s0, E9, tsbs_fid):
    # ---- IoT
    props = dict(l.split('=', 1) for l in (HERE / 'iot_capture/java_config/config.properties').read_text().splitlines()
                 if '=' in l and not l.lstrip().startswith('#'))
    loop, batch, step = int(props['LOOP']), int(props['BATCH_SIZE_PER_WRITE']), int(props['POINT_STEP'])
    sensors = int(props['SENSOR_NUMBER']); points = loop * batch
    s0_csv_rows = sum(1 for _ in (IOT_B / 'phase_a1/outputs/normalized_double_readings.csv').open()) - 1
    data, _ = iot_data()
    horizon_days = (data['max_timestamp'] - data['min_timestamp'] + step) / 86_400_000
    iot_scales = [('IOT-S0', 9), ('IOT-S1', 90), ('IOT-S2', 900), ('IOT-S3', 9000)]
    iot = {**common_contract('iot_benchmark'),
           'frozen_query_classes': [f'Q{i}' for i in range(1, 13)],
           'query_instance_policy': {'catalog': '04_iot_query_instance_catalog.json', 'instances': iot_cat['counts']['prepared_total'],
                                     'same_instances_at_every_scale': True,
                                     'why': 'device ids d_0..d_8 and the 20.83-day horizon exist at every scale (DEVICE_NUMBER only appends devices), '
                                            'so the identical parameter objects isolate the data-cardinality effect',
                                     'alternative_not_adopted': 'regenerating instances per scale with DEVICE_NUMBER = N (device draws over the larger domain) would change parameters together with data',
                                     'requires_upstream_semantic_validation': True},
           'fixed_sensor_types': {'SENSOR_NUMBER': sensors, 'INSERT_DATATYPE_PROPORTION': '0:0:0:0:1:0:0:0:0:0:0 (DOUBLE only)'},
           'fixed_points_per_device': points, 'fixed_points_formula': f'LOOP x BATCH_SIZE_PER_WRITE = {loop} x {batch}',
           'fixed_interval': {'POINT_STEP_ms': step, 'seconds': step // 1000},
           'fixed_temporal_horizon': {'start': props['START_TIME'], 'days': round(horizon_days, 4)},
           'scale_axis': 'DEVICE_NUMBER',
           'formula': 'metric_cells = DEVICE_NUMBER x SENSOR_NUMBER x LOOP x BATCH_SIZE_PER_WRITE',
           'scales': {sid: {'DEVICE_NUMBER': d, 'wide_rows': d * points, 'metric_cells': d * sensors * points, 'logical_entities': d,
                            'generator_supported': True} for sid, d in iot_scales},
           's0_reproduces_current_dataset': {'formula_metric_cells': 9 * sensors * points, 'csv_rows': s0_csv_rows,
                                             'csv_sha256': sha(IOT_B / 'phase_a1/outputs/normalized_double_readings.csv')},
           'generator_source': {'repository': 'thulab/iot-benchmark', 'commit': IOT_COMMIT, 'mode': 'generateDataMode',
                                'config_base': 'scales_benchmarks/tsdb/step02_contracts/iot_capture/java_config/config.properties (campaign B, verbatim)',
                                'only_change_per_scale': 'DEVICE_NUMBER'},
           'seeds': {'DATA_SEED': int(props['DATA_SEED']), 'QUERY_SEED': int(props['QUERY_SEED'])},
           'step3_checks': ['verify that d_0..d_8 rows are byte-identical across scales (per-device data generation independence)',
                            'verify CLIENT_NUMBER / device-to-client assignment does not alter generated values']}
    # ---- TPCx
    tp_scales = [('TPCX-S0', 2), ('TPCX-S1', 20), ('TPCX-S2', 200), ('TPCX-S3', 2000)]
    steps = tpcx_W['seed_steps'] + tpcx_W['bench_steps']
    s1_check = len(E9.events(stations=20, sensors=tpcx_W['sensors'], steps=steps, tick_ms=tpcx_W['tick_ms'], pad_bytes=0))
    tpcx = {**common_contract('tpcx_iot'),
            'frozen_query_classes': tpcx_c['frozen_query_classes'], 'query_contract': '06_tpcx_query_contract.json',
            'scale_axis': 'stations', 'fixed_sensors_per_station': tpcx_W['sensors'], 'fixed_time_steps': steps, 'fixed_tick_ms': tpcx_W['tick_ms'],
            'padding_bytes': tpcx_W['pad_bytes'], 'read_window_semantics': tpcx_c['read_parameterization'],
            'probe_scheduling_policy': {**tpcx_c['probe_schedule_rule'], 'same_120_probes_at_every_scale': True,
                                        'note': 'each probe reads one sensor over the COMPLETE station roster, so rows returned per read grow linearly with stations (2 stations: 22 rows)'},
            'oracle': tpcx_c['oracle'],
            'formula': 'events = stations x 3 sensors x 630 steps',
            'scales': {sid: {'stations': s, 'events': s * tpcx_W['sensors'] * steps, 'logical_entities': s * tpcx_W['sensors'],
                             'generator_supported': s <= 500,
                             **({} if s <= 500 else {'blocking_note': 'frozen generator guard 1 <= stations <= 500 (stage9.experiment.events, stage91.cli); '
                                                                      'S3 needs an explicit later decision (e.g. a sharded generation wrapper); the frozen code is not modified in Step 2'})}
                       for sid, s in tp_scales},
            's0_reproduces_current_dataset': {'events_function_count': tpcx_s0, 'expected': 3780, 's1_events_function_count': s1_check,
                                              'note': 'counts from the frozen in-memory generator (S1 with padding 0 for memory; padding does not change counts); nothing persisted'},
            'not_in_this_campaign': ['200 sensor types (separate upstream-fidelity experiment)', 'official TPCx-IoT kit', 'Q_READ_AVG/COUNT/MIN/MAX']}
    # ---- TSBS
    reg = read(TSBS_V2 / 'PREREGISTRATION_TSBS_V1.json')
    g = reg['data']['generator']
    t0 = datetime.fromisoformat(g['timestamp_start'].replace('Z', '+00:00')); t1 = datetime.fromisoformat(g['timestamp_end'].replace('Z', '+00:00'))
    interval_s = int(g['log_interval'].rstrip('s')); points = int((t1 - t0).total_seconds() // interval_s)
    obs = 0
    with gzip.open(TSBS_V2 / 'data/tsbs_cpu_only_cassandra_double.txt.gz', 'rt') as f:
        for line in f:
            obs += 1
    use_snapshot(TSBS_F)
    from methodology.tsbs.workload import METRICS
    metric_lines = obs
    ts_scales = [('TSBS-S0', 40), ('TSBS-S1', 400), ('TSBS-S2', 4000), ('TSBS-S3', 40000)]
    tsbs = {**common_contract('tsbs'),
            'selected_use_case': 'cpu-only', 'use_case_changed': False,
            'frozen_templates': [t['query_type'] for t in tsbs_fid['templates']],
            'query_instance_source': 'FROZEN_PROJECT_GENERATOR (data/query_instances.json, 96 keys / 91 distinct template-parameter pairs)',
            'future_query_instance_source_recommendation': tsbs_fid['recommendation'],
            'same_instances_at_every_scale': True,
            'instance_note': 'instances name hosts host_0..host_39, which exist at every --scale >= 40; "all hosts" templates (double-groupby-*, high-cpu-all, lastpoint, groupby-orderby-limit) cover every host by definition, so their work grows with --scale',
            'scale_axis': '--scale (host count)', 'fixed_metrics': list(METRICS), 'fixed_interval': g['log_interval'],
            'fixed_duration': {'start': g['timestamp_start'], 'end': g['timestamp_end'], 'hours': (t1 - t0).total_seconds() / 3600},
            'points_per_host': points, 'points_formula': '(timestamp_end - timestamp_start) / log_interval',
            'formula': 'observations = hosts x points_per_host; metric_cells = observations x 10 cpu metrics',
            'scales': {sid: {'scale': h, 'logical_entities': h, 'observations': h * points, 'metric_cells': h * points * len(METRICS),
                             'generator_supported': True} for sid, h in ts_scales},
            's0_reproduces_current_dataset': {'formula_observations': 40 * points, 'formula_metric_cells': 40 * points * len(METRICS),
                                              'data_file_series_lines_one_per_metric_cell': metric_lines, 'preregistered_observations': reg['data']['observations'],
                                              'preregistered_metric_cells': reg['data']['metric_cells'],
                                              'data_sha256': sha(TSBS_V2 / 'data/tsbs_cpu_only_cassandra_double.txt.gz')},
            'official_generator': {'repository': 'timescale/tsbs', 'commit': TSBS_COMMIT, 'binary': 'tsbs_generate_data',
                                   'command_template': f"tsbs_generate_data --use-case=cpu-only --seed={g['seed']} --scale=<N> --timestamp-start={g['timestamp_start']} "
                                                       f"--timestamp-end={g['timestamp_end']} --log-interval={g['log_interval']} --format=cassandra",
                                   'only_change_per_scale': '--scale'}}
    return iot, tpcx, tsbs


def matrix(iot, tpcx, tsbs, iot_cat):
    rows = []
    for c, ent, obs, cells, hor, qc, uq in (
            (iot, 'devices', 'wide_rows', 'metric_cells', f"{iot['fixed_temporal_horizon']['days']} days", 12, iot_cat['counts']['prepared_total']),
            (tpcx, 'stations x sensors', None, 'events', f"{tpcx['fixed_time_steps']} s", 2, 120),
            (tsbs, 'hosts', 'observations', 'metric_cells', f"{tsbs['fixed_duration']['hours']:.0f} h", 16, 91)):
        for sid, s in c['scales'].items():
            rows.append({'benchmark': c['benchmark'], 'scale_id': sid, 'scale_axis': c['scale_axis'],
                         'scale_value': s.get('DEVICE_NUMBER', s.get('stations', s.get('scale'))), 'logical_entities': s['logical_entities'],
                         'logical_observations': s[obs] if obs else s['events'], 'metric_cells_or_events': s[cells], 'temporal_horizon': hor,
                         'query_classes': qc, 'unique_query_instances_target': uq,
                         'frozen_candidate_space': c['candidate_space']['complete_deployments'], 'frozen_hbench_size': c['frozen_hbench']['size'],
                         'stage7_reselection': False, 'performance_measurement': False,
                         'generator_supported': s['generator_supported'], 'is_v20_or_v60': False})
    return rows


def build():
    iot_cat, plan_iot = build_iot()
    dump('04_iot_query_instance_catalog.json', iot_cat)
    tsbs_fid = build_tsbs()
    dump('05_tsbs_query_fidelity_check.json', tsbs_fid)
    tpcx_c, W, s0, E9 = build_tpcx()
    dump('06_tpcx_query_contract.json', tpcx_c)
    plan = plan_iot + [
        {'benchmark': 'tpcx_iot', 'query_class': q, 'upstream_operation': q, 'current_unique_instances': (120 if q == 'Q_READ_2_WINDOWS' else 3780),
         'target_unique_instances': (120 if q == 'Q_READ_2_WINDOWS' else 3780), 'prepared_unique_instances': (120 if q == 'Q_READ_2_WINDOWS' else 3780),
         'status': 'FROZEN_UNCHANGED', 'distinct_parameter_domain_note': 'probes per execution / events per execution at S0', 'source': 'frozen research generator',
         'semantic_guard': '06_tpcx_query_contract.json', 'stage7_reselection': False, 'adds_workload_operation': False}
        for q in tpcx_c['frozen_query_classes']] + [
        {'benchmark': 'tsbs', 'query_class': t['query_id'], 'upstream_operation': t['query_type'], 'current_unique_instances': t['project']['project_distinct_params'],
         'target_unique_instances': t['project']['project_distinct_params'], 'prepared_unique_instances': t['project']['project_distinct_params'],
         'status': 'FROZEN_UNCHANGED', 'distinct_parameter_domain_note': f"fidelity: {t['classification']}", 'source': 'frozen project generator (seed 20261118)',
         'semantic_guard': '05_tsbs_query_fidelity_check.json', 'stage7_reselection': False, 'adds_workload_operation': False}
        for t in tsbs_fid['templates']]
    write_csv('03_query_enrichment_plan.csv', plan)
    iot, tpcx, tsbs = build_contracts(iot_cat, tpcx_c, W, s0, E9, tsbs_fid)
    dump('07_iot_scale_contract.json', iot); dump('08_tpcx_scale_contract.json', tpcx); dump('09_tsbs_scale_contract.json', tsbs)
    write_csv('10_cross_benchmark_scale_matrix.csv', matrix(iot, tpcx, tsbs, iot_cat))
    print('BUILD done:', iot_cat['counts'], tsbs_fid['classification_counts'])


# ------------------------------------------------------------------------------------------------ phase AFTER
def after():
    b = read(HERE / '02_frozen_design_hashes_before.json')
    a = {'created_utc': now(), 'git_head': git_head(), 'categories': protected_hashes(), 'environment_snapshot': containers()}
    changed = {}
    for cat, v in b['categories'].items():
        fa = a['categories'][cat]['files']; fb = v['files']
        d = sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))
        if d:
            changed[cat] = d
    cass = lambda s: {c['id'] for c in s['containers'] if 'cassandra' in c['image'].lower() or 'cassandra' in c['name'].lower()}
    running = lambda s: {c['id'] for c in s['containers'] if c['state'] == 'running' and ('cassandra' in c['image'].lower() or 'cassandra' in c['name'].lower())}
    new_cass = sorted(cass(a['environment_snapshot']) - cass(b['environment_snapshot']))
    newly_running = sorted(running(a['environment_snapshot']) - running(b['environment_snapshot']))
    a['comparison'] = {'protected_artifacts_changed': changed, 'identical': not changed,
                       'new_cassandra_containers': new_cass, 'newly_running_cassandra_containers': newly_running}
    dump('11_frozen_design_hashes_after.json', a)
    iot = read(HERE / '04_iot_query_instance_catalog.json'); fid = read(HERE / '05_tsbs_query_fidelity_check.json')
    c7, c8, c9 = (read(HERE / n) for n in ('07_iot_scale_contract.json', '08_tpcx_scale_contract.json', '09_tsbs_scale_contract.json'))
    summ = {'step': 'SCALES_BENCHMARKS STEP 2 OF 8', 'created_utc': now(), 'git_head': git_head(),
            'iot': {'unique_instances_prepared': iot['counts']['prepared_total'], 'by_class': iot['counts']['by_class'],
                    'semantic_equivalence': 'ALL_EQUAL_TO_FROZEN_SIGNATURE' if iot['checks']['all_instances_signature_equal_frozen'] else 'MISMATCH',
                    'rejected_structural': iot['counts']['rejected_structural'], 'round0_identical_to_frozen': iot['checks']['round0_capture_byte_identical_to_frozen_capture'],
                    'requires_upstream_semantic_validation': True, 'scale_contract': {k: v['metric_cells'] for k, v in c7['scales'].items()}},
            'tpcx_iot': {'frozen_workload': c8['frozen_query_classes'], 'scale_contract': {k: v['events'] for k, v in c8['scales'].items()},
                         'generator_supported': {k: v['generator_supported'] for k, v in c8['scales'].items()}},
            'tsbs': {'query_fidelity': fid['classification_counts'], 'recommendation': fid['recommendation']['future_query_instance_source'],
                     'recommendation_activated': False, 'scale_contract': {k: v['metric_cells'] for k, v in c9['scales'].items()}},
            'protected_artifacts_changed': changed, 'cassandra_started': bool(new_cass or newly_running),
            'campaign_type': 'FROZEN_SELECTION_ROBUSTNESS', 'scale_naming': NOT_V20_V60,
            'progress': '25% complete, 75% remaining'}
    dump('12_step02_summary.json', summ)
    print('AFTER done: identical =', not changed, '| new cassandra containers:', new_cass)
    if changed or new_cass or newly_running:
        sys.exit(1)


if __name__ == '__main__':
    {'before': before, 'build': build, 'after': after}[sys.argv[1]]()
