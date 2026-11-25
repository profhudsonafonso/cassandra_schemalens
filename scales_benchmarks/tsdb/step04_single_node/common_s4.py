"""Shared Step 4 helpers: paths, gates, consistency policy, disk gate, physical-storage capture.

Nothing here changes SchemaLens design artefacts; harness behaviour is altered only in memory (documented patches).
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

STEP = Path(__file__).resolve().parent
REPO = STEP.parents[2]
PROTOCOL_DIR = REPO / 'methodology/protocolo_v1'
DATA = REPO / 'scales_benchmarks_data'
CONSISTENCY = 'LOCAL_QUORUM'

_spec = importlib.util.spec_from_file_location('step02', REPO / 'scales_benchmarks/tsdb/step02_contracts/run_step02_contracts.py')
S2 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(S2)
_spec = importlib.util.spec_from_file_location('preflight', STEP / 'preflight/preflight.py')
PF = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(PF)


def now():
    return datetime.now(timezone.utc).isoformat()


def dump(path, obj):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, default=str) + '\n')


def read(path):
    return json.loads(Path(path).read_text())


def append_jsonl(path, obj):
    with Path(path).open('a') as f:
        f.write(json.dumps(obj, sort_keys=True, default=str) + '\n')


# ------------------------------------------------------------------------------------------------ gates
def gate_status(name, bench=None):
    """Return (ok, detail) for a prerequisite gate."""
    if name == 'recovery':
        p = STEP / 'recovery/TSBS_NESTED_VALIDATION.json'
        ok = p.exists() and read(p)['NESTED_RECOVERY'] == 'PASS'
        return ok, str(p)
    if name == 'preflight':
        p = STEP / 'preflight/DISK_PREFLIGHT.json'; c = STEP / 'preflight/CAPACITY_PROJECTION_RF1_RF3.csv'
        return p.exists() and c.exists(), f'{p} + {c}'
    if name == 'correctness':
        p = STEP / 'correctness/CORRECTNESS_GATE.json'
        ok = p.exists() and read(p).get(bench, {}).get('gate') == 'PASS'
        return ok, f'{p}[{bench}]'
    raise ValueError(name)


def require(*names, bench=None):
    for n in names:
        ok, d = gate_status(n, bench)
        if not ok:
            raise SystemExit(f'GATE NOT PASSED: {n} ({d}); run the prerequisite step first')


# ------------------------------------------------------------------------------------------------ consistency
def set_consistency(level=CONSISTENCY):
    """Common consistency policy for every compared deployment: the driver's DEFAULT execution profile of every
    Cluster created in this process uses `level` (statements without an explicit CL; the frozen harnesses set none).
    With RF=1, LOCAL_QUORUM requires one replica. Historical V2/V3 runs used the driver default LOCAL_ONE."""
    import cassandra.cluster as CC
    from cassandra import ConsistencyLevel
    from cassandra.cluster import EXEC_PROFILE_DEFAULT
    cl = getattr(ConsistencyLevel, level)
    orig = getattr(CC.Cluster, '_s4_orig_init', CC.Cluster.__init__)

    def __init__(self, *a, **k):
        orig(self, *a, **k)
        self.profile_manager.profiles[EXEC_PROFILE_DEFAULT].consistency_level = cl
    CC.Cluster._s4_orig_init = orig
    CC.Cluster.__init__ = __init__
    return {'read_write_consistency': level, 'applied_to': 'driver default execution profile (all statements)',
            'historical_v2_v3': 'driver default LOCAL_ONE (no explicit CL in the frozen harnesses)'}


def verify_consistency(session, level=CONSISTENCY):
    from cassandra import ConsistencyLevel
    from cassandra.cluster import EXEC_PROFILE_DEFAULT
    got = session.cluster.profile_manager.profiles[EXEC_PROFILE_DEFAULT].consistency_level
    if got != getattr(ConsistencyLevel, level):
        raise AssertionError(f'consistency policy not applied: {got}')
    return ConsistencyLevel.value_to_name[got]


# ------------------------------------------------------------------------------------------------ disk / storage
def disk_gate(needed_bytes, log_path, where):
    ok, info = PF.check(needed_bytes)
    append_jsonl(log_path, {**info, 'where': where})
    if not ok:
        raise SystemExit(f'ABORT (disk reserve would be violated at {where}): {info}')
    return info


def physical_storage(container, keyspaces):
    """du of each keyspace data dir + commitlog inside the container, plus nodetool compactionstats."""
    out = {'utc': now(), 'container': container, 'keyspaces': {}}
    for ks in keyspaces:
        r = subprocess.run(['docker', 'exec', container, 'du', '-sb', f'/var/lib/cassandra/data/{ks}'], capture_output=True, text=True)
        out['keyspaces'][ks] = int(r.stdout.split()[0]) if r.returncode == 0 and r.stdout else None
    r = subprocess.run(['docker', 'exec', container, 'du', '-sb', '/var/lib/cassandra/commitlog'], capture_output=True, text=True)
    out['commitlog_bytes'] = int(r.stdout.split()[0]) if r.returncode == 0 and r.stdout else None
    r = subprocess.run(['docker', 'exec', container, 'du', '-sb', '/var/lib/cassandra/data'], capture_output=True, text=True)
    out['data_dir_total_bytes'] = int(r.stdout.split()[0]) if r.returncode == 0 and r.stdout else None
    r = subprocess.run(['docker', 'exec', container, 'nodetool', 'compactionstats'], capture_output=True, text=True)
    out['compactionstats'] = r.stdout.strip()[-2000:]
    return out


def patch_env(E, out_dir, container_ref, needed_bytes, label):
    """Wrap cassandra_env in memory: tablestats also records physical bytes (same instant); restart is preceded by the
    disk gate (before every repetition / cold cycle). Returns the patched module."""
    out_dir = Path(out_dir)
    orig_ts, orig_restart = E.tablestats, E.restart

    def tablestats(name, keyspaces):
        st = orig_ts(name, keyspaces)
        append_jsonl(out_dir / 'physical_storage.jsonl', {'label': label, 'tablestats': {f'{k[0]}.{k[1]}': v for k, v in st.items()},
                                                          **physical_storage(name, keyspaces)})
        return st

    def restart(name, port):
        disk_gate(needed_bytes, out_dir / 'disk_checks.jsonl', f'before restart/repetition ({label})')
        return orig_restart(name, port)
    E.tablestats, E.restart = tablestats, restart
    return E


def protected_snapshot():
    return {'categories': S2.protected_hashes(), 'environment_snapshot': S2.containers(), 'utc': now()}
