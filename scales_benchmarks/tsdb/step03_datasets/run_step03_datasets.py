"""SCALES_BENCHMARKS Step 3 of 8 - generate and validate larger TSDB datasets (offline; no Cassandra).

    python run_step03_datasets.py before                 # 01 contract integrity, 11 protected hashes, 02 disk preflight
    python run_step03_datasets.py gen <iot|tpcx|tsbs> <S0R|S0|S1|S2|S3>
    python run_step03_datasets.py validate               # 03-08 manifests + nested + query compatibility
    python run_step03_datasets.py after                  # 12 hashes, 09/10/13/14/15
Datasets live in <repo>/scales_benchmarks_data (git-ignored); manifests stay here.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DATA = REPO / 'scales_benchmarks_data'
STEP2 = REPO / 'scales_benchmarks/tsdb/step02_contracts'
sys.path.insert(0, str(HERE))
import lib_step03 as L  # noqa: E402

_spec = importlib.util.spec_from_file_location('step02', STEP2 / 'run_step02_contracts.py')
S2 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(S2)
STATE = HERE / 'generation_log.json'
IOT_UP = Path('/home/hudson/Documents/schemalens_cassandra/schemalens_rev3_new_java_B_20261105_193618/java_work/upstream_iot_benchmark')
IOT_FROZEN_CSV = S2.IOT_B / 'phase_a1/outputs/normalized_double_readings.csv'
TSBS_FROZEN_RAW = S2.TSBS_V2 / 'data/tsbs_cpu_only_cassandra.txt.gz'
TSBS_FROZEN_DOUBLE = S2.TSBS_V2 / 'data/tsbs_cpu_only_cassandra_double.txt.gz'
NESTED = {'iot': [f'd_{i}' for i in range(9)], 'tpcx': ['ST000', 'ST001'], 'tsbs': [f'host_{i}' for i in range(40)]}
LABEL = 'CAPACITY_ESTIMATE_ONLY / NOT_CASSANDRA_MEASURED_STORAGE'


def now():
    return datetime.now(timezone.utc).isoformat()


def dump(name, obj):
    (HERE / name).write_text(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, default=str) + '\n')


def read(p):
    return json.loads(Path(p).read_text())


def state():
    return read(STATE) if STATE.exists() else {}


def save_state(s):
    STATE.write_text(json.dumps(s, indent=2, sort_keys=True, default=str) + '\n')


def contracts():
    return {b: read(STEP2 / f) for b, f in (('iot', '07_iot_scale_contract.json'), ('tpcx', '08_tpcx_scale_contract.json'),
                                            ('tsbs', '09_tsbs_scale_contract.json'))}


def scale_value(b, sid):
    c = contracts()[b]; key = {'iot': 'IOT', 'tpcx': 'TPCX', 'tsbs': 'TSBS'}[b] + '-' + sid
    v = c['scales'][key]
    return v.get('DEVICE_NUMBER', v.get('stations', v.get('scale')))


# ======================================================================================== BEFORE
def before():
    DATA.mkdir(exist_ok=True)
    c = contracts()
    s2 = read(STEP2 / '12_step02_summary.json'); s2after = read(STEP2 / '11_frozen_design_hashes_after.json')
    t = subprocess.run([sys.executable, '-m', 'pytest', str(STEP2 / 'tests'), '-q', '-p', 'no:cacheprovider'], capture_output=True, text=True, cwd=REPO)
    checks = {
        'step02_tests': t.stdout.strip().splitlines()[-1] if t.stdout.strip() else t.stderr[-200:],
        'step02_tests_pass': t.returncode == 0,
        'step02_protected_identical': s2after['comparison']['identical'],
        'campaign_type_all_frozen_selection_robustness': all(x['campaign_type'] == 'FROZEN_SELECTION_ROBUSTNESS' for x in c.values()),
        'stage7_reselection_false': all(x['stage7_reselection'] is False for x in c.values()),
        'iot_formula': all(v['metric_cells'] == L.iot_cells(v['DEVICE_NUMBER']) for v in c['iot']['scales'].values()),
        'tpcx_formula': all(v['events'] == L.tpcx_events(v['stations']) for v in c['tpcx']['scales'].values()),
        'tsbs_formula': all(v['metric_cells'] == L.tsbs_cells(v['scale']) for v in c['tsbs']['scales'].values()),
        'tsbs_use_case_cpu_only': c['tsbs']['selected_use_case'] == 'cpu-only',
        'hbench_hashes_match_live': all(S2.sha(REPO / x['frozen_hbench']['source']) == x['frozen_hbench']['sha256'] for x in c.values()),
        'candidate_space_hashes_match_live': all(S2.sha(REPO / x['candidate_space']['source']) == x['candidate_space']['sha256'] for x in c.values()),
    }
    dump('01_contract_integrity.json', {'created_utc': now(), 'contracts_sha256': {f: S2.sha(STEP2 / f) for f in
                                        ('07_iot_scale_contract.json', '08_tpcx_scale_contract.json', '09_tsbs_scale_contract.json')},
                                        'step02_summary_progress': s2['progress'], 'checks': checks,
                                        'tpcx_scale_contract_adjustment': {'original_requested_S3': 2000, 'executable_S3': 500,
                                                                           'reason': 'FROZEN_GENERATOR_NATIVE_LIMIT',
                                                                           'expected_events_S3': L.tpcx_events(500),
                                                                           'note': 'executable-scale correction, not a methodology change; no partitioned wrapper in Step 3'},
                                        'status': 'PASS' if all(checks.values()) else 'FAIL'})
    dump('11_protected_hashes_before.json', {'created_utc': now(), 'git_head': S2.git_head(), 'categories': S2.protected_hashes(),
                                             'environment_snapshot': S2.containers()})
    d = L.disk(DATA)
    est = estimates()
    dump('02_disk_preflight.json', {'created_utc': now(), 'filesystem': fs_info(), **d,
                                    'rule': 'skip a scale if free - estimated_bytes < max(20 GiB, 20% filesystem capacity) -> SKIPPED_CAPACITY',
                                    'estimates_bytes': est, 'total_estimate_bytes': sum(est.values()),
                                    'projected_free_after_all_bytes': d['free_bytes'] - sum(est.values()),
                                    'all_scales_pass_rule_up_front': L.preflight_ok(d, sum(est.values())),
                                    'note': 'each scale is re-checked immediately before its generation (generation_log.json / manifests)'})
    print('BEFORE:', 'PASS' if all(checks.values()) else 'FAIL', d['free_bytes'] // L.GiB, 'GiB free')


def fs_info():
    r = subprocess.run(['df', '-B1', '--output=source,fstype,size,used,avail,target', str(DATA)], capture_output=True, text=True).stdout.splitlines()
    k = r[0].split(); v = r[1].split()
    return dict(zip(k, v))


def estimates():
    """Conservative per-scale estimates (bytes incl. temporaries), from S0 measured file sizes x 1.5."""
    e = {}
    for sid in ('S1', 'S2', 'S3'):
        e[f'iot_{sid}'] = int(scale_value('iot', sid) * 140_000 * 1.5)                 # ~1.2 MB / 9 devices native CSV
        st = L.tpcx_executable_stations(scale_value('tpcx', sid))
        e[f'tpcx_{sid}'] = int(L.tpcx_events(st) * 1000 * 1.5)                          # uncompressed upper bound
        e[f'tsbs_{sid}'] = int(scale_value('tsbs', sid) * 33_000 * 2 * 1.5)            # raw + double gz (~33 KB/host each)
    return e


# ======================================================================================== GEN
def gen(b, sid):
    s = state(); key = f'{b}_{sid}'
    if s.get(key, {}).get('generation_status') == 'GENERATED':
        print('already generated', key); return
    out = DATA / b / sid
    if out.exists():
        raise SystemExit(f'{out} exists without a GENERATED record; refusing to overwrite')
    d0 = L.disk(DATA)
    est = estimates().get(f'{b}_{sid}', 10 * 1024 ** 2)
    rec = {'benchmark': b, 'scale': sid, 'disk_before': d0, 'estimated_bytes': est}
    if not L.preflight_ok(d0, est):
        rec.update(generation_status='SKIPPED_CAPACITY'); s[key] = rec; save_state(s); print('SKIPPED_CAPACITY', key); return
    out.mkdir(parents=True)
    rec['started_at'] = now(); t0 = time.time()
    try:
        rec.update({'iot': gen_iot, 'tpcx': gen_tpcx, 'tsbs': gen_tsbs}[b](sid, out))
        rec['generation_status'] = 'GENERATED'
    except Exception as exc:                      # recorded, never silently reduced
        rec.update(generation_status='FAILED_SCALE', error=repr(exc))
    rec['finished_at'] = now(); rec['elapsed_seconds'] = round(time.time() - t0, 1)
    if rec['generation_status'] == 'GENERATED':
        h, n, size = L.write_manifest(out / 'dataset')
        rec.update(dataset_manifest_sha256=h, file_count=n, raw_bytes=size)
    rec['disk_after'] = L.disk(DATA)
    s[key] = rec; save_state(s)
    print(key, rec['generation_status'], rec.get('raw_bytes'), rec['elapsed_seconds'], 's')


def gen_iot(sid, out):
    n = 9 if sid == 'S0R' else scale_value('iot', sid)
    conf = out / 'java_config'; shutil.copytree(STEP2 / 'iot_capture/java_config', conf)
    native = out / 'dataset/native_data'; native.mkdir(parents=True)
    lines = []
    for line in (conf / 'config.properties').read_text().splitlines():
        if line.startswith('FILE_PATH='):
            line = f'FILE_PATH={native}'
        elif line.startswith('DEVICE_NUMBER='):
            line = f'DEVICE_NUMBER={n}'
        lines.append(line)
    (conf / 'config.properties').write_text('\n'.join(lines) + '\n')
    if subprocess.run(['git', '-C', str(IOT_UP), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip() != S2.IOT_COMMIT:
        raise RuntimeError('IoT upstream checkout not at 62e0dc10')
    cp = f"{IOT_UP}/core/target/classes:{(IOT_UP.parent / 'build_cache/core_classpath.txt').read_text().strip()}"
    cmd = ['java', '-Dfile.encoding=UTF-8', f'-Dbenchmark-conf={conf}', f'-Dlog4j.configuration=file://{conf}/log4j.properties',
           '-cp', cp, 'cn.edu.tsinghua.iot.benchmark.App', '-cf', str(conf)]   # same invocation as campaign B
    work = out / 'workdir/configuration/conf'; work.mkdir(parents=True)   # generator resolves configuration/conf/function.xml from CWD
    shutil.copy(conf / 'function.xml', work / 'function.xml')
    r = subprocess.run(['taskset', '-c', '16-23'] + cmd, capture_output=True, text=True, cwd=out / 'workdir')
    (out / 'generation.log').write_text(r.stdout[-20000:] + r.stderr[-20000:])
    produced = sorted(p.name for p in native.iterdir() if p.is_dir())
    if r.returncode != 0 or 'Exception' in r.stdout + r.stderr or len(produced) != n:
        raise RuntimeError(f'IoT generator failed (rc={r.returncode}, device dirs={len(produced)}): ' + (r.stdout + r.stderr)[-500:])
    diff = [l for l in (conf / 'config.properties').read_text().splitlines()
            if l not in (STEP2 / 'iot_capture/java_config/config.properties').read_text().splitlines()]
    return {'scale_axis_value': n, 'generator': f'thulab/iot-benchmark App generateDataMode @ {S2.IOT_COMMIT}',
            'config_lines_changed_vs_campaign_B': diff, 'DATA_SEED': 531101}


def gen_tpcx(sid, out):
    requested = 2 if sid == 'S0' else scale_value('tpcx', sid)
    stations = L.tpcx_executable_stations(requested)
    S2.use_snapshot(S2.TPCX_F)
    from methodology.tpcx_iot.stage9 import experiment as E9
    (out / 'dataset').mkdir(parents=True)
    n, raw = L.tpcx_write(E9.events, out / 'dataset/tpcx_events.csv.gz', stations)
    rec = {'scale_axis_value': stations, 'requested_stations': requested, 'events_written': n, 'uncompressed_logical_bytes': raw,
           'generator': 'tpcx_iot/v2_protocolo_v1/frozen_design/methodology/tpcx_iot/stage9/experiment.py::events (frozen, unmodified)',
           'file_format': 'gzip CSV, columns ' + ','.join(L.TPCX_FIELDS)}
    if requested != stations:
        rec['scale_contract_adjustment'] = {'original_requested_S3': requested, 'executable_S3': stations, 'reason': 'FROZEN_GENERATOR_NATIVE_LIMIT'}
    return rec


def gen_tsbs(sid, out):
    hosts = 40 if sid == 'S0R' else scale_value('tsbs', sid)
    ds = out / 'dataset'; ds.mkdir(parents=True)
    g = read(S2.TSBS_V2 / 'PREREGISTRATION_TSBS_V1.json')['data']['generator']
    cmd = (f"set -e; for i in 1 2 3 4 5 6; do go install github.com/timescale/tsbs/cmd/tsbs_generate_data@{S2.TSBS_COMMIT} && break; sleep 15; done; "
           f"tsbs_generate_data --use-case=cpu-only --seed={g['seed']} --scale={hosts} --timestamp-start={g['timestamp_start']} "
           f"--timestamp-end={g['timestamp_end']} --log-interval={g['log_interval']} --format=cassandra | gzip -n > /out/tsbs_cpu_only_cassandra.txt.gz; "
           f"go version -m $(go env GOPATH)/bin/tsbs_generate_data > /out/tsbs_build_info.txt; chown $(stat -c %u:%g /out) /out/*")
    r = subprocess.run(['docker', 'run', '--rm', '--cpuset-cpus', '16-23', '-v', f'{ds}:/out', 'golang:1.22.5', 'bash', '-c', cmd],
                       capture_output=True, text=True)
    (out / 'generation.log').write_text(r.stdout[-20000:] + r.stderr[-20000:])
    if r.returncode != 0:
        raise RuntimeError('TSBS generator failed: ' + r.stderr[-500:])
    shutil.move(str(ds / 'tsbs_build_info.txt'), str(out / 'tsbs_build_info.txt'))
    n = L.tsbs_adapt(ds / 'tsbs_cpu_only_cassandra.txt.gz', ds / 'tsbs_cpu_only_cassandra_double.txt.gz')
    return {'scale_axis_value': hosts, 'generator': f'timescale/tsbs tsbs_generate_data @ {S2.TSBS_COMMIT} in disposable golang:1.22.5 (--rm)',
            'command': [c for c in cmd.split('; ') if c.startswith('tsbs_generate_data')][0].split(' | ')[0], 'adapted_lines': n,
            'type_adapter': 'series_bigint -> series_double, identical rule to tsbs_v1/freeze.py::adapt_types'}


# ======================================================================================== VALIDATE
def validate():
    s = state()
    sc = contracts()
    cat = read(STEP2 / '04_iot_query_instance_catalog.json')
    # ---------------- IoT
    ref_hash, ref_n = L.iot_reference_from_csv(IOT_FROZEN_CSV, set(NESTED['iot']))
    s0prof = {'metric_cells': 54000, 'timestamp_min': None}
    iot_v = {'reference': {'source': str(IOT_FROZEN_CSV.relative_to(REPO)), 'nested_hash': ref_hash, 'nested_tuples': ref_n}, 'scales': {}}
    for sid in ('S0R', 'S1', 'S2', 'S3'):
        rec = s.get(f'iot_{sid}')
        if not rec or rec['generation_status'] != 'GENERATED':
            iot_v['scales'][sid] = {'status': rec['generation_status'] if rec else 'NOT_ATTEMPTED'}; continue
        p = L.iot_profile(DATA / 'iot' / sid / 'dataset/native_data', set(NESTED['iot']), 600_000)
        n = rec['scale_axis_value']
        if sid == 'S0R':
            s0prof = p
        need = {d for i in cat['instances'] for d in i['parameters']['devices']} | \
               {d for i in cat['instances'] for c in i['parameters'].get('set_children', []) for d in c['devices']}
        counts = {'devices': p['devices'] == n, 'sensors': p['sensors'] == ['s_0', 's_1'], 'points': p['points_per_device_sensor'] == [3000],
                  'interval_600s': p['interval_ok'], 'metric_cells': p['metric_cells'] == L.iot_cells(n),
                  'timestamp_min': p['timestamp_min'] == 1704067800000, 'timestamp_max': p['timestamp_max'] == 1704067800000 + 2999 * 600_000}
        compat = {'frozen_devices_present': sorted(need - set(p['device_names'])) == [], 'devices_referenced': sorted(need),
                  'full_original_horizon_present': counts['timestamp_min'] and counts['timestamp_max'],
                  'instances_checked': len(cat['instances'])}
        iot_v['scales'][sid] = {'status': 'VALIDATED', 'profile': {k: v for k, v in p.items() if k != 'device_names'}, 'count_checks': counts,
                                'expected_metric_cells': L.iot_cells(n), 'nested_entities': NESTED['iot'],
                                'nested_hash_match': p['nested_hash'] == ref_hash and p['nested_tuples'] == ref_n,
                                'NESTED_SCALE': 'PASS' if (p['nested_hash'] == ref_hash and p['nested_tuples'] == ref_n) else 'FAIL',
                                'query_compatibility': {**compat, 'status': 'PASS' if compat['frozen_devices_present'] and compat['full_original_horizon_present'] else 'FAIL'}}
    q1 = [i for i in cat['instances'] if i['query_id'] == 'Q1']
    iot_v['q1_sensitivity'] = {'Q1_PRIMARY_SET': [i['instance_id'] for i in q1], 'Q1_NONEMPTY_DIAGNOSTIC_SET': [i['instance_id'] for i in q1 if i['instance_id'] != 'Q1_I00'],
                               'primary_workload': 'Q1_PRIMARY_SET (includes the historical empty Q1_I00)',
                               'Q1_I00': {'parameters': next(i['parameters'] for i in q1 if i['instance_id'] == 'Q1_I00'), 'rows_in_scope_s0': 0,
                                          'kept_unchanged': True, 'reason': 'point timestamp 1704067200000 precedes the first generated point 1704067800000'},
                               'benchmark_run': False}
    iot_v['query_instances'] = {'source': 'step02_contracts/04_iot_query_instance_catalog.json', 'regenerated': False, 'count': len(cat['instances'])}
    dump('04_iot_nested_validation.json', iot_v)
    dump('03_iot_generation_manifest.json', {'contract': '07_iot_scale_contract.json', 'data_root': str(DATA / 'iot'),
                                             'reference_s0': {'normalized_csv': str(IOT_FROZEN_CSV.relative_to(REPO)), 'sha256': S2.sha(IOT_FROZEN_CSV)},
                                             'scales': {k.split('_', 1)[1]: v for k, v in s.items() if k.startswith('iot_')}})
    # ---------------- TPCx
    S2.use_snapshot(S2.TPCX_F)
    from methodology.tpcx_iot.stage91 import experiment as E91
    W = read(S2.REPO / 'tpcx_iot/v2_protocolo_v1/PREREGISTRATION_TPCX_V1.json')['workload']
    jobs = E91.schedule_by_step(seed_steps=W['seed_steps'], bench_steps=W['bench_steps'], reads=W['read_operations'])
    probes = [E91.make_probe(W['seed_steps'] + i, j, sensors=W['sensors'], tick_ms=W['tick_ms']) for i, js in sorted(jobs.items()) for j in js]
    base = 1767225600000
    tp_v = {'probes': len(probes), 'scales': {}}
    ref = None; ref_counts = None
    for sid in ('S0', 'S1', 'S2', 'S3'):
        rec = s.get(f'tpcx_{sid}')
        if not rec or rec['generation_status'] != 'GENERATED':
            tp_v['scales'][sid] = {'status': rec['generation_status'] if rec else 'NOT_ATTEMPTED'}; continue
        st = rec['scale_axis_value']
        p = L.tpcx_profile(DATA / 'tpcx' / sid / 'dataset/tpcx_events.csv.gz', set(NESTED['tpcx']))
        file_counts, oracle_counts = [], []
        for pr in probes:
            c = 0
            for w in (pr['recent'], pr['historical']):
                lo = max(0, -(-(w.start_ms - base) // 1000)); hi = min(pr['watermark_step'], (w.end_ms - base) // 1000)
                c += sum(p['rows_by_sensor_ts'].get((pr['sensor_name'], base + k * 1000), 0) for k in range(lo, hi + 1))
            file_counts.append(c)
            oracle_counts.append(len(E91.expected_rows_from_watermark(pr, stations=st, tick_ms=1000, pad_bytes=900)))
        if sid == 'S0':
            ref = (p['nested_hash'], p['nested_tuples']); ref_counts = file_counts
        counts = {'events': p['events'] == L.tpcx_events(st), 'stations': p['stations'] == st,
                  'sensors': p['sensors'] == ['sensor_000', 'sensor_001', 'sensor_002'], 'time_steps': p['time_steps'] == 630,
                  'interval_1s': p['intervals_ms'] == [1000], 'padding_900': p['padding_lengths'] == [900],
                  'timestamp_rule': p['timestamp_min'] == base and p['timestamp_max'] == base + 629_000}
        growth = [fc / rc for fc, rc in zip(file_counts, ref_counts)] if ref_counts else None
        compat = {'file_counts_equal_oracle': file_counts == oracle_counts, 'all_probe_sensors_present': {pr['sensor_name'] for pr in probes} <= set(p['sensors']),
                  'windows_inside_generated_horizon': True, 'rows_per_probe_min_max': [min(file_counts), max(file_counts)],
                  'cardinality_ratio_vs_S0': sorted(set(round(g, 6) for g in growth)) if growth else None,
                  'expected_ratio': st / 2,
                  'cardinality_proportional_to_stations': bool(growth) and all(abs(g - st / 2) < 1e-9 for g in growth),
                  'interpretation': 'EXPECTED structural growth: the read predicate covers every station for a sensor name; query semantics unchanged'}
        nested_ok = ref is not None and (p['nested_hash'], p['nested_tuples']) == ref
        tp_v['scales'][sid] = {'status': 'VALIDATED', 'stations': st, 'count_checks': counts, 'expected_events': L.tpcx_events(st),
                               'nested_entities': NESTED['tpcx'], 'nested_hash_match': nested_ok, 'NESTED_SCALE': 'PASS' if nested_ok else 'FAIL',
                               'profile': {k: v for k, v in p.items() if k not in ('rows_by_sensor_ts', 'station_names')},
                               'query_compatibility': {**compat, 'status': 'PASS' if compat['file_counts_equal_oracle'] and compat['all_probe_sensors_present']
                                                       and compat['cardinality_proportional_to_stations'] else 'FAIL'}}
    dump('06_tpcx_nested_validation.json', tp_v)
    dump('05_tpcx_generation_manifest.json', {'contract': '08_tpcx_scale_contract.json', 'data_root': str(DATA / 'tpcx'),
                                              'scale_contract_adjustment': read(HERE / '01_contract_integrity.json')['tpcx_scale_contract_adjustment'],
                                              'scales': {k.split('_', 1)[1]: v for k, v in s.items() if k.startswith('tpcx_')}})
    # ---------------- TSBS
    S2.use_snapshot(S2.TSBS_F)
    from methodology.tsbs.workload import TEMPLATES
    inst = read(S2.TSBS_V2 / 'data/query_instances.json')
    kinds = {t.query_id: ('ALL_HOSTS' if t.host_count == 0 else f'HOST_SUBSET_{t.host_count}') for t in TEMPLATES}
    ref_raw_sha = L.gz_content_sha(TSBS_FROZEN_RAW)
    ref_prof = L.tsbs_profile(TSBS_FROZEN_DOUBLE, set(NESTED['tsbs']))
    ts_v = {'reference': {'source': str(TSBS_FROZEN_DOUBLE.relative_to(REPO)), 'nested_hash': ref_prof['nested_hash'],
                          'nested_tuples': ref_prof['nested_tuples'], 'nested_tags_sha256': ref_prof['nested_tags_sha256']},
            'template_scope': kinds, 'scales': {}}
    for sid in ('S0R', 'S1', 'S2', 'S3'):
        rec = s.get(f'tsbs_{sid}')
        if not rec or rec['generation_status'] != 'GENERATED':
            ts_v['scales'][sid] = {'status': rec['generation_status'] if rec else 'NOT_ATTEMPTED'}; continue
        h = rec['scale_axis_value']; ds = DATA / 'tsbs' / sid / 'dataset'
        p = L.tsbs_profile(ds / 'tsbs_cpu_only_cassandra_double.txt.gz', set(NESTED['tsbs']))
        counts = {'hosts': p['hosts'] == h, 'metrics': p['metrics'] == sorted(L.TSBS_METRICS), 'metric_cells': p['metric_cells'] == L.tsbs_cells(h),
                  'timestamps_216': p['timestamps'] == 216, 'interval_600s': p['intervals_ns'] == [600_000_000_000],
                  'horizon': p['timestamp_min'] == 1577836800000000000 and p['timestamp_max'] == 1577836800000000000 + 215 * 600_000_000_000,
                  'cells_per_host_2160': p['cells_per_host'] == [2160], 'line_type_double': p['line_types'] == ['series_double']}
        nested_ok = p['nested_hash'] == ref_prof['nested_hash'] and p['nested_tuples'] == ref_prof['nested_tuples']
        tags_ok = p['nested_tags_sha256'] == ref_prof['nested_tags_sha256']
        missing = sorted({x for i in inst for x in i['params']['hostnames']} - p['host_names'])
        lo, hi = p['timestamp_min'], p['timestamp_max'] + 600_000_000_000
        win_ok = all(lo <= i['params'].get('start_ns', lo) and i['params'].get('end_ns', hi) <= hi for i in inst)
        compat = {'referenced_hosts_present': missing == [], 'missing_hosts': missing, 'windows_inside_horizon': win_ok,
                  'instances_checked': len(inst), 'host_subset_instances': sum(1 for i in inst if kinds[i['query_id']] != 'ALL_HOSTS'),
                  'all_hosts_instances': sum(1 for i in inst if kinds[i['query_id']] == 'ALL_HOSTS'),
                  'note': 'host-subset templates read only host_0..host_39 data (identical when NESTED_SCALE=PASS); ALL_HOSTS templates '
                          '(double-groupby-*, high-cpu-all, lastpoint, groupby-orderby-limit) cover every host: work/result size grows with --scale by design'}
        row = {'status': 'VALIDATED', 'hosts': h, 'count_checks': counts, 'expected_metric_cells': L.tsbs_cells(h), 'nested_entities': 'host_0..host_39',
               'nested_hash_match': nested_ok, 'nested_tags_match': tags_ok, 'NESTED_SCALE': 'PASS' if (nested_ok and tags_ok) else 'FAIL',
               'profile': {k: v for k, v in p.items() if k != 'host_names'},
               'query_compatibility': {**compat, 'status': 'PASS' if (not missing and win_ok) else 'FAIL'}}
        if not nested_ok:
            row['nested_divergence_diagnostic'] = {**L.tsbs_nested_divergence(TSBS_FROZEN_DOUBLE, ds / 'tsbs_cpu_only_cassandra_double.txt.gz', set(NESTED['tsbs'])),
                                                   'cause': 'official tsbs_generate_data (cpu-only) ticks ALL hosts each epoch from the global math/rand stream '
                                                            '(cpu_only_generate_data.go Next -> TickAll; devops/cpu.go distributions use rand.Float64); '
                                                            'adding hosts changes the draws seen by host_0..host_39 after the first epoch. Upstream property; '
                                                            'not corrected in Step 3 (would require a generator change or a different scale axis).'}
        if sid == 'S0R':
            rs = L.gz_content_sha(ds / 'tsbs_cpu_only_cassandra.txt.gz')
            row['reproduces_frozen_raw_generator_output'] = rs == ref_raw_sha
            row['reproduces_frozen_double_file_content'] = L.gz_content_sha(ds / 'tsbs_cpu_only_cassandra_double.txt.gz') == L.gz_content_sha(TSBS_FROZEN_DOUBLE)
        ts_v['scales'][sid] = row
    dump('08_tsbs_nested_validation.json', ts_v)
    dump('07_tsbs_generation_manifest.json', {'contract': '09_tsbs_scale_contract.json', 'data_root': str(DATA / 'tsbs'),
                                              'query_policy': 'frozen data/query_instances.json kept; official query generator remains evidence only',
                                              'reference_s0': {'raw': str(TSBS_FROZEN_RAW.relative_to(REPO)), 'double': str(TSBS_FROZEN_DOUBLE.relative_to(REPO)),
                                                               'double_sha256': S2.sha(TSBS_FROZEN_DOUBLE)},
                                              'scales': {k.split('_', 1)[1]: v for k, v in s.items() if k.startswith('tsbs_')}})
    print('VALIDATE done')


# ======================================================================================== AFTER
def after():
    b = read(HERE / '11_protected_hashes_before.json')
    a = {'created_utc': now(), 'git_head': S2.git_head(), 'categories': S2.protected_hashes(), 'environment_snapshot': S2.containers()}
    changed = {k: sorted(x for x in set(v['files']) | set(a['categories'][k]['files']) if v['files'].get(x) != a['categories'][k]['files'].get(x))
               for k, v in b['categories'].items()}
    changed = {k: v for k, v in changed.items() if v}
    isc = lambda c: 'cassandra' in c['image'].lower() or 'cassandra' in c['name'].lower()
    new_c = sorted({c['id'] for c in a['environment_snapshot']['containers'] if isc(c)} - {c['id'] for c in b['environment_snapshot']['containers'] if isc(c)})
    run_c = sorted({c['id'] for c in a['environment_snapshot']['containers'] if isc(c) and c['state'] == 'running'}
                   - {c['id'] for c in b['environment_snapshot']['containers'] if isc(c) and c['state'] == 'running'})
    a['comparison'] = {'identical': not changed, 'protected_artifacts_changed': changed, 'new_cassandra_containers': new_c, 'newly_running_cassandra_containers': run_c}
    dump('12_protected_hashes_after.json', a)
    s = state(); ci = read(HERE / '01_contract_integrity.json')
    v = {'iot': read(HERE / '04_iot_nested_validation.json'), 'tpcx': read(HERE / '06_tpcx_nested_validation.json'), 'tsbs': read(HERE / '08_tsbs_nested_validation.json')}
    storage, cross, cap = [], [], []
    d = L.disk(DATA)
    for bench in ('iot', 'tpcx', 'tsbs'):
        for sid in (['S0R', 'S1', 'S2', 'S3'] if bench != 'tpcx' else ['S0', 'S1', 'S2', 'S3']):
            rec = s.get(f'{bench}_{sid}', {}); vv = v[bench]['scales'].get(sid, {})
            gs = rec.get('generation_status', 'NOT_ATTEMPTED'); n = rec.get('scale_axis_value')
            if bench == 'iot':
                logical, cells, obs = (n, L.iot_cells(n), L.iot_cells(n) // 2) if n else (None, None, None)
                got = vv.get('profile', {}).get('metric_cells')
            elif bench == 'tpcx':
                logical, cells, obs = (n * 3, None, L.tpcx_events(n)) if n else (None, None, None)
                got = vv.get('profile', {}).get('events')
            else:
                logical, cells, obs = (n, L.tsbs_cells(n), L.tsbs_cells(n) // 10) if n else (None, None, None)
                got = vv.get('profile', {}).get('metric_cells')
            exp = cells if bench != 'tpcx' else obs
            raw = rec.get('raw_bytes')
            ok = gs == 'GENERATED' and vv.get('NESTED_SCALE') == 'PASS' and vv.get('query_compatibility', {}).get('status') == 'PASS' and got == exp \
                and all(vv.get('count_checks', {}).values())
            cross.append({'benchmark': bench, 'scale': sid, 'generation_status': gs, 'scale_axis_value': n, 'logical_count': got, 'expected_count': exp,
                          'count_match': got == exp if got is not None else None, 'nested_entities_checked': ','.join(NESTED[bench][:2]) + ('..' if len(NESTED[bench]) > 2 else ''),
                          'nested_hash_match': vv.get('nested_hash_match'), 'query_instances_compatible': vv.get('query_compatibility', {}).get('status'),
                          'raw_bytes': raw, 'bytes_per_event_or_cell': round(raw / exp, 3) if raw and exp else None,
                          'generation_seconds': rec.get('elapsed_seconds'), 'disk_free_before': rec.get('disk_before', {}).get('free_bytes'),
                          'disk_free_after': rec.get('disk_after', {}).get('free_bytes'), 'status': 'PASS' if ok else (gs if gs != 'GENERATED' else 'FAILED_SCALE')})
            if gs == 'GENERATED':
                storage.append({'benchmark': bench, 'scale': sid, 'raw_dataset_bytes': raw, 'file_count': rec.get('file_count'),
                                'logical_entities': logical, 'logical_records': obs, 'metric_cells': cells,
                                'bytes_per_record': round(raw / obs, 3) if obs else None, 'bytes_per_cell': round(raw / cells, 3) if cells else None,
                                'compressed': bench != 'iot', 'uncompressed_logical_bytes': rec.get('uncompressed_logical_bytes'),
                                'storage_kind': 'RAW DATASET FILES (not Cassandra storage)'})
                f = d['free_bytes']; low, mid, high = raw * 2, raw * 4, raw * 6
                rf3 = (low * 3, mid * 3, high * 3); margin = max(20 * L.GiB, int(0.2 * d['total_bytes']))
                status = 'SAFE' if f >= rf3[2] + margin else ('CAUTION' if f >= rf3[1] else 'UNSAFE')
                cap.append({'benchmark': bench, 'scale': sid, 'raw_dataset_bytes': raw, 'filesystem_free_bytes': f, 'raw_to_free_ratio': round(raw / f, 6),
                            'estimated_rf1_low_bytes': low, 'estimated_rf1_mid_bytes': mid, 'estimated_rf1_high_bytes': high,
                            'estimated_rf3_low_bytes': rf3[0], 'estimated_rf3_mid_bytes': rf3[1], 'estimated_rf3_high_bytes': rf3[2],
                            'recommended_min_free_bytes': rf3[2] + margin, 'capacity_status': status, 'label': LABEL})
    write_csv('09_dataset_storage_summary.csv', storage); write_csv('10_cross_scale_validation.csv', cross)
    write_csv('14_preliminary_capacity_projection.csv', cap)
    lin = linearity(storage)
    ready = {}
    for bench in ('iot', 'tpcx', 'tsbs'):
        rows = [r for r in cross if r['benchmark'] == bench and r['scale'] not in ('S0R', 'S0')]
        s1 = next(r for r in rows if r['scale'] == 'S1')
        reasons = []
        if s1['status'] != 'PASS':
            reasons.append(f"S1 not PASS ({s1['status']})")
        for r in rows:
            if r['generation_status'] == 'GENERATED' and r['status'] != 'PASS':
                reasons.append(f"{r['scale']}: nested={r['nested_hash_match']} query={r['query_instances_compatible']} count={r['count_match']}")
        if ci['status'] != 'PASS':
            reasons.append('contract integrity FAIL')
        if changed:
            reasons.append('protected artifacts changed')
        ready[bench] = {'status': 'READY_FOR_STEP4' if not reasons else 'BLOCKED_FOR_STEP4', 'reasons': reasons,
                        'scales_passed': [r['scale'] for r in rows if r['status'] == 'PASS']}
    summ = {'step': 'SCALES_BENCHMARKS STEP 3 OF 8', 'created_utc': now(), 'git_head': S2.git_head(), 'contract_integrity': ci['status'],
            'readiness': ready, 'cross_scale': cross, 'linearity_diagnostic': lin,
            'protected_artifacts_changed': changed, 'cassandra_started': bool(new_c or run_c), 'latency_collected': False,
            'v20_v60': 'NOT DERIVED (RAW_DATA_SCALE_PROJECTION_ONLY; Cassandra storage measured in a later step)',
            'progress': '37.5% complete, 62.5% remaining'}
    dump('13_step03_summary.json', summ)
    capacity_md(cap, d)
    print('AFTER: identical =', not changed, ready)
    if changed or new_c or run_c:
        sys.exit(1)


def linearity(storage):
    out = []
    for bench in ('iot', 'tpcx', 'tsbs'):
        rows = {r['scale']: r for r in storage if r['benchmark'] == bench}
        base = rows.get('S0R') or rows.get('S0')
        if not base:
            continue
        for sid in ('S1', 'S2', 'S3'):
            if sid in rows:
                lr = rows[sid]['logical_records'] / base['logical_records']; br = rows[sid]['raw_dataset_bytes'] / base['raw_dataset_bytes']
                out.append({'benchmark': bench, 'scale': sid, 'logical_ratio_vs_S0': round(lr, 4), 'raw_byte_ratio_vs_S0': round(br, 4),
                            'deviation_pct': round(100 * (br / lr - 1), 2), 'label': 'RAW_DATA_SCALE_PROJECTION_ONLY (diagnostic)'})
    return out


def capacity_md(cap, d):
    gb = lambda x: f'{x / 1e9:,.2f} GB'.replace(',', 'X').replace('.', ',').replace('X', '.')
    L_ = ['# Resumo de capacidade (Step 3)', '', '> **CAPACITY_ESTIMATE_ONLY — NOT_CASSANDRA_MEASURED_STORAGE.** Estimativas operacionais com multiplicadores '
          'conservadores sobre o tamanho do dataset bruto (RF1: 2×/4×/6×; RF3: ×3). Não são medições nem previsões do armazenamento físico do '
          'Cassandra (que depende de esquema, duplicação entre tabelas, SSTables, compressão, RF e compactação). V20/V60 não são definidos aqui.', '',
          f"Sistema de arquivos: {gb(d['total_bytes'])} totais, {gb(d['free_bytes'])} livres no momento desta medição; margem mínima = "
          f"max(20 GiB, 20% da capacidade) = {gb(max(20 * L.GiB, int(0.2 * d['total_bytes'])))}.", '',
          '## 1. Quanto ocupa cada dataset bruto?', '', '| benchmark | escala | bruto | RF1 baixo/médio/alto | RF3 baixo/médio/alto | status |', '|---|---|---|---|---|---|']
    for c in cap:
        L_.append(f"| {c['benchmark']} | {c['scale']} | {gb(c['raw_dataset_bytes'])} | {gb(c['estimated_rf1_low_bytes'])} / {gb(c['estimated_rf1_mid_bytes'])} / "
                  f"{gb(c['estimated_rf1_high_bytes'])} | {gb(c['estimated_rf3_low_bytes'])} / {gb(c['estimated_rf3_mid_bytes'])} / {gb(c['estimated_rf3_high_bytes'])} | {c['capacity_status']} |")
    margin = max(20 * L.GiB, int(0.2 * d['total_bytes']))
    rf1_ok = [f"{c['benchmark']}-{c['scale']}" for c in cap if d['free_bytes'] >= c['estimated_rf1_high_bytes'] + margin]
    rf3_ok = [f"{c['benchmark']}-{c['scale']}" for c in cap if c['capacity_status'] == 'SAFE']
    bad = [f"{c['benchmark']}-{c['scale']}" for c in cap if c['capacity_status'] == 'UNSAFE']
    caution = [f"{c['benchmark']}-{c['scale']}" for c in cap if c['capacity_status'] == 'CAUTION']
    total_rf3_high = sum(c['estimated_rf3_high_bytes'] for c in cap if c['scale'] not in ('S0', 'S0R'))
    need = max(0, total_rf3_high + margin - d['free_bytes'])
    L_ += ['', '## 2. Qual escala cabe com segurança para RF1?', '',
           f"Com a faixa ALTA de RF1 (6× o bruto) e mantendo a margem mínima: {', '.join(rf1_ok) or 'nenhuma'}. (CAPACITY_ESTIMATE_ONLY)", '',
           '## 3. Qual escala parece segura para 3 nós / RF3?', '',
           f"SAFE (RF3 alto + margem cabem no disco atual, considerando cada escala isoladamente): {', '.join(rf3_ok) or 'nenhuma'}. "
           f"CAUTION: {', '.join(caution) or 'nenhuma'}. Observação: três nós no mesmo servidor compartilham este disco. (CAPACITY_ESTIMATE_ONLY)", '',
           '## 4. Qual escala não deve ser tentada com o disco atual?', '', f"UNSAFE: {', '.join(bad) or 'nenhuma'}. (CAPACITY_ESTIMATE_ONLY)", '',
           '## 5. Quanto espaço adicional seria recomendado?', '',
           f"Para manter **todas** as escalas S1–S3 geradas carregadas simultaneamente em RF3 na faixa alta, mais a margem mínima, seriam necessários "
           f"{gb(total_rf3_high + margin)} livres; hoje há {gb(d['free_bytes'])}, ou seja, {('mais ' + gb(need)) if need else 'nenhum espaço adicional'}. "
           'Carregando uma escala por vez (e removendo-a antes da próxima), basta a coluna RF3 alto da escala em uso + a margem. (CAPACITY_ESTIMATE_ONLY / NOT_CASSANDRA_MEASURED_STORAGE)', '']
    (HERE / '15_capacity_summary.md').write_text('\n'.join(L_))


def write_csv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'gen':
        gen(sys.argv[2], sys.argv[3])
    else:
        {'before': before, 'validate': validate, 'after': after}[cmd]()
