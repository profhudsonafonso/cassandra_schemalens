"""Explicit cleanup restricted to verified Step 6-owned keyspaces (never automatic, never Docker prune).

    python cleanup6.py plan [--keep-reference] [--only BENCH:SCALE ...]
        -> manifests/CLEANUP_PLAN.json : candidate keyspaces with ownership proof, archived measurement hash, sizes
    python cleanup6.py execute <sha256 of CLEANUP_PLAN.json>
        -> only after explicit user authorization; DROP KEYSPACE (auto_snapshot creates a snapshot), then
           `nodetool clearsnapshot -t <dropped-*> -- <keyspace>` for exactly that keyspace, then measures reclaimed bytes.

A keyspace is eligible only if: name starts with sl_s6_; it is recorded in manifests/OWNED_KEYSPACES.jsonl by Step 6;
its run has RUN.json with measurements archived (RESULT.json PASS, or a failed attempt whose RUN.json exists); it is
not a Step 1-5 keyspace.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

STEP6 = Path(__file__).resolve().parent
sys.path.insert(0, str(STEP6))
import common6 as C  # noqa: E402
import loader6 as LD  # noqa: E402


def owned():
    p = STEP6 / 'manifests/OWNED_KEYSPACES.jsonl'
    return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []


def plan():
    only = [a.split(':') for a in sys.argv[2:] if ':' in a]; keep_ref = '--keep-reference' in sys.argv
    cl, s = LD._connect(STEP6 / 'manifests/cleanup_driver_logs', None)
    live = {r.keyspace_name for r in s.execute('SELECT keyspace_name FROM system_schema.keyspaces')}
    cl.shutdown()
    items = []
    for o in owned():
        ks = o['keyspace']
        if ks not in live or not ks.startswith('sl_s6_') or not re.fullmatch(r'sl_s6_[a-z0-9_]+', ks):
            continue
        if only and [o['benchmark'], o['scale']] not in only:
            continue
        refs = {'iot': 'BASELINE_ORIGINAL', 'tpcx': 'b_tpcx_logical_raw', 'tsbs': 'B_tsbs_series_bigint'}
        if keep_ref and o['deployment'] == refs[o['benchmark']]:
            continue
        run = STEP6 / f"calibration/{o['benchmark']}/{o['scale']}/{o['deployment']}/run_{o['run_id']}/RUN.json"
        if not run.exists():
            continue
        size = sum(C.node_storage(n, ks)['keyspace_allocated_bytes'] for n in C.NODES)
        items.append({**o, 'archived_run_json': str(run.relative_to(STEP6)), 'archived_sha256': C.sha(run), 'allocated_bytes_now': size})
    out = {'created_utc': C.now(), 'keyspaces': items, 'total_allocated_bytes': sum(i['allocated_bytes_now'] for i in items),
           'procedure': 'DROP KEYSPACE <ks> (auto_snapshot) ; nodetool clearsnapshot --all? NO: only snapshots of <ks>; measure free disk before/after',
           'requires': 'explicit user authorization; execute with the SHA-256 of this file'}
    C.dump(STEP6 / 'manifests/CLEANUP_PLAN.json', out)
    print('CLEANUP PLAN', len(items), 'keyspaces', out['total_allocated_bytes'], 'bytes; sha256', C.sha(STEP6 / 'manifests/CLEANUP_PLAN.json'))


def execute(confirm):
    p = STEP6 / 'manifests/CLEANUP_PLAN.json'
    if C.sha(p) != confirm:
        raise SystemExit('confirmation hash does not match the current CLEANUP_PLAN.json')
    plan_ = C.read(p); before = C.disk_state(); log = []
    cl, s = LD._connect(STEP6 / 'manifests/cleanup_driver_logs', None)
    for it in plan_['keyspaces']:
        ks = it['keyspace']
        assert ks.startswith('sl_s6_') and any(o['keyspace'] == ks for o in owned())
        s.execute(f'DROP KEYSPACE {ks}')
        for n in C.NODES:
            snaps = C.K.sh(['docker', 'exec', n, 'sh', '-c', f'ls -1 /var/lib/cassandra/data/{ks}/*/snapshots 2>/dev/null | grep -E "^dropped-" | sort -u'], check=False).split()
            for t in snaps:
                C.nodetool(n, 'clearsnapshot', '-t', t, '--', ks, check=False)
            rest = C.du(n, f'/var/lib/cassandra/data/{ks}')
            log.append({'keyspace': ks, 'node': n, 'snapshots_cleared': snaps, 'remaining_allocated_bytes': rest[0]})
    cl.shutdown()
    after = C.disk_state()
    res = {'utc': C.now(), 'plan_sha256': confirm, 'free_before': before['free_bytes'], 'free_after': after['free_bytes'],
           'measured_reclaimed_bytes': after['free_bytes'] - before['free_bytes'], 'planned_bytes': plan_['total_allocated_bytes'], 'log': log}
    C.append_jsonl(STEP6 / 'manifests/CLEANUP_LOG.jsonl', res)
    print('CLEANUP DONE reclaimed (measured)', res['measured_reclaimed_bytes'])


if __name__ == '__main__':
    {'plan': plan, 'execute': lambda: execute(sys.argv[2])}[sys.argv[1]]()
