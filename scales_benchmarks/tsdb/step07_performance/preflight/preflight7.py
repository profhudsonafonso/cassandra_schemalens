"""Step 7A read-only preflight: capacity, swap remediation plan, cleanup-plan verification, campaign estimates.

    python preflight7.py all
Writes ONLY under step07_performance/preflight/. Never changes containers, keyspaces or host settings.
The keyspace inventory of the (stopped) nodes is read through temporary read-only containers mounting each named volume
with `:ro` and `--network none` (inventory files given as arguments when already captured).
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP7 = HERE.parent
REPO = STEP7.parents[2]
S5 = REPO / 'scales_benchmarks/tsdb/step05_cluster'
S6 = REPO / 'scales_benchmarks/tsdb/step06_storage_calibration'
IMG = 'cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455fc11ff8041fc'
NODES = ['sl_scales_tsdb_rf3_n1', 'sl_scales_tsdb_rf3_n2', 'sl_scales_tsdb_rf3_n3']
GiB = 1024 ** 3


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout


def dump(name, obj):
    (HERE / name).write_text(json.dumps(obj, indent=2, sort_keys=True, default=str) + '\n')


def inventory():
    """{node: {keyspace: (allocated_bytes, snapshot_files)}} read-only from the named volumes."""
    out = {}
    for i, n in enumerate(NODES, 1):
        txt = sh(['docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'sh', '-v', f'sl_scales_tsdb_rf3_n{i}_data:/var/lib/cassandra:ro', IMG, '-c',
                  'cd /var/lib/cassandra/data && for k in *; do echo "$k $(du -sB1 $k | cut -f1) $(find $k -path "*/snapshots/*" -type f | wc -l)"; done; '
                  'echo "__commitlog $(du -sB1 /var/lib/cassandra/commitlog | cut -f1) 0"'])
        out[n] = {p[0]: (int(p[1]), int(p[2])) for p in (l.split() for l in txt.splitlines()) if len(p) == 3}
    return out


def disk():
    st = os.statvfs(str(REPO)); total = st.f_blocks * st.f_frsize; free = st.f_bavail * st.f_frsize
    return {'device': '/dev/nvme0n1p2 (single shared filesystem: datasets, Docker root, 3 volumes, commitlogs, outputs)',
            'total_bytes': total, 'free_bytes': free, 'reserve_bytes': max(20 * GiB, int(0.2 * total)), 'usable_above_reserve_bytes': free - max(20 * GiB, int(0.2 * total))}


def cleanup(inv):
    plan = json.loads((S6 / 'manifests/CLEANUP_PLAN.json').read_text())
    owned = [json.loads(l) for l in (S6 / 'manifests/OWNED_KEYSPACES.jsonl').read_text().splitlines()]
    pk = [i['keyspace'] for i in plan['keyspaces']]
    smoke = sorted({o['keyspace'] for o in owned if o['owner'] == 'STEP6_SMOKE'} & set(inv[NODES[0]]))
    archived_ok = all(sha(S6 / i['archived_run_json']) == i['archived_sha256'] for i in plan['keyspaces'])
    s6_on_disk = sorted(k for k in inv[NODES[0]] if k.startswith('sl_s6_'))
    keep = sorted(k for k in inv[NODES[0]] if not k.startswith('sl_s6_') and not k.startswith('system') and k != '__commitlog')
    out = {'created_utc': now(), 'step6_plan_sha256': sha(S6 / 'manifests/CLEANUP_PLAN.json'),
           'step6_plan_sha256_recorded_at_creation': 'b698b1fe58e963b1f314ab0d3c254f660f865a65127e19686767ac3b324deee2',
           'plan_keyspaces': len(pk), 'plan_keyspaces_on_all_nodes': all(k in inv[n] for k in pk for n in NODES),
           'archived_run_json_hashes_ok': archived_ok, 'snapshot_files_in_plan_keyspaces': sum(inv[n][k][1] for n in NODES for k in pk),
           'plan_allocated_bytes_now': sum(inv[n][k][0] for n in NODES for k in pk),
           'step6_smoke_keyspaces_not_in_plan': smoke, 'smoke_allocated_bytes': sum(inv[n][k][0] for n in NODES for k in smoke),
           'all_sl_s6_on_disk': len(s6_on_disk), 'plan_plus_smoke_equals_all_sl_s6': sorted(pk + smoke) == s6_on_disk,
           'kept_never_removed': {'keyspaces': keep, 'allocated_bytes': sum(inv[n][k][0] for n in NODES for k in keep),
                                  'reason': 'Step 1-5 evidence keyspaces and test keyspace (not campaign-temporary); system keyspaces; datasets on host untouched'},
           'proposed_command': {'step6_plan': f"scales_benchmarks/tsdb/step06_storage_calibration/run_step06.sh cleanup --confirm {sha(S6 / 'manifests/CLEANUP_PLAN.json')}",
                                'smoke': 'run_step07.sh cleanup --confirm <sha256 of preflight/CLEANUP_SMOKE_PLAN.json> (same procedure, the 7 smoke keyspaces)',
                                'procedure': 'DROP KEYSPACE (auto_snapshot) -> nodetool clearsnapshot -t dropped-* -- <ks> on each node -> measure free bytes before/after; no Docker prune'},
           'authorization': 'NOT GRANTED YET'}
    out['status'] = 'VERIFIED' if out['plan_keyspaces_on_all_nodes'] and archived_ok and out['plan_plus_smoke_equals_all_sl_s6'] else 'MISMATCH'
    dump('CLEANUP_VERIFICATION.json', out)
    dump('CLEANUP_SMOKE_PLAN.json', {'created_utc': now(), 'keyspaces': smoke, 'owner': 'STEP6_SMOKE (OWNED_KEYSPACES.jsonl)',
                                     'allocated_bytes': out['smoke_allocated_bytes'], 'measurements_used': 'none (live smoke tests before the Step 6 freeze)'})
    return out


def swap():
    info = json.loads(sh(['docker', 'info', '--format', '{{json .}}']))
    cur = {n: json.loads(sh(['docker', 'inspect', '-f', '{{json .HostConfig}}', n])) for n in NODES}
    out = {'created_utc': now(), 'docker_server': info.get('ServerVersion'), 'kernel': info.get('KernelVersion'), 'cgroup_version': info.get('CgroupVersion'),
           'cgroup_driver': info.get('CgroupDriver'), 'swap_limit_support': info.get('SwapLimit'), 'host_swap': sh(['swapon', '--show']).strip(),
           'host_vm_swappiness': sh(['sysctl', '-n', 'vm.swappiness']).strip(),
           'current': {n: {'Memory': c['Memory'], 'MemorySwap': c['MemorySwap'], 'CpusetCpus': c['CpusetCpus']} for n, c in cur.items()},
           'observed_problem': 'MemorySwap = 12 GiB (6 GiB RAM + 6 GiB swap); Step 6: ~0.5 GB swapped per node, ~18k major faults, JVM pauses 60-90 s',
           'proposed': {'memory': '6g', 'memory_swap': '6g (no swap allowance: cgroup memory.swap.max = 0)', 'jvm_heap': '2G (unchanged, MAX_HEAP_SIZE env)',
                        'unchanged': 'image digest, cpusets, network/IPs, volumes, cluster name, DC/rack, snitch, HEAP_NEWSIZE, labels',
                        'host': 'vm.swappiness and host swap NOT changed'},
           'commands': [f'docker update --memory 6g --memory-swap 6g {n}' for n in NODES] +
                       ['start sequentially (seed first) with cluster_ctl cold-restart procedure'],
           'verification': ['docker inspect HostConfig.MemorySwap == 6442450944', 'cgroup memory.swap.max == 0', 'cgroup memory.swap.current == 0 after start',
                            'memory.events oom/oom_kill unchanged', 'all 3 UN, schema agreement, driver discovers 3, replica endpoints 3'],
           'failure_status': 'BLOCKED_SWAP_REMEDIATION (no latency measurement)', 'authorization': 'NOT GRANTED YET'}
    dump('SWAP_PLAN.json', out)
    return out


def estimates(cap):
    """Operation counts and runtime lower bounds per benchmark/scale, from Step 5 timings and Step 6 loads (no latency)."""
    tsbs = list(csv.DictReader((HERE / 'TSBS_REQUEST_COUNTS.csv').open()))
    st6 = {(r['benchmark'], r['scale']): r for r in csv.DictReader((S6 / 'analysis/STEP7_REQUIREMENTS.csv').open())}
    agg = [r for r in csv.DictReader((S6 / 'analysis/STORAGE_AGGREGATE_SCALES.csv').open()) if r['phase'] in ('after_load', 'after_ingestion')]
    rows = []
    events = {'S0': 3780, 'S1': 37800, 'S2': 378000, 'S3': 945000}
    for s in ('S0', 'S1', 'S2', 'S3'):
        # IoT: fixed-population queries (devices d_0..d_8) => per-repetition window ~ Step 5 (1 000 s) at every scale
        uni = sum(float(r['aggregate_allocated_bytes']) for r in agg if r['benchmark'] == 'iot' and r['scale'] == s)
        aa = next(float(r['aggregate_allocated_bytes']) for r in agg if r['benchmark'] == 'iot' and r['scale'] == s and r['deployment'] == 'R3H_38939db96444')
        rows.append({'benchmark': 'iot', 'scale': s, 'variants': 6, 'physical_keyspaces': 5, 'timed_operations': 412200,
                     'protocol': '5 reps x (10 warm-up + 60 rounds) x 229 instances x 6 variants (frozen)', 'est_load_h': float(st6[('iot', s)]['estimated_load_hours_universe']) * 1.25,
                     'est_measure_h': 5 * (1000 + 95) / 3600, 'retained_bytes': uni + aa, 'feasible_frozen': True,
                     'note': 'queries name devices d_0..d_8 only: fixed-population workload; latency not expected to scale with devices'})
        # TPCx: 60 runs (12 variants x 5 reps) with fresh keyspaces; frozen synchronous ingestion with SQLite outbox (~230-300 ev/s)
        ev = events[s]; dyn = ev * 500 / 630; seed = ev * 130 / 630
        per_run_h = (seed / 260 + dyn / 260 + 60) / 3600
        uni = sum(float(r['aggregate_allocated_bytes']) for r in agg if r['benchmark'] == 'tpcx' and r['scale'] == s)
        base = next(float(r['aggregate_allocated_bytes']) for r in agg if r['benchmark'] == 'tpcx' and r['scale'] == s and r['deployment'] == 'b_tpcx_logical_raw')
        h119 = next(float(r['aggregate_allocated_bytes']) for r in agg if r['benchmark'] == 'tpcx' and r['scale'] == s and r['deployment'] == 'h_119222012d4e')
        rows.append({'benchmark': 'tpcx', 'scale': s, 'variants': 12, 'physical_keyspaces': 60, 'timed_operations': 60 * 120,
                     'protocol': '5 reps x 12 variants, fresh keyspace per run: seed 130 steps, dynamic 500 steps measured, 120 reads / 2 threads (frozen)',
                     'est_load_h': 0, 'est_measure_h': 60 * per_run_h, 'retained_bytes': 5 * (uni + base + h119), 'outbox_bytes': 60 * ev * 1560,
                     'feasible_frozen': 60 * per_run_h < 48,
                     'note': 'seed via frozen persist_all with outbox (~260 ev/s assumed); count_all uses COUNT(*) (timeout risk >= S2); reads scale with stations'})
        # TSBS: one Step-5 round = 32 classes x 26 variants; request-linear lower bound
        sc = s if s != 'S0' else 'S0'
        per_round = sum(float(r['est_ms_linear_in_requests'] or 0) for r in tsbs if r['scale'] == sc) / 1000 / 3
        uni = sum(float(r['aggregate_allocated_bytes']) for r in agg if r['benchmark'] == 'tsbs' and r['scale'] == s)
        aa = next(float(r['aggregate_allocated_bytes']) for r in agg if r['benchmark'] == 'tsbs' and r['scale'] == s and r['deployment'] == 'H_b232019d3428')
        req = sum(int(r['requests']) for r in tsbs if r['scale'] == sc)
        rows.append({'benchmark': 'tsbs', 'scale': s + '-N', 'variants': 26, 'physical_keyspaces': 26, 'timed_operations': 5 * 12 * 32 * 26,
                     'protocol': '5 reps x (2 warm-up + 12 rounds) x 32 classes x 26 variants (frozen V2/V3 deviation)',
                     'cql_requests_per_full_instance_pass': req, 'est_load_h': float(st6[('tsbs', s)]['estimated_load_hours_universe']) * 26 / 25,
                     'est_s_per_round_lower_bound': per_round, 'est_measure_h': 5 * 14 * per_round / 3600 + 5 * 95 / 3600, 'retained_bytes': uni + aa,
                     'feasible_frozen': 5 * 14 * per_round / 3600 < 48,
                     'note': '36 of 96 instance keys are complete-roster: requests grow ~linearly with hosts; estimate is a LOWER bound (rows per request also grow)'})
    with (HERE / 'CAMPAIGN_ESTIMATES.csv').open('w', newline='') as f:
        keys = []
        for r in rows:
            keys += [k for k in r if k not in keys]
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    return rows


def main():
    inv_files = sys.argv[2:]
    inv = inventory()
    d = disk(); cl = cleanup(inv); sw = swap(); est = estimates(d)
    after = d['usable_above_reserve_bytes'] + cl['plan_allocated_bytes_now'] + cl['smoke_allocated_bytes']
    dump('CAPACITY_PREFLIGHT.json', {'created_utc': now(), **d, 'usable_after_full_step6_cleanup_bytes': after,
                                     'existing_cassandra_bytes_per_node': {n: sum(v[0] for v in inv[n].values()) for n in NODES},
                                     'commitlog_bytes_per_node': {n: inv[n].get('__commitlog', (0, 0))[0] for n in NODES},
                                     'per_benchmark_scale_retained_bytes': {f"{r['benchmark']} {r['scale']}": r['retained_bytes'] for r in est},
                                     'tpcx_outbox_bytes': {f"tpcx {r['scale']}": r.get('outbox_bytes') for r in est if r['benchmark'] == 'tpcx'},
                                     'gate_rule': 'reserve = max(20 GiB, 20%); per benchmark-scale peak = retained + largest deployment (compaction) + 24 GiB commitlog + outputs'})
    print('preflight7 written:', {'usable_now_GB': round(d['usable_above_reserve_bytes'] / 1e9, 1), 'usable_after_cleanup_GB': round(after / 1e9, 1),
                                  'cleanup': cl['status']})


if __name__ == '__main__':
    main()
