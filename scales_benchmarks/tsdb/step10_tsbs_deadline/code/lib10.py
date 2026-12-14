"""Step 10 (machine A) shared helpers: state, decisions, integrity guard, inter-machine transfer (Section 6 of
prompts_escalas_S2_S3_v5.md).

    python lib10.py integrity-before    # snapshot -> manifests/HASHES_BEFORE.json (8D protected set + every 8D file); refuses to overwrite
    python lib10.py integrity-check     # recompute and compare with HASHES_BEFORE.json (no write); exit 1 on change
    python lib10.py integrity-after     # recompute -> manifests/HASHES_AFTER.json; exit 1 on change
    python lib10.py send <file> <B|C|D> # Section 6 transfer (MEASURING-aware, sha-checked, .READY last)
    python lib10.py routes              # Section 6 connectivity test A -> B, C, D (3 attempts, 1 min apart)
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
S10 = HERE.parent
TS = S10.parent
REPO = TS.parents[1]
# machine-specific settings (environment; defaults = machine A). C sets SL_MACHINE_ID=C, SL_INBOX=<BASE>/inbox, SL_STATE=<BASE>/STATE.json
STATE = Path(os.environ.get('SL_STATE', str(REPO / 'STATE.json')))
DECISIONS = S10 / 'DECISIONS.json'
INBOX = Path(os.environ.get('SL_INBOX', '/home/hudson/schemalens_inbox'))
MACHINE_ID = os.environ.get('SL_MACHINE_ID', 'A')
PROTOCOL_VERSION = 'TSBS-DL-1.0'
HOSTS = {'B': ('hudson_sudo@150.162.57.140', '/home/hudson_sudo/Documents/schemalens/schemalens_cassandra/inbox'),
         'C': ('hudson@150.162.57.154', '/home/hudson/Documents/schemalens/inbox'),
         'D': ('hudson@150.162.57.169', '/home/hudson/schemalens/inbox'),
         'A': ('hudson@150.162.57.138', '/home/hudson/schemalens_inbox')}
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=20']


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


def jload(p, default=None):
    p = Path(p)
    return json.loads(p.read_text()) if p.exists() else default


def jdump(p, obj):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + '.tmp'); tmp.write_text(json.dumps(obj, indent=1, sort_keys=True, default=str) + '\n'); tmp.replace(p)


# ------------------------------------------------------------------ state / decisions
def state():
    return jload(STATE, {'machine_id': MACHINE_ID, 'created_utc': now(), 'phases': {}, 'sent': {}, 'received': {}, 'events': []})


def save_state(st):
    st['updated_utc'] = now(); jdump(STATE, st)


def event(msg, **kw):
    st = state(); st.setdefault('events', []).append({'utc': now(), 'msg': msg, **kw}); save_state(st)


def phase(name, status, **kw):
    st = state(); st['phases'][name] = {'status': status, 'utc': now(), **kw}; save_state(st)


def decide(did, rule, value, evidence, note=''):
    d = jload(DECISIONS, {'machine_id': MACHINE_ID, 'decisions': []})
    d['decisions'] = [x for x in d['decisions'] if x['id'] != did] + [{'id': did, 'rule': rule, 'value': value, 'evidence': evidence,
                                                                       'note': note, 'utc': now()}]
    jdump(DECISIONS, d)


# ------------------------------------------------------------------ integrity guard (8D protected set + the 8D folder itself)
def _i8d():
    s = importlib.util.spec_from_file_location('i8d', TS / 'step08d_scientific_audit/integrity/integrity8d.py')
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def snapshot():
    m = _i8d(); snap = m.snapshot()
    files = {str(p.relative_to(REPO)): sha(p) for p in sorted((TS / 'step08d_scientific_audit').rglob('*'))
             if p.is_file() and not m.excluded(p)}
    snap['categories']['step08d_scientific_audit_folder'] = {'n_files': len(files), 'files': files}
    return snap


def integrity(mode):
    m = _i8d(); out_b = S10 / 'manifests/HASHES_BEFORE.json'
    if mode == 'before':
        if out_b.exists():
            raise SystemExit('HASHES_BEFORE.json exists (never overwritten)')
        jdump(out_b, snapshot()); print('BEFORE recorded'); return 0
    b = jload(out_b); a = snapshot(); ch = m.compare(b['categories'], a['categories'])
    if mode == 'after':
        a['comparison'] = {'changed': ch, 'identical': not ch}; jdump(S10 / 'manifests/HASHES_AFTER.json', a)
    print(mode.upper(), 'identical:', not ch, {k: len(v) for k, v in ch.items()})
    return 0 if not ch else 1


# ------------------------------------------------------------------ network (Section 6)
def run(cmd, timeout=600):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def routes(attempts=3, wait=60):
    res = {}
    for k, (h, _) in ((k, v) for k, v in HOSTS.items() if k != MACHINE_ID):
        for i in range(attempts):
            r = run(SSH + [h, 'hostname -I'], timeout=60)
            if r.returncode == 0:
                res[k] = {'ok': True, 'attempts': i + 1, 'ip': r.stdout.split()[0]}; break
            res[k] = {'ok': False, 'attempts': i + 1, 'err': r.stderr[-300:]}
            if i < attempts - 1:
                time.sleep(wait)
    return res


def measuring_local():
    return (INBOX / 'MEASURING').exists()


def send(path, dest, log=print):
    """Section 6: mkdir -> rsync to .part -> remote sha256 == local -> mv + .sha256 + .READY (last). MEASURING-aware on both ends."""
    path = Path(path); h, inbox = HOSTS[dest]; name = path.name; local = sha(path)
    st = state()
    if st['sent'].get(f'{dest}:{name}', {}).get('sha256') == local:
        log(f'already sent {name} -> {dest}'); return True
    t0 = time.time(); backoff = [60, 120, 240, 480]; k = 0
    while True:
        try:
            while measuring_local():
                log('local MEASURING: not sending'); time.sleep(300)
            if run(SSH + [h, f'test -e {inbox}/MEASURING'], timeout=60).returncode == 0:
                log(f'{dest} MEASURING: retry in 5 min'); time.sleep(300); continue
            assert run(SSH + [h, f'mkdir -p {inbox}'], timeout=60).returncode == 0, 'mkdir failed'
            r = run(['rsync', '-a', '--partial', '--bwlimit=40000', '-e', ' '.join(SSH), str(path), f'{h}:{inbox}/{name}.part'], timeout=6 * 3600)
            assert r.returncode == 0, r.stderr[-300:]
            rs = run(SSH + [h, f'sha256sum {inbox}/{name}.part'], timeout=3600).stdout.split()
            assert rs and rs[0] == local, f'remote sha mismatch {rs[:1]} != {local}'
            r = run(SSH + [h, f'mv {inbox}/{name}.part {inbox}/{name} && echo "{local}  {name}" > {inbox}/{name}.sha256 && touch {inbox}/{name}.READY'], timeout=120)
            assert r.returncode == 0, r.stderr[-300:]
            ok = run(SSH + [h, f'test -e {inbox}/{name}.READY'], timeout=60).returncode == 0
            assert ok, 'READY not visible'
            st = state(); st['sent'][f'{dest}:{name}'] = {'sha256': local, 'bytes': path.stat().st_size, 'utc': now(), 'host': h, 'inbox': inbox}
            save_state(st); log(f'sent {name} -> {dest} ({path.stat().st_size} B) READY confirmed'); return True
        except Exception as e:  # noqa: BLE001  network failures are retried with growing back-off (Section 6)
            if time.time() - t0 > 3600:
                event('P4_NETWORK', dest=dest, file=name, error=str(e)); raise SystemExit(f'P4: transfer to {dest} failing for > 1 h: {e}')
            w = backoff[min(k, 3)]; k += 1; log(f'transfer error ({e}); retry in {w} s'); time.sleep(w)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0].startswith('integrity-'):
        sys.exit(integrity(a[0].split('-', 1)[1]))
    if a[0] == 'routes':
        r = routes(); print(json.dumps(r)); st = state(); st['routes'] = {'utc': now(), **r}; save_state(st)
        sys.exit(0 if all(v['ok'] for v in r.values()) else 1)
    if a[0] == 'send':
        send(a[1], a[2])
