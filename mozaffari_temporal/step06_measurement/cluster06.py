"""Step 06 - the two clusters.

Arm A: the existing campaign cluster sl_scales_tsdb_rf3 (3 nodes, cassandra:4.1 = 4.1.12, digest 25f6a4d5..., config of
scales_benchmarks/tsdb/step05_cluster/config/cluster_config.json). Only keyspaces named mzf_* are created there; nothing pre-existing is touched.
Arm R / B: a new cluster created by this campaign (label campaign=mozaffari2026): cassandra:4.1.1 pinned by digest, same resources
(cpusets 0-3 / 4-7 / 12-15, 6 GiB, heap 2G / 400M), own network and volumes. The two clusters never run at the same time.
Cold restart (both): nodetool drain on every node, docker stop -t 60, start seed, wait native, start the others, wait all UN in every
view + native transport on all + single schema version.
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
A_CFG = json.loads((REPO / 'scales_benchmarks/tsdb/step05_cluster/config/cluster_config.json').read_text())
R_IMAGE = 'cassandra@sha256:7772bea61223cc87843af5ba37e7ee37ad7fe757e61333d2670b1c6f0c75b0e6'      # cassandra:4.1.1, pulled 2026-11-30
R_CFG = {'cluster_name': 'mzf_r_cluster', 'image': R_IMAGE, 'expected_release_version': '4.1.1', 'label': 'campaign=mozaffari2026',
         'network': {'name': 'mzf_r_net', 'subnet': '172.31.251.0/24', 'gateway': '172.31.251.1'}, 'datacenter': 'dc1', 'rack': 'rack1',
         'snitch': 'GossipingPropertyFileSnitch',
         'nodes': [{'name': f'mzf_r_n{i + 1}', 'ip': f'172.31.251.{11 + i}', 'cpuset': cs, 'memory': '6g', 'heap': '2G', 'heap_newsize': '400M',
                    'volume': f'mzf_r_n{i + 1}_data'} for i, cs in enumerate(['0-3', '4-7', '12-15'])]}
CLUSTERS = {'A': A_CFG, 'RB': R_CFG}


def sh(cmd, timeout=900, check=True):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f'{cmd}: {r.stderr[-500:]}')
    return r.stdout


def names(c):
    return [n['name'] for n in CLUSTERS[c]['nodes']]


def ips(c):
    return [n['ip'] for n in CLUSTERS[c]['nodes']]


def nodetool(node, *a, check=False, timeout=900):
    return sh(['docker', 'exec', node, 'nodetool', *a], check=check, timeout=timeout)


def running(node):
    return sh(['docker', 'inspect', '-f', '{{.State.Running}}', node], check=False).strip() == 'true'


def exists(kind, name):
    return subprocess.run(['docker', kind, 'inspect', name], capture_output=True).returncode == 0


def native_ok(ip):
    from cassandra.cluster import Cluster
    from cassandra.policies import WhiteListRoundRobinPolicy
    try:
        c = Cluster([ip], load_balancing_policy=WhiteListRoundRobinPolicy([ip]), connect_timeout=5, protocol_version=5)
        v = c.connect().execute('SELECT release_version FROM system.local').one()[0]; c.shutdown(); return v
    except Exception:
        return None


def status_map(node):
    out = nodetool(node, 'status')
    return {m.group(2): m.group(1) for m in re.finditer(r'^([UD][NLJM])\s+(\d+\.\d+\.\d+\.\d+)', out, re.M)}


def wait_healthy(c, expected=3, timeout=900):
    t0 = time.time(); ns, ip = names(c)[:expected], ips(c)[:expected]
    while time.time() - t0 < timeout:
        try:
            views = [status_map(n) for n in ns]
            if all(len(v) == expected and all(v.get(i) == 'UN' for i in ip) for v in views) and all(native_ok(i) for i in ip):
                dc = nodetool(ns[0], 'describecluster')
                if len(set(re.findall(r'^\s+([0-9a-f-]{36}):', dc, re.M))) == 1:
                    return round(time.time() - t0, 1)
        except Exception:
            pass
        time.sleep(5)
    raise TimeoutError(f'cluster {c} not healthy')


def all_un(c):
    try:
        return all(all(v.get(i) == 'UN' for i in ips(c)) for v in (status_map(n) for n in names(c)))
    except Exception:
        return False


def create_rb():
    """Create the arm R/B cluster (campaign-owned resources only; refuses to reuse an existing container)."""
    cfg = R_CFG; log = {'created': []}
    if not exists('network', cfg['network']['name']):
        sh(['docker', 'network', 'create', '--label', cfg['label'], '--subnet', cfg['network']['subnet'], '--gateway', cfg['network']['gateway'], cfg['network']['name']])
        log['created'].append(('network', cfg['network']['name']))
    for i, n in enumerate(cfg['nodes']):
        if exists('container', n['name']):
            raise SystemExit(f"{n['name']} exists; refusing to reuse")
        sh(['docker', 'volume', 'create', '--label', cfg['label'], n['volume']]); log['created'].append(('volume', n['volume']))
        sh(['docker', 'run', '-d', '--name', n['name'], '--label', cfg['label'], '--network', cfg['network']['name'], '--ip', n['ip'],
            '--cpuset-cpus', n['cpuset'], '--memory', n['memory'], '--memory-swap', n['memory'],
            '-e', f"MAX_HEAP_SIZE={n['heap']}", '-e', f"HEAP_NEWSIZE={n['heap_newsize']}", '-e', f"CASSANDRA_CLUSTER_NAME={cfg['cluster_name']}",
            '-e', f"CASSANDRA_SEEDS={cfg['nodes'][0]['ip']}", '-e', f"CASSANDRA_ENDPOINT_SNITCH={cfg['snitch']}", '-e', f"CASSANDRA_DC={cfg['datacenter']}",
            '-e', f"CASSANDRA_RACK={cfg['rack']}", '-v', f"{n['volume']}:/var/lib/cassandra", cfg['image']])
        log['created'].append(('container', n['name']))
        wait_healthy('RB', expected=i + 1)
    return log


def start(c):
    """Start a stopped cluster (seed first)."""
    ns = names(c)
    if all(running(n) for n in ns):
        return wait_healthy(c)
    sh(['docker', 'start', ns[0]]); t = time.time()
    while not native_ok(ips(c)[0]):
        if time.time() - t > 600:
            raise TimeoutError('seed')
        time.sleep(3)
    sh(['docker', 'start'] + ns[1:])
    return wait_healthy(c)


def stop(c):
    ns = [n for n in names(c) if running(n)]
    for n in ns:
        nodetool(n, 'drain')
    if ns:
        sh(['docker', 'stop', '-t', '60'] + ns)


def cold_restart(c):
    t0 = time.time()
    for n in names(c):
        nodetool(n, 'drain')
    sh(['docker', 'stop', '-t', '60'] + names(c))
    start(c)
    return round(time.time() - t0, 1)


def flush_gate(c, keyspaces, timeout=1800):
    """Flush the campaign keyspaces and wait until no node reports pending compactions."""
    for n in names(c):
        for ks in keyspaces:
            nodetool(n, 'flush', ks)
    t0 = time.time()
    while time.time() - t0 < timeout:
        pend = [int(m.group(1)) for n in names(c) for m in [re.search(r'pending tasks:\s*(\d+)', nodetool(n, 'compactionstats'))] if m]
        if len(pend) == 3 and sum(pend) == 0:
            return round(time.time() - t0, 1)
        time.sleep(10)
    return None


def image_ids(c):
    return {n: sh(['docker', 'inspect', '-f', '{{.Image}} {{.Config.Image}} {{.HostConfig.CpusetCpus}} {{.HostConfig.Memory}} {{.HostConfig.MemorySwap}}', n]).strip() for n in names(c)}


def other_running_containers(c):
    mine = set(names(c))
    return [x for x in sh(['docker', 'ps', '--format', '{{.Names}}']).split() if x not in mine]


def tablestats(c, ks):
    """{table: {'space_used_live_bytes_sum_nodes': .., 'space_used_total_bytes_sum_nodes': .., 'partitions_estimate_node1': ..}}"""
    out = {}
    for n in names(c):
        txt = nodetool(n, 'tablestats', ks)
        for block in txt.split('\t\tTable: ')[1:]:
            t = block.split('\n')[0].strip()
            g = lambda k: int(m.group(1)) if (m := re.search(rf'{k}: (\d+)', block)) else 0
            o = out.setdefault(t, {'space_used_live_bytes_sum_nodes': 0, 'space_used_total_bytes_sum_nodes': 0, 'per_node_live': {}})
            o['space_used_live_bytes_sum_nodes'] += g(r'Space used \(live\)'); o['space_used_total_bytes_sum_nodes'] += g(r'Space used \(total\)')
            o['per_node_live'][n] = g(r'Space used \(live\)')
    return out


def du(c, ks):
    return {n: int((sh(['docker', 'exec', n, 'du', '-sb', f'/var/lib/cassandra/data/{ks}'], check=False).split() or ['0'])[0]) for n in names(c)}
