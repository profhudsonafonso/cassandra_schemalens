"""Step 5B/5C - campaign-owned 3-node Cassandra 4.1.12 cluster (single host, dedicated network/volumes).

    python cluster_ctl.py up            # create network + volumes + nodes, sequential startup (seed first)
    python cluster_ctl.py verify        # nodetool status/describecluster/info/gossipinfo per node -> CLUSTER_VALIDATION.json
    python cluster_ctl.py replication   # NTS dc1:3 test keyspace, rows, flush, getendpoints -> REPLICATION_VALIDATION.json
    python cluster_ctl.py resilience    # optional smoke: stop n3, LOCAL_QUORUM read/write on test data, restart, health
    python cluster_ctl.py restart       # cold restart of all three nodes (same procedure used before every repetition)
    python cluster_ctl.py stop          # docker stop of the three nodes (no removal)
    python cluster_ctl.py cleanup --confirm   # EXPLICIT only: remove campaign-owned containers/volumes/network (verified labels)
Nothing outside the resources named in config/cluster_config.json is ever touched.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP5 = HERE.parent
CFG = json.loads((STEP5 / 'config/cluster_config.json').read_text())
NODES = CFG['nodes']
LABEL = f"campaign={CFG['campaign_label']}"


def now():
    return datetime.now(timezone.utc).isoformat()


def sh(cmd, timeout=600, check=True):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f'{cmd}: {r.stderr[-500:]}')
    return r.stdout


def nodetool(node, *args, timeout=600, check=True):
    return sh(['docker', 'exec', node, 'nodetool', *args], timeout=timeout, check=check)


def exists(kind, name):
    return subprocess.run(['docker', kind, 'inspect', name], capture_output=True).returncode == 0


def status_map(node):
    """Parse `nodetool status` -> {ip: state} (e.g. 'UN')."""
    out = nodetool(node, 'status', check=False)
    return {m.group(2): m.group(1) for m in re.finditer(r'^([UD][NLJM])\s+(\d+\.\d+\.\d+\.\d+)', out, re.M)}


def native_ok(ip):
    from cassandra.cluster import Cluster
    from cassandra.policies import WhiteListRoundRobinPolicy
    try:
        c = Cluster([ip], port=CFG['native_port'], load_balancing_policy=WhiteListRoundRobinPolicy([ip]), connect_timeout=5, _s5_raw=True) \
            if _patched() else Cluster([ip], port=CFG['native_port'], load_balancing_policy=WhiteListRoundRobinPolicy([ip]), connect_timeout=5)
        c.connect().execute('SELECT release_version FROM system.local'); c.shutdown(); return True
    except Exception:
        return False


def _patched():
    import cassandra.cluster as CC
    return getattr(CC.Cluster, '_s5_patched', False)


def wait_healthy(expected=3, timeout=900):
    """All expected nodes UN in every running node's view, native transport answering, single schema version."""
    t0 = time.time(); ips = [n['ip'] for n in NODES][:expected]
    while time.time() - t0 < timeout:
        try:
            views = [status_map(n['name']) for n in NODES[:expected]]
            if all(all(v.get(ip) == 'UN' for ip in ips) and len(v) == expected for v in views) and all(native_ok(ip) for ip in ips):
                dc = nodetool(NODES[0]['name'], 'describecluster')
                versions = re.findall(r'^\s+([0-9a-f-]{36}):', dc, re.M)
                if len(set(versions)) == 1:
                    return round(time.time() - t0, 1)
        except Exception:
            pass
        time.sleep(5)
    raise TimeoutError('cluster not healthy')


def run_node(n):
    sh(['docker', 'run', '-d', '--name', n['name'], '--label', LABEL, '--network', CFG['network']['name'], '--ip', n['ip'],
        '--cpuset-cpus', n['cpuset'], '--memory', n['memory'],
        '-e', f"MAX_HEAP_SIZE={n['heap']}", '-e', f"HEAP_NEWSIZE={n['heap_newsize']}",
        '-e', f"CASSANDRA_CLUSTER_NAME={CFG['cluster_name']}", '-e', f"CASSANDRA_SEEDS={NODES[0]['ip']}",
        '-e', f"CASSANDRA_ENDPOINT_SNITCH={CFG['snitch']}", '-e', f"CASSANDRA_DC={CFG['datacenter']}", '-e', f"CASSANDRA_RACK={CFG['rack']}",
        '-v', f"{n['volume']}:/var/lib/cassandra", CFG['image']])


def up():
    """Create campaign resources; refuses to reuse existing containers (fresh cluster)."""
    log = {'started_utc': now(), 'steps': []}
    if not exists('network', CFG['network']['name']):
        sh(['docker', 'network', 'create', '--label', LABEL, '--subnet', CFG['network']['subnet'], '--gateway', CFG['network']['gateway'],
            CFG['network']['name']])
    for i, n in enumerate(NODES):
        if exists('container', n['name']):
            raise SystemExit(f"{n['name']} exists; refusing to reuse (cleanup is explicit)")
        sh(['docker', 'volume', 'create', '--label', LABEL, n['volume']])
        t0 = time.time(); run_node(n)
        waited = wait_healthy(expected=i + 1)
        log['steps'].append({'node': n['name'], 'ip': n['ip'], 'started_utc': now(), 'seconds_to_healthy': round(time.time() - t0, 1), 'wait': waited})
        print('node up', n['name'], log['steps'][-1]['seconds_to_healthy'], 's', flush=True)
    log['finished_utc'] = now()
    (HERE / 'CLUSTER_UP_LOG.json').write_text(json.dumps(log, indent=2) + '\n')


def cold_restart():
    """Declared cold-restart procedure (same before every repetition, all three nodes):
    nodetool drain on every node -> docker stop (60 s grace) of all nodes -> start seed n1, wait native transport ->
    start n2 and n3 -> wait: all UN in every view, native transport on all three, single schema version.
    The OS page cache is NOT dropped (not done in Step 4 either); JVM heap, key/row caches and memtables are discarded."""
    t0 = time.time(); steps = {}
    for n in NODES:
        nodetool(n['name'], 'drain', check=False)
    steps['drain_s'] = round(time.time() - t0, 1)
    sh(['docker', 'stop', '-t', '60'] + [n['name'] for n in NODES])
    steps['stop_s'] = round(time.time() - t0, 1)
    sh(['docker', 'start', NODES[0]['name']])
    t1 = time.time()
    while not native_ok(NODES[0]['ip']):
        if time.time() - t1 > 600:
            raise TimeoutError('seed did not come back')
        time.sleep(3)
    sh(['docker', 'start'] + [n['name'] for n in NODES[1:]])
    steps['healthy_wait_s'] = wait_healthy()
    steps['total_s'] = round(time.time() - t0, 1)
    return steps


def verify():
    raw = {}
    for n in NODES:
        raw[n['name']] = {c: nodetool(n['name'], c) for c in ('status', 'describecluster', 'info', 'gossipinfo')}
        (HERE / 'raw').mkdir(exist_ok=True)
        for c, txt in raw[n['name']].items():
            (HERE / 'raw' / f"{n['name']}_{c}.txt").write_text(txt)
    views = {k: status_map(k) for k in raw}
    names = {k: re.search(r'Name:\s*(\S+)', v['describecluster']).group(1) for k, v in raw.items()}
    versions = {k: sorted(set(re.findall(r'^\s+([0-9a-f-]{36}):', v['describecluster'], re.M))) for k, v in raw.items()}
    host_ids = {k: re.search(r'^ID\s*:\s*(\S+)', v['info'], re.M).group(1) for k, v in raw.items()}
    dcs = {k: re.search(r'^Data Center\s*:\s*(\S+)', v['info'], re.M).group(1) for k, v in raw.items()}
    racks = {k: re.search(r'^Rack\s*:\s*(\S+)', v['info'], re.M).group(1) for k, v in raw.items()}
    gossip = {k: re.search(r'^Gossip active\s*:\s*(\S+)', v['info'], re.M).group(1) for k, v in raw.items()}
    native = {k: re.search(r'^Native Transport active\s*:\s*(\S+)', v['info'], re.M).group(1) for k, v in raw.items()}
    tokens = {k: re.search(r'^Token\s*:\s*(.+)$', v['info'], re.M).group(1).strip() for k, v in raw.items()}
    ips = {n['ip'] for n in NODES}
    checks = {
        'exactly_three_nodes': all(set(v) == ips for v in views.values()),
        'all_UN_in_every_view': all(all(s == 'UN' for s in v.values()) for v in views.values()),
        'one_cluster_name': len(set(names.values())) == 1 and set(names.values()) == {CFG['cluster_name']},
        'expected_datacenter': set(dcs.values()) == {CFG['datacenter']},
        'unique_host_ids': len(set(host_ids.values())) == 3,
        'schema_agreement': all(len(v) == 1 for v in versions.values()) and len({x for v in versions.values() for x in v}) == 1,
        'gossip_active': set(gossip.values()) == {'true'},
        'native_transport_active': set(native.values()) == {'true'},
        'native_reachable_from_client': all(native_ok(ip) for ip in ips),
    }
    inspect = {n['name']: json.loads(sh(['docker', 'inspect', n['name']]))[0] for n in NODES}
    out = {'created_utc': now(), 'cluster_name': names, 'status_views': views, 'host_ids': host_ids, 'datacenters': dcs, 'racks': racks,
           'rack_configuration': 'single rack (rack1) for all three nodes: one physical host, no rack diversity',
           'schema_versions': versions, 'tokens': tokens, 'gossip_active': gossip, 'native_transport_active': native,
           'containers': {k: {'image': v['Config']['Image'], 'image_id': v['Image'], 'cpuset': v['HostConfig']['CpusetCpus'],
                              'memory': v['HostConfig']['Memory'], 'ip': v['NetworkSettings']['Networks'][CFG['network']['name']]['IPAddress'],
                              'volume': [m['Name'] for m in v['Mounts'] if m['Destination'] == '/var/lib/cassandra']} for k, v in inspect.items()},
           'environment_class': 'SINGLE_HOST_MULTI_CONTAINER', 'independent_physical_hosts': False, 'shared_physical_storage': True,
           'shared_cpu_and_memory_subsystem': True,
           'claim_limit': 'logical multi-node Cassandra experiment; NOT evidence of network, storage independence or hardware fault isolation',
           'checks': checks, 'status': 'PASS' if all(checks.values()) else 'FAIL'}
    if not (HERE / 'CLUSTER_VALIDATION.json').exists():          # first (initial) validation is kept as the reference file
        (HERE / 'CLUSTER_VALIDATION.json').write_text(json.dumps(out, indent=2, sort_keys=True) + '\n')
    with (HERE / 'CLUSTER_VALIDATION_HISTORY.jsonl').open('a') as f:  # every later re-verification (before each harness)
        f.write(json.dumps({'utc': out['created_utc'], 'status': out['status'], 'checks': out['checks']}) + '\n')
    print('CLUSTER', out['status'], {k: v for k, v in checks.items() if not v} or 'all checks true')
    return out


def session_all():
    from cassandra import ConsistencyLevel
    from cassandra.cluster import Cluster, ExecutionProfile, EXEC_PROFILE_DEFAULT
    from cassandra.policies import DCAwareRoundRobinPolicy, TokenAwarePolicy
    prof = ExecutionProfile(load_balancing_policy=TokenAwarePolicy(DCAwareRoundRobinPolicy(local_dc=CFG['datacenter'])),
                            consistency_level=ConsistencyLevel.LOCAL_QUORUM)
    kw = {'_s5_raw': True} if _patched() else {}
    c = Cluster([n['ip'] for n in NODES], port=CFG['native_port'], execution_profiles={EXEC_PROFILE_DEFAULT: prof}, **kw)
    return c, c.connect()


def replication():
    c, s = session_all()
    ks = 'sl_s5_rf3_check'
    keys = [f'key_{i:04d}' for i in range(1000)]
    if list(s.execute('SELECT keyspace_name FROM system_schema.keyspaces WHERE keyspace_name=%s', (ks,))):
        if (HERE / 'REPLICATION_VALIDATION.json').exists():
            raise SystemExit(f'{ks} already validated')
        resumed = True                                   # earlier attempt created/loaded it, then failed while writing JSON
    else:
        resumed = False
        s.execute(f"CREATE KEYSPACE {ks} WITH replication = {{'class':'NetworkTopologyStrategy','dc1':3}}")
        s.execute(f'CREATE TABLE {ks}.t (k text PRIMARY KEY, v int)')
        ps = s.prepare(f'INSERT INTO {ks}.t (k, v) VALUES (?, ?)')
        for i, k in enumerate(keys):
            s.execute(ps, (k, i))
    rep = dict(s.execute('SELECT replication FROM system_schema.keyspaces WHERE keyspace_name=%s', (ks,)).one().replication)
    read_back = sum(1 for _ in s.execute(f'SELECT k FROM {ks}.t'))
    c.shutdown()
    for n in NODES:
        nodetool(n['name'], 'flush', ks)
    ip_of = {n['ip']: n['name'] for n in NODES}
    sample = keys[::50]
    ends = {k: sorted(nodetool(NODES[0]['name'], 'getendpoints', ks, 't', k).split()) for k in sample}
    per_node = {}
    for n in NODES:
        st = nodetool(n['name'], 'tablestats', f'{ks}.t')
        live = int(re.search(r'Space used \(live\):\s*(\d+)', st).group(1)); parts = int(re.search(r'Number of partitions \(estimate\):\s*(\d+)', st).group(1))
        du = int(sh(['docker', 'exec', n['name'], 'du', '-sb', f'/var/lib/cassandra/data/{ks}']).split()[0])
        per_node[n['name']] = {'live_bytes': live, 'partitions_estimate': parts, 'physical_bytes': du}
    checks = {'declared_strategy': rep.get('class', '').endswith('NetworkTopologyStrategy') and rep.get('dc1') == '3',
              'three_distinct_endpoints_every_sample': all(len(set(e)) == 3 for e in ends.values()),
              'endpoints_are_the_three_nodes': all(set(e) == set(ip_of) for e in ends.values()),
              'rows_read_back': read_back == len(keys),
              'every_node_holds_all_partitions': all(v['partitions_estimate'] >= 0.9 * len(keys) for v in per_node.values())}
    out = {'created_utc': now(), 'keyspace': ks, 'resumed_after_serialization_error': resumed, 'replication_metadata': rep, 'rows': len(keys), 'sampled_keys': len(sample),
           'endpoints': {k: [ip_of[e] for e in v] for k, v in ends.items()}, 'per_node_storage': per_node, 'checks': checks,
           'status': 'PASS' if all(checks.values()) else 'FAIL'}
    (HERE / 'REPLICATION_VALIDATION.json').write_text(json.dumps(out, indent=2, sort_keys=True) + '\n')
    print('REPLICATION', out['status'], checks)


def resilience():
    """Optional functional smoke on the dedicated test keyspace only; never used for performance."""
    ks = 'sl_s5_rf3_check'; victim = NODES[2]['name']; res = {'created_utc': now(), 'victim': victim}
    sh(['docker', 'stop', '-t', '60', victim])
    t0 = time.time()
    while status_map(NODES[0]['name']).get(NODES[2]['ip']) != 'DN' and time.time() - t0 < 180:
        time.sleep(3)
    res['victim_state_seen_by_n1'] = status_map(NODES[0]['name']).get(NODES[2]['ip'])
    c, s = session_all()
    try:
        s.execute(f'INSERT INTO {ks}.t (k, v) VALUES (%s, %s)', ('degraded_write', 42)); res['local_quorum_write_with_2_replicas'] = 'OK'
    except Exception as exc:
        res['local_quorum_write_with_2_replicas'] = repr(exc)
    try:
        r = s.execute(f'SELECT v FROM {ks}.t WHERE k=%s', ('degraded_write',)).one(); res['local_quorum_read_with_2_replicas'] = 'OK' if r and r.v == 42 else 'WRONG'
    except Exception as exc:
        res['local_quorum_read_with_2_replicas'] = repr(exc)
    c.shutdown()
    sh(['docker', 'start', victim]); res['recovery_seconds'] = wait_healthy()
    nodetool(victim, 'repair', '-full', ks, timeout=900, check=False)
    c, s = session_all()
    r = s.execute(f'SELECT v FROM {ks}.t WHERE k=%s', ('degraded_write',)).one(); c.shutdown()
    res['read_after_recovery'] = 'OK' if r and r.v == 42 else 'WRONG'
    res['status'] = 'PASS' if res['local_quorum_write_with_2_replicas'] == 'OK' and res['local_quorum_read_with_2_replicas'] == 'OK' \
        and res['read_after_recovery'] == 'OK' else 'FAIL'
    res['scope'] = 'functional smoke on dedicated test data only; no performance measurement; cluster healthy again before any benchmark'
    (HERE / 'RESILIENCE_SMOKE.json').write_text(json.dumps(res, indent=2) + '\n')
    print('RESILIENCE', res['status'], res)


def stop():
    sh(['docker', 'stop', '-t', '60'] + [n['name'] for n in NODES], check=False)


def cleanup():
    if '--confirm' not in sys.argv:
        raise SystemExit('cleanup is explicit: pass --confirm (removes ONLY campaign-labelled resources)')
    for n in NODES:
        for kind, name in (('container', n['name']), ('volume', n['volume'])):
            if exists(kind, name):
                lab = json.loads(sh(['docker', kind, 'inspect', name]))[0]
                labels = (lab.get('Config') or {}).get('Labels') or lab.get('Labels') or {}
                if labels.get('campaign') != CFG['campaign_label']:
                    raise SystemExit(f'{name} is not campaign-owned; refusing')
                sh(['docker', 'rm', '-f', name] if kind == 'container' else ['docker', 'volume', 'rm', name])
    print('campaign resources removed (network kept)')


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'restart':
        print(json.dumps(cold_restart()))
    else:
        {'up': up, 'verify': verify, 'replication': replication, 'resilience': resilience, 'stop': stop, 'cleanup': cleanup}[cmd]()
