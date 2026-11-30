"""Step 6 preflight (writes ONLY under step06_storage_calibration/).

    python preflight6.py hardware   -> preflight/HARDWARE_PREFLIGHT.json
    python preflight6.py disk       -> preflight/DISK_PREFLIGHT.json (+ appended to preflight/DISK_PREFLIGHT_HISTORY.jsonl)
    python preflight6.py cluster    -> preflight/CLUSTER_PREFLIGHT.json (UN, schema agreement, tokens, driver discovery, replicas)
"""
from __future__ import annotations

import csv
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP6 = HERE.parent
sys.path.insert(0, str(STEP6))
import common6 as C  # noqa: E402

_s = importlib.util.spec_from_file_location('pf5', C.STEP5 / 'preflight/preflight5.py')
PF5 = importlib.util.module_from_spec(_s); _s.loader.exec_module(PF5)       # functions only; nothing is written by import
_s = importlib.util.spec_from_file_location('pf4', C.STEP4 / 'preflight/preflight.py')
PF4 = importlib.util.module_from_spec(_s); _s.loader.exec_module(PF4)


def hardware():
    topo = PF5.cpu_topology()
    mem = {l.split(':')[0]: l.split(':')[1].strip() for l in Path('/proc/meminfo').read_text().splitlines()[:5]}
    info = json.loads(PF5.sh(['docker', 'info', '--format', '{{json .}}']) or '{}')
    ps = PF5.sh(['docker', 'ps', '-a', '--format', '{{.Names}}\t{{.Image}}\t{{.Status}}']).strip().splitlines()
    stats = PF5.sh(['docker', 'stats', '--no-stream', '--format', '{{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}']).strip().splitlines()
    insp = {n: json.loads(PF5.sh(['docker', 'inspect', n]))[0]['HostConfig'] for n in C.NODES}
    pol = dict(PF5.POLICY); pol['loader_worker_cpus'] = C.CFG['loader']['worker_cpus']
    ov = PF5.overlap(PF5.POLICY, topo)
    nodes_ok = all(insp[n]['CpusetCpus'] == PF5.POLICY['per_node_cpu'][n] and insp[n]['Memory'] == 6 * 1024 ** 3 for n in C.NODES)
    out = {'created_utc': C.now(), 'lscpu': PF5.sh(['lscpu']), 'free_h': PF5.sh(['free', '-h']), 'df_B1': PF5.sh(['df', '-B1']),
           'meminfo': mem, 'docker_info': {k: info.get(k) for k in ('DockerRootDir', 'Driver', 'NCPU', 'MemTotal', 'ServerVersion')},
           'docker_ps_a': ps, 'docker_stats': stats, **pol, 'resource_overlap': ov,
           'node_container_limits': {n: {'cpuset': insp[n]['CpusetCpus'], 'memory': insp[n]['Memory']} for n in C.NODES},
           'step5_policy_preserved': nodes_ok,
           'loader_note': 'client = 4 loader processes pinned to CPUs 8-11 (the Step 5 client CPUs); monitor/analysis on E-cores 16-23',
           'interfering_workloads': [l for l in ps if '\tUp' in l and not l.startswith('sl_scales_tsdb_rf3')],
           'readiness': 'READY' if nodes_ok and ov['none'] else 'BLOCKED_RESOURCES'}
    C.dump(HERE / 'HARDWARE_PREFLIGHT.json', out)
    print('HARDWARE', out['readiness'], out['interfering_workloads'])


def existing_campaign_bytes():
    """Allocated bytes already held by campaign keyspaces on the three nodes (measured, not projected)."""
    tot = {}
    for n in C.NODES:
        out = C.K.sh(['docker', 'exec', n, 'sh', '-c', 'du -sB1 /var/lib/cassandra/data /var/lib/cassandra/commitlog 2>/dev/null'], check=False)
        tot[n] = {p: int(b) for b, p in (l.split() for l in out.splitlines() if l.strip())}
    return tot


def disk(where='manual'):
    roles = {'dataset_files': C.DATA, 'docker_root_dir': PF4.docker_root(), 'cassandra_data_volumes': PF4.docker_root(),
             'commitlogs': PF4.docker_root(), 'temporary_files': C.TMP if C.TMP.exists() else C.DATA, 'benchmark_outputs': STEP6}
    entries = {r: PF4.fs_of(p) for r, p in roles.items()}
    uniq = {}
    for role, e in entries.items():
        u = uniq.setdefault((e['st_dev'], e['device']), {'device': e['device'], 'mount': e['mount'], 'total_bytes': e['total_bytes'],
                                                          'free_bytes': e['free_bytes'], 'roles': []})
        u['roles'].append(role)
    fss = list(uniq.values())
    for f in fss:
        f['reserve_bytes'] = max(20 * C.GiB, int(0.2 * f['total_bytes'])); f['usable_above_reserve_bytes'] = f['free_bytes'] - f['reserve_bytes']
    out = {'created_utc': C.now(), 'where': where, 'roles': entries, 'unique_filesystems': fss, 'unique_filesystem_count': len(fss),
           'capacity_counted_once': True, 'docker_volumes_independent_capacity': False,
           'existing_cassandra_allocated_bytes_per_node': existing_campaign_bytes(),
           'step5_reported_usable_above_reserve_bytes': 188_720_000_000, 'note': 'Step 5 value is historical; recomputed above'}
    out['status'] = 'PASS' if len(fss) >= 1 and all(f['usable_above_reserve_bytes'] > 0 for f in fss) else 'FAIL'
    C.dump(HERE / 'DISK_PREFLIGHT.json', out); C.append_jsonl(HERE / 'DISK_PREFLIGHT_HISTORY.jsonl', {k: out[k] for k in ('created_utc', 'where', 'status')} |
                                                              {'free_bytes': fss[0]['free_bytes'], 'usable': fss[0]['usable_above_reserve_bytes']})
    print('DISK', out['status'], [(f['device'], f['free_bytes'] // 2 ** 30, f['reserve_bytes'] // 2 ** 30, f['roles']) for f in fss])
    return out


def cluster():
    """Step 6's own verification (Step 5 cluster_ctl.verify is NOT called: it appends to Step 5 evidence)."""
    raw = {n: {c: C.nodetool(n, c) for c in ('status', 'describecluster', 'info')} for n in C.NODES}
    views = {n: C.K.status_map(n) for n in C.NODES}; ips = {x['ip'] for x in C.K.CFG['nodes']}
    names = {n: re.search(r'Name:\s*(\S+)', v['describecluster']).group(1) for n, v in raw.items()}
    versions = {n: sorted(set(re.findall(r'^\s+([0-9a-f-]{36}):', v['describecluster'], re.M))) for n, v in raw.items()}
    ring = C.nodetool(C.NODES[0], 'ring')
    tokens_per_ip = {ip: len(re.findall(rf'^{re.escape(ip)}\s', ring, re.M)) for ip in ips}
    sys.path.insert(0, str(C.STEP5)); import cluster_env as KE  # noqa: E402
    KE.patch_driver(HERE / 'driver_logs')
    from cassandra.cluster import Cluster
    cl = Cluster(['127.0.0.1']); s = cl.connect()                    # adapter: 3 contact points, refuses < 3 hosts
    hosts = sorted(h.address for h in cl.metadata.all_hosts() if h.is_up)
    rep = dict(s.execute("SELECT replication FROM system_schema.keyspaces WHERE keyspace_name='sl_s5_rf3_check'").one().replication)
    prof = cl.profile_manager.profiles[list(cl.profile_manager.profiles)[0]]
    from cassandra import ConsistencyLevel
    cl.shutdown()
    ends = {k: sorted(C.nodetool(C.NODES[0], 'getendpoints', 'sl_s5_rf3_check', 't', k).split()) for k in ('key_0000', 'key_0500', 'key_0999')}
    checks = {'three_nodes_UN_every_view': all(set(v) == ips and set(v.values()) == {'UN'} for v in views.values()),
              'single_cluster': len(set(names.values())) == 1, 'schema_agreement': len({x for v in versions.values() for x in v}) == 1,
              'token_metadata_16_per_node': all(c == 16 for c in tokens_per_ip.values()),
              'driver_discovers_3': len(hosts) == 3, 'replication_nts_dc1_3': rep.get('dc1') == '3',
              'replicas_3_distinct': all(len(set(e)) == 3 for e in ends.values()),
              'local_quorum_default': ConsistencyLevel.value_to_name[prof.consistency_level] == 'LOCAL_QUORUM'}
    out = {'created_utc': C.now(), 'status_views': views, 'cluster_names': names, 'schema_versions': versions, 'tokens_per_ip': tokens_per_ip,
           'driver_hosts': hosts, 'test_keyspace_replication': rep, 'endpoints': ends, 'checks': checks,
           'environment_class': 'SINGLE_HOST_MULTI_CONTAINER', 'status': 'PASS' if all(checks.values()) else 'FAIL'}
    C.dump(HERE / 'CLUSTER_PREFLIGHT.json', out)
    print('CLUSTER', out['status'], {k: v for k, v in checks.items() if not v} or 'all checks true')
    return out


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'disk':
        disk(sys.argv[2] if len(sys.argv) > 2 else 'manual')
    else:
        {'hardware': hardware, 'cluster': cluster}[cmd]()
