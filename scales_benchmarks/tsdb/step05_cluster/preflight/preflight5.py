"""Step 5A - hardware and disk preflight + resource policy for the 3-node RF3 cluster.

    python preflight5.py hardware   # HARDWARE_PREFLIGHT.json (lscpu/free/df/docker info/ps/stats + resource policy)
    python preflight5.py disk       # DISK_PREFLIGHT.json (unique filesystems, reserve, RF3 S0 peak estimate)
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP5 = HERE.parent
REPO = STEP5.parents[2]
_s = importlib.util.spec_from_file_location('pf4', REPO / 'scales_benchmarks/tsdb/step04_single_node/preflight/preflight.py')
PF4 = importlib.util.module_from_spec(_s); _s.loader.exec_module(PF4)

NODES = ['sl_scales_tsdb_rf3_n1', 'sl_scales_tsdb_rf3_n2', 'sl_scales_tsdb_rf3_n3']
# Same per-node allocation as Step 4 (4 logical CPUs = 2 HT P-cores, 6 GB, heap 2 GB); no overlap with the client.
POLICY = {'resource_policy': 'STEP4_EQUIVALENT_PER_NODE (each node = 2 hyper-threaded P-cores, 6 GB limit, 2 GB heap)',
          'per_node_cpu': {'sl_scales_tsdb_rf3_n1': '0-3', 'sl_scales_tsdb_rf3_n2': '4-7', 'sl_scales_tsdb_rf3_n3': '12-15'},
          'per_node_ram': '6g', 'per_node_heap': '2G', 'per_node_heap_newsize': '400M',
          'aggregate_cluster_resources': {'logical_cpus': 12, 'container_memory_gb': 18, 'jvm_heap_gb': 6},
          'client_resources': {'benchmark_client_cpus': [8, 9, 10, 11], 'note': 'same client affinity as Step 4 (P-cores 4-5)'},
          'oracle_analysis_monitoring_cpus': list(range(16, 24)), 'os_reserve': 'E-cores 16-23 shared with analysis/monitoring (not used by Cassandra or the client)'}


def now():
    return datetime.now(timezone.utc).isoformat()


def sh(cmd, timeout=120):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return r.stdout


def cpu_topology():
    rows = [l.split() for l in sh(['lscpu', '-e=CPU,CORE,SOCKET,NODE,MAXMHZ']).splitlines()[1:]]
    return [{'cpu': int(r[0]), 'core': int(r[1]), 'socket': int(r[2]), 'node': int(r[3]), 'max_mhz': r[4] if len(r) > 4 else None} for r in rows]


def overlap(policy, topo):
    core_of = {t['cpu']: t['core'] for t in topo}
    def cpus(s):
        a, b = s.split('-'); return set(range(int(a), int(b) + 1))
    sets = {n: cpus(c) for n, c in policy['per_node_cpu'].items()}
    sets['client'] = set(policy['client_resources']['benchmark_client_cpus'])
    sets['analysis'] = set(policy['oracle_analysis_monitoring_cpus'])
    out = {'logical_cpu_overlap': [], 'physical_core_overlap': []}
    names = list(sets)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if sets[a] & sets[b]:
                out['logical_cpu_overlap'].append([a, b, sorted(sets[a] & sets[b])])
            ca, cb = {core_of[c] for c in sets[a]}, {core_of[c] for c in sets[b]}
            if ca & cb:
                out['physical_core_overlap'].append([a, b, sorted(ca & cb)])
    out['none'] = not out['logical_cpu_overlap'] and not out['physical_core_overlap']
    return out


def hardware():
    topo = cpu_topology()
    mem = {l.split(':')[0]: l.split(':')[1].strip() for l in Path('/proc/meminfo').read_text().splitlines()[:5]}
    info = json.loads(sh(['docker', 'info', '--format', '{{json .}}']) or '{}')
    ps = sh(['docker', 'ps', '-a', '--format', '{{.Names}}\t{{.Image}}\t{{.Status}}']).strip().splitlines()
    stats = sh(['docker', 'stats', '--no-stream', '--format', '{{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}\t{{.BlockIO}}']).strip().splitlines()
    running = [l.split('\t') for l in ps if '\tUp' in l]
    interfering = [{'name': r[0], 'image': r[1], 'status': r[2], 'classification': 'FOREIGN_RUNNING (not stopped; not authorized)'} for r in running
                   if not r[0].startswith('sl_scales_tsdb_rf3')]
    ov = overlap(POLICY, topo)
    p_cores = sorted({t['core'] for t in topo if t['cpu'] < 16}); e_cores = sorted({t['core'] for t in topo if t['cpu'] >= 16})
    mem_avail_gb = int(mem['MemAvailable'].split()[0]) / 1024 / 1024
    fits = len(topo) >= 24 and mem_avail_gb >= 18 + 8 and ov['none']
    out = {'created_utc': now(), 'lscpu': sh(['lscpu']), 'cpu_topology': topo,
           'cpu_summary': {'logical_cpus': len(topo), 'physical_cores': len({t['core'] for t in topo}),
                           'p_cores_ht': {'cores': p_cores, 'logical': list(range(16))}, 'e_cores': {'cores': e_cores, 'logical': list(range(16, 24))}},
           'free_h': sh(['free', '-h']), 'meminfo': mem, 'mem_available_gb': round(mem_avail_gb, 1),
           'df_B1': sh(['df', '-B1']), 'docker_info': {k: info.get(k) for k in ('DockerRootDir', 'Driver', 'NCPU', 'MemTotal', 'ServerVersion', 'OperatingSystem')},
           'docker_ps_a': ps, 'docker_stats': stats, 'interfering_workloads': interfering,
           'foreign_stopped_step4': json.loads((REPO / 'scales_benchmarks/tsdb/step04_single_node/manifests/FOREIGN_CONTAINERS.json').read_text())['containers'],
           'foreign_stopped_still_stopped': all(not any(l.startswith(n + '\t') and '\tUp' in l for l in ps)
                                                for n in ('schemalens-rubis-cassandra', 'schemalens_tpcx_cassandra')),
           **POLICY, 'resource_overlap': ov, 'loadavg': os.getloadavg(),
           'preferred_configuration_fits': fits,
           'readiness': 'READY' if fits else 'BLOCKED_RESOURCES'}
    (HERE / 'HARDWARE_PREFLIGHT.json').write_text(json.dumps(out, indent=2, sort_keys=True, default=str) + '\n')
    print('HARDWARE', out['readiness'], 'interfering:', [i['name'] for i in interfering], 'overlap none:', ov['none'])
    return out


def rf3_s0_peak_estimate():
    """Peak for the largest S0 universe (TSBS, 26 keyspaces) at RF3 from the Step 4 measured footprint (estimate)."""
    rows = list(__import__('csv').DictReader((REPO / 'scales_benchmarks/tsdb/step04_single_node/preflight/CAPACITY_PROJECTION_RF1_RF3.csv').open()))
    return max(int(r['rf3_single_host_peak_bytes']) for r in rows if r['scale'] == 'S0')


def disk_roles():
    """Same role/device logic as Step 4 (PF4.fs_of / PF4.docker_root) but WITHOUT writing into the Step 4 folder."""
    roles = {'dataset_root': REPO / 'scales_benchmarks_data', 'docker_root_dir': PF4.docker_root(), 'cassandra_data_volume': PF4.docker_root(),
             'commitlog': PF4.docker_root(), 'temporary_files': '/tmp', 'benchmark_outputs': STEP5}
    entries = {r: PF4.fs_of(p) for r, p in roles.items()}
    uniq = {}
    for role, e in entries.items():
        u = uniq.setdefault((e['st_dev'], e['device']), {'device': e['device'], 'mount': e['mount'], 'total_bytes': e['total_bytes'],
                                                          'free_bytes': e['free_bytes'], 'roles': []})
        u['roles'].append(role)
    fss = list(uniq.values())
    for f in fss:
        f['reserve_bytes'] = PF4.reserve(f['total_bytes']); f['usable_above_reserve_bytes'] = f['free_bytes'] - f['reserve_bytes']
    return {'roles': entries, 'unique_filesystems': fss, 'unique_filesystem_count': len(fss)}


def disk():
    d = disk_roles()                                   # unique filesystems by device; writes ONLY inside step05
    fs = d['unique_filesystems']
    peak = rf3_s0_peak_estimate()
    for f in fs:
        f['projected_rf3_s0_peak_bytes'] = peak
        f['free_after_peak_bytes'] = f['free_bytes'] - peak
        f['passes_reserve'] = f['free_after_peak_bytes'] >= f['reserve_bytes']
    out = {**d, 'created_utc': now(), 'step': 5, 'volumes': 'named docker volumes sl_scales_tsdb_rf3_n{1,2,3}_data -> same physical filesystem as DockerRootDir',
           'independent_physical_capacity': False,
           'components_in_peak': ['3 replicas', 'all keyspaces of one benchmark materialised together', '3 commitlogs (<= 8 GiB each)',
                                  'compaction headroom (largest keyspace per node)', 'benchmark outputs', 'docker overhead (in free-space measurement)'],
           'safe_abort_threshold': 'abort when free < reserve (checked before every load/repetition and every telemetry sample)',
           'status': 'PASS' if all(f['passes_reserve'] for f in fs) else 'FAIL'}
    (HERE / 'DISK_PREFLIGHT.json').write_text(json.dumps(out, indent=2, sort_keys=True, default=str) + '\n')
    print('DISK', out['status'], [(f['device'], f['free_bytes'] // 2**30, f['reserve_bytes'] // 2**30) for f in fs])
    return out


if __name__ == '__main__':
    {'hardware': hardware, 'disk': disk}[sys.argv[1]]()
