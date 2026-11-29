"""Step 7A authorized cleanup of Step 6-owned keyspaces (explicit plans only; never Docker prune; never unrelated data).

    python cleanup7.py execute     # executes the plans whose SHA-256 is recorded in manifests/USER_DECISIONS.json
    python cleanup7.py plan-step7 <bench> <scale>   # (later) plan for Step 7-owned keyspaces of a completed scenario

Per keyspace: re-verify name prefix sl_s6_ and ownership record -> DROP KEYSPACE (auto_snapshot creates dropped-*)
-> on every node `nodetool clearsnapshot -t <dropped-*> -- <ks>` (only that keyspace) -> verify the directory is gone or
empty -> after all: reclaimed bytes MEASURED from the shared filesystem (statvfs before/after). Logs in manifests/.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
S6 = REPO / 'scales_benchmarks/tsdb/step06_storage_calibration'
sys.path.insert(0, str(S6))
import common6 as C6  # noqa: E402  (nodetool/du helpers; nothing written to Step 6)
import loader6 as LD  # noqa: E402


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def free():
    st = os.statvfs(str(REPO)); return st.f_bavail * st.f_frsize


def execute():
    dec = json.loads((HERE / 'manifests/USER_DECISIONS.json').read_text())
    auth = next(d for d in dec['decisions'] if d['topic'] == 'cleanup')['authorized_plans']
    owned = {json.loads(l)['keyspace']: json.loads(l) for l in (S6 / 'manifests/OWNED_KEYSPACES.jsonl').read_text().splitlines()}
    targets = []
    for plan_path, h in auth.items():
        p = (HERE / plan_path).resolve() if not Path(plan_path).is_absolute() else Path(plan_path)
        if sha(p) != h:
            raise SystemExit(f'plan {p} changed after authorization')
        d = json.loads(p.read_text())
        targets += [k['keyspace'] if isinstance(k, dict) else k for k in d['keyspaces']]
    targets = sorted(set(targets))
    for ks in targets:
        if not ks.startswith('sl_s6_') or ks not in owned or owned[ks]['owner'] not in ('STEP6', 'STEP6_SMOKE'):
            raise SystemExit(f'ownership not verified: {ks}')
    cl, s = LD._connect(HERE / 'manifests/cleanup_driver_logs', None)
    live = {r.keyspace_name for r in s.execute('SELECT keyspace_name FROM system_schema.keyspaces')}
    before = free(); t0 = time.time(); log = []
    for ks in targets:
        if ks not in live:
            log.append({'keyspace': ks, 'status': 'ABSENT_BEFORE'}); continue
        LD.with_retry(lambda: s.execute(f'DROP KEYSPACE {ks}', timeout=120), C6.CFG['loader']['retry'])
        rec = {'keyspace': ks, 'status': 'DROPPED', 'nodes': {}}
        for n in C6.NODES:
            snaps = C6.K.sh(['docker', 'exec', n, 'sh', '-c', f'ls -1 /var/lib/cassandra/data/{ks}/*/snapshots 2>/dev/null | grep -E "^dropped-" | sort -u'],
                            check=False).split()
            for t in snaps:
                C6.nodetool(n, 'clearsnapshot', '-t', t, '--', ks, check=False)
            rest = C6.du(n, f'/var/lib/cassandra/data/{ks}')
            rec['nodes'][n] = {'snapshots_cleared': snaps, 'remaining_allocated_bytes': rest[0]}
        log.append(rec)
    cl.shutdown()
    time.sleep(5)
    after = free()
    res = {'utc': datetime.now(timezone.utc).isoformat(), 'authorized_plans': auth, 'keyspaces_targeted': len(targets),
           'dropped': sum(1 for r in log if r['status'] == 'DROPPED'), 'free_before_bytes': before, 'free_after_bytes': after,
           'measured_reclaimed_bytes': after - before, 'remaining_bytes_in_dropped_dirs': sum(v['remaining_allocated_bytes'] for r in log
                                                                                              if r['status'] == 'DROPPED' for v in r['nodes'].values()),
           'seconds': round(time.time() - t0, 1), 'note': 'free-space delta is measured on the shared filesystem (other host activity can add noise)',
           'log': log}
    (HERE / 'manifests/CLEANUP_LOG.json').write_text(json.dumps(res, indent=2) + '\n')
    print('CLEANUP', res['dropped'], 'dropped; measured reclaimed', res['measured_reclaimed_bytes'], 'bytes; remaining in dirs', res['remaining_bytes_in_dropped_dirs'])


if __name__ == '__main__':
    {'execute': execute}[sys.argv[1]]()
