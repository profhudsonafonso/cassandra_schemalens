#!/usr/bin/env python3
"""D3 — TSBS S3 preload for C with atomic claims (v7 Section 6; D15). Machine D.

Loop:
  1. read C:INBOX/preload/QUEUE.txt (one variant per line; label or alias);
  2. for each variant without claim: `ssh C mkdir INBOX/preload/claims/<variant>`; success = ours;
  3. preload12.py load --machine D <variant>   (frozen Step 6 loader + exhaustive validation vs Step 6 reference);
  4. nodetool flush + nodetool snapshot -t <tag> <ks> on the 3 nodes;
  5. one tar per node (snapshot files grouped by table dir) + MANIFEST.json + SHA256SUMS -> C:INBOX/preload/<variant>/
     (v6 Section 6 mechanics: .part, remote sha256, mv; retries 1,2,4,8 min); DONE.READY written last;
  6. when C writes preload/<variant>/IMPORTED_OK, nodetool clearsnapshot -t <tag> on the 3 nodes (only our temporary snapshot).
Stops when every queue entry is claimed (by anyone) and all our shipped variants are IMPORTED_OK.
State: step12_tsbs_S3_preload_hostD/PRELOAD_STATE.json. Never touches keyspaces other than the ones it loaded.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent
T = OUT.parent
BUNDLE = T / 'step12_tsbs_S3_preload_bundle'
PY = '/home/hudson/schemalens/cassandra_schemalens/.venv/bin/python'
PANEL = '/home/hudson/schemalens/sl_painel/sl_status.py'
C = 'hudson@150.162.57.154'
CI = '/home/hudson/Documents/schemalens/inbox'
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=20']
NODES = ['sl_scales_tsdb_rf3_n1', 'sl_scales_tsdb_rf3_n2', 'sl_scales_tsdb_rf3_n3']
STAGE = OUT / 'staging'
STATE_P = OUT / 'PRELOAD_STATE.json'
FZ = json.loads((BUNDLE / 'PROTOCOL_TSBS_DL_1_1_FREEZE.json').read_text())
ALIAS = FZ['universe']['aliases']
TAG = FZ['s3']['keyspace_tag']
TAGS = {'protocol_version': FZ['protocol_version'], 'machine_id': 'D', 'cohort_scope': 'natural+aligned',
        'deviation_ids': FZ['s3']['deviation_ids'], 'source_campaign': 'step12'}


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def log(*a):
    print(now(), *a, flush=True)


def panel(state, progress, msg, eta='?'):
    subprocess.run(['python3', PANEL, 'set', '--state', state, '--phase', 'D3', '--progress', f'{progress:.2f}', '--eta', eta,
                    '--msg', msg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def load_state():
    return json.loads(STATE_P.read_text()) if STATE_P.exists() else {**TAGS, 'variants': {}, 'events': []}


def save_state(st):
    tmp = STATE_P.with_suffix('.tmp'); tmp.write_text(json.dumps(st, indent=1, sort_keys=True)); os.replace(tmp, STATE_P)


def ssh(cmd, check=False):
    r = subprocess.run(SSH + [C, cmd], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f'ssh failed: {cmd}: {r.stderr.strip()}')
    return r


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


def label_of(x):
    return ALIAS.get(x, x)


def queue():
    r = ssh(f'cat {CI}/preload/QUEUE.txt')
    if r.returncode:
        return None
    return [l.strip().split()[0] for l in r.stdout.splitlines() if l.strip() and not l.strip().startswith('#')]


def claimed_remote():
    r = ssh(f'ls {CI}/preload/claims 2>/dev/null')
    return set(r.stdout.split()) if r.returncode == 0 else set()


def dexec(node, cmd, **kw):
    return subprocess.run(['docker', 'exec', node, 'sh', '-c', cmd], **kw)


def snapshot_and_pack(variant, label, ks, snap_tag):
    vdir = STAGE / variant; vdir.mkdir(parents=True, exist_ok=True)
    manifest = {**TAGS, 'variant': variant, 'label': label, 'keyspace': ks, 'snapshot_tag': snap_tag, 'created_utc': now(),
                'loader_machine': 'D', 'nodes': {}, 'tar_layout': '<table_dir>/<sstable files> (contents of <ks>/<table_dir>/snapshots/<tag>/)',
                'import_hint': 'per node i: extract node_i tar to a dir visible in container i, create the identical schema (bundle ddl/<label>.cql), '
                               'then `nodetool import <ks> <table> <dir>/<table_dir>` for each table; validate with preload12.py validate --machine C <label>'}
    for i, n in enumerate(NODES, 1):
        subprocess.run(['docker', 'exec', n, 'nodetool', 'flush', ks], check=True)
        subprocess.run(['docker', 'exec', n, 'nodetool', 'snapshot', '-t', snap_tag, ks], check=True, stdout=subprocess.DEVNULL)
        lst = dexec(n, f'cd /var/lib/cassandra/data/{ks} && ls -d */snapshots/{snap_tag}', capture_output=True, text=True, check=True).stdout.split()
        tables = {}
        for d in lst:
            td = d.split('/')[0]
            files = dexec(n, f'cd /var/lib/cassandra/data/{ks}/{d} && ls', capture_output=True, text=True, check=True).stdout.split()
            tables[td] = {'table': td.rsplit('-', 1)[0], 'files': len(files)}
        tar_p = vdir / f'{variant}_node{i}.tar'
        # stream: per table dir, snapshot contents re-rooted at <table_dir>/
        with open(tar_p, 'wb') as f:
            subprocess.run(['docker', 'exec', n, 'sh', '-c', f'cd /var/lib/cassandra/data/{ks} && tar -cf - ' +
                            ' '.join(f'{td}/snapshots/{snap_tag}' for td in tables) +
                            f" --transform='s|/snapshots/{snap_tag}||'"], stdout=f, check=True)
        manifest['nodes'][f'node{i}'] = {'container': n, 'tar': tar_p.name, 'tables': tables, 'tar_bytes': tar_p.stat().st_size,
                                         'tar_sha256': sha(tar_p)}
    lt = json.loads((OUT / 'LOAD_TIMES.json').read_text())['variants'].get(label, {})
    manifest['load_validation'] = {k: lt.get(k) for k in ('status', 'writes', 'writes_per_table', 'digest_per_table', 'loader_digest_equals_step6',
                                                          'validation_step6_reference', 'load_seconds')}
    (vdir / 'MANIFEST.json').write_text(json.dumps(manifest, indent=1, sort_keys=True))
    with open(vdir / 'SHA256SUMS', 'w') as f:
        for p in sorted(vdir.iterdir()):
            if p.name != 'SHA256SUMS':
                f.write(f'{sha(p)}  {p.name}\n')
    return vdir, manifest


def send_dir(variant, vdir):
    dest = f'{CI}/preload/{variant}'
    files = sorted(p for p in vdir.iterdir())
    order = [p for p in files if p.name not in ('SHA256SUMS',)] + [vdir / 'SHA256SUMS']
    for p in order:
        want = sha(p)
        for w in (60, 120, 240, 480, 0):
            ok = ssh(f'mkdir -p {dest}').returncode == 0
            if ok:
                r = subprocess.run(['rsync', '-a', '--partial', '--bwlimit=40000', '-e', ' '.join(SSH), str(p), f'{C}:{dest}/{p.name}.part'])
                if r.returncode == 0:
                    rs = ssh(f'sha256sum {dest}/{p.name}.part').stdout.split()
                    if rs and rs[0] == want and ssh(f'mv {dest}/{p.name}.part {dest}/{p.name}').returncode == 0:
                        log('sent', variant, p.name); break
            log('send attempt failed', variant, p.name, 'retry in', w)
            if w == 0:
                raise RuntimeError(f'P4: send failed for {variant}/{p.name}')
            time.sleep(w)
    ssh(f'cd {dest} && sha256sum -c --quiet SHA256SUMS && touch DONE.READY', check=True)
    log('DONE.READY', variant)


def clear_snapshot(ks, snap_tag):
    for n in NODES:
        subprocess.run(['docker', 'exec', n, 'nodetool', 'clearsnapshot', '-t', snap_tag, '--', ks], check=True, stdout=subprocess.DEVNULL)


def main():
    st = load_state()
    p4_since = None
    while True:
        q = queue()
        if q is None:
            p4_since = p4_since or time.time()
            if time.time() - p4_since > 3600:
                panel('stopped_P4', 0.1, 'D3: C:INBOX/preload/QUEUE.txt inacessível há 1 h (P4)'); log('P4 queue unreachable'); return 4
            panel('waiting_file', 0.1, 'D3: aguardando QUEUE.txt de C (INBOX/preload/QUEUE.txt)')
            time.sleep(120); continue
        p4_since = None
        # 1) cleanup: our shipped variants imported by C
        for v, r in st['variants'].items():
            if r.get('status') == 'SENT' and ssh(f'test -e {CI}/preload/{v}/IMPORTED_OK').returncode == 0:
                clear_snapshot(r['keyspace'], r['snapshot_tag'])
                for p in (STAGE / v).glob('*.tar'):
                    p.unlink()                                  # local staging copy of our own temporary snapshot
                r.update(status='IMPORTED_OK_SNAPSHOT_CLEARED', cleared_utc=now()); save_state(st); log('cleared snapshot', v)
            elif r.get('status') == 'SENT' and ssh(f'test -e {CI}/preload/{v}/IMPORT_FAILED').returncode == 0 and not r.get('import_failed_seen'):
                r['import_failed_seen'] = now(); save_state(st); log('C reported IMPORT_FAILED for', v)
        claimed = claimed_remote()
        free = [v for v in q if v not in claimed]
        mine_pending = [v for v, r in st['variants'].items() if r.get('status') == 'SENT']
        done_n = sum(1 for r in st['variants'].values() if r.get('status', '').startswith('IMPORTED_OK'))
        if not free:
            if not mine_pending:
                panel('running', 0.98, f'D3: fila de C esgotada; {done_n} variantes de D importadas por C')
                log('queue exhausted; all our variants imported'); return 0
            panel('waiting_file', 0.9, f'D3: fila esgotada; aguardando IMPORTED_OK de C para {", ".join(mine_pending)}')
            time.sleep(120); continue
        v = free[0]
        if ssh(f'mkdir {CI}/preload/claims/{v}').returncode != 0:
            log('claim lost', v); continue
        label = label_of(v); snap = f'step12_preload_{label}'
        st['variants'][v] = {'label': label, 'snapshot_tag': snap, 'claimed_utc': now(), 'status': 'CLAIMED'}; save_state(st)
        log('claimed', v, label)
        panel('running', min(0.85, 0.1 + 0.03 * len(st['variants'])), f'D3: carregando {v} ({label}) para C; {done_n} importadas', eta='?')
        t0 = time.time()
        r = subprocess.run([PY, '-B', 'code/preload12.py', 'load', v, '--machine', 'D'], cwd=BUNDLE,
                           stdout=open(OUT / 'logs' / f'load_{v}.log', 'w'), stderr=subprocess.STDOUT)
        lt = json.loads((OUT / 'LOAD_TIMES.json').read_text())['variants'].get(label, {})
        if r.returncode != 0 or lt.get('status') != 'LOADED_VALIDATED':
            st['variants'][v].update(status='LOAD_OR_VALIDATION_FAILED', rc=r.returncode); save_state(st)
            ssh(f'echo "D load/validation failed {now()}" > {CI}/preload/claims/{v}/FAILED_ON_D')
            panel('stopped_P2', 0.5, f'D3: carga/validação de {v} falhou em D (P2); ver logs/load_{v}.log')
            log('P2 load failed', v); return 2
        ks = lt['keyspace']
        st['variants'][v].update(status='LOADED', keyspace=ks, load_seconds=lt.get('load_seconds'), load_wall_s=round(time.time() - t0, 1)); save_state(st)
        panel('running', min(0.85, 0.1 + 0.03 * len(st['variants'])), f'D3: snapshot e envio de {v} para C')
        vdir, man = snapshot_and_pack(v, label, ks, snap)
        st['variants'][v].update(status='PACKED', tar_bytes=sum(x['tar_bytes'] for x in man['nodes'].values())); save_state(st)
        send_dir(v, vdir)
        st['variants'][v].update(status='SENT', sent_utc=now()); save_state(st)


if __name__ == '__main__':
    sys.exit(main())
