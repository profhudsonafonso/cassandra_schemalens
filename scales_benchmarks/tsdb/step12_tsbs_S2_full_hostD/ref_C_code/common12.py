"""Step 12, machine C: shared helpers (run under `sg docker`, with the repo .venv python).

Content validation = Step 6 validate6.exhaustive (row count + order-independent multiset digest per table), with the
expected writes / digests / insert column order taken from the Step 6 S3 calibration RESULT.json of the same variant
(machine A, Step 6). Machine C's Step 10 S3 loads reproduce those digests exactly (checked: 7/7 labels equal; H1-AA uses
the H1 tables). Nothing frozen is modified; the driver/loader patches are the same in-memory ones run7/Step 10 used.
"""
from __future__ import annotations

import importlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
T = REPO / 'scales_benchmarks/tsdb'
S4, S5, S6, S7 = T / 'step04_single_node', T / 'step05_cluster', T / 'step06_storage_calibration', T / 'step07_performance'
for p in (S6, S5, S4, S4 / 'benchmark', REPO / 'methodology/protocolo_v1'):
    sys.path.insert(0, str(p))
TS = REPO / 'tsbs/v2_protocolo_v1'
for p in (TS / 'frozen_design', TS / 'tsbs_v1'):
    sys.path.insert(0, str(p))
LOGS = HERE / 'logs'
HOSTS_S3 = 40000
_SETUP = {}


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def jload(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except Exception:  # noqa: BLE001
        return default


def jdump(p, obj):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(p) + '.tmp'); tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, default=str) + '\n'); os.replace(tmp, p)


def _find(d, key):
    if isinstance(d, dict):
        if key in d:
            return d[key]
        for x in d.values():
            y = _find(x, key)
            if y is not None:
                return y
    return None


def reference(label):
    """Expected content of a TSBS S3 variant from the Step 6 S3 calibration (A). H1-AA = H1 tables."""
    base = label[:-3] if label.endswith('_aa') else label
    r = json.loads((S6 / f'calibration/tsbs/S3/{base}/RESULT.json').read_text())
    return {'writes_per_table': _find(r, 'writes_per_table'), 'digest_per_table': _find(r, 'digest_per_table'),
            'columns_per_table': _find(r, 'columns_per_table'), 'source': f'step06 calibration/tsbs/S3/{base}/RESULT.json'}


def setup():
    if _SETUP:
        return _SETUP
    import cluster_env as KE
    import common_s4 as C4
    import loader6 as LD
    import validate6 as V6
    LOGS.mkdir(parents=True, exist_ok=True)
    KE.patch_driver(LOGS); KE.patch_driver = lambda *a, **k: None
    fz = json.loads((S7 / 'manifests/PROTOCOL_FREEZE.json').read_text())
    pol = fz['loading_policy']
    LD.workers_for = lambda scale: {'workers': pol['workers'], 'worker_cpus': pol['worker_cpus']}
    _SETUP.update(KE=KE, C4=C4, LD=LD, V6=V6, fz=fz)
    return _SETUP


def keyspaces():
    import subprocess
    out = subprocess.run(['docker', 'exec', 'sl_scales_tsdb_rf3_n1', 'cqlsh', '-e', 'DESCRIBE KEYSPACES'], capture_output=True, text=True).stdout
    return set(out.split())


def validate(ks, label, scale='S3'):
    st = setup()
    ref = reference(label)
    t0 = time.time()
    ex = st['V6'].exhaustive(ks, ref, LOGS, scale)
    ex['seconds'] = round(time.time() - t0, 1); ex['reference'] = ref['source']; ex['keyspace'] = ks; ex['utc'] = now()
    return ex
import measure as M  # noqa: E402,F401  (ks_name, frozen load_variant)


def swap_guard(reapply=True):
    """Frozen environment (Step 7/10): every node cgroup memory.swap.max == 0 (docker --memory-swap = --memory = 6g).
    On C, after cold restarts the cgroup came back with swap.max = max although HostConfig.MemorySwap = 6g; `docker update
    --memory 6g --memory-swap 6g` restores swap.max = 0 without changing the configuration (decision S12C-SWAPMAX-FIX).
    Returns a record; raises if swap.max cannot be restored to 0."""
    import glob
    import subprocess
    rec = {'utc': now(), 'nodes': {}, 'reapplied': []}
    for n in ('sl_scales_tsdb_rf3_n1', 'sl_scales_tsdb_rf3_n2', 'sl_scales_tsdb_rf3_n3'):
        cid = subprocess.run(['docker', 'inspect', '-f', '{{.Id}}', n], capture_output=True, text=True).stdout.strip()
        f = glob.glob(f'/sys/fs/cgroup/**/*{cid}*/memory.swap.max', recursive=True)[0]
        val = open(f).read().strip()
        if val != '0' and reapply:
            subprocess.run(['docker', 'update', '--memory', '6g', '--memory-swap', '6g', n], capture_output=True, check=True)
            rec['reapplied'].append(n); val = open(f).read().strip()
        # decision S12C-SYSTEMD-SWAPMAX: systemd keeps MemorySwapMax=infinity on the docker scope and re-applies it on every
        # daemon-reload (snap refresh, package install, ...), silently undoing `docker update`. Pin the unit property to 0
        # (runtime only, scope lifetime = until the next docker stop) so a reload keeps swap.max = 0.
        unit = f'docker-{cid}.scope'
        if reapply:
            subprocess.run(['sudo', '-n', '/usr/bin/systemctl', 'set-property', '--runtime', unit, 'MemorySwapMax=0'],
                           capture_output=True, text=True, check=True)
        prop = subprocess.run(['systemctl', 'show', unit, '-p', 'MemorySwapMax', '--value'], capture_output=True, text=True).stdout.strip()
        val = open(f).read().strip()
        cur = int(open(f.replace('swap.max', 'swap.current')).read())
        rec['nodes'][n] = {'swap.max': val, 'swap.current': cur, 'systemd.MemorySwapMax': prop}
        if val != '0':
            raise RuntimeError(f'{n}: memory.swap.max={val} (cannot restore 0)')
        if reapply and prop != '0':
            raise RuntimeError(f'{n}: systemd MemorySwapMax={prop} (set-property failed)')
    with open(LOGS / 'swap_guard.jsonl', 'a') as fh:
        fh.write(json.dumps(rec) + '\n')
    return rec
