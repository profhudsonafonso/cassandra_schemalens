"""FASE C1 (machine C, Step 12, TSBS-DL-1.1, D15/D17): one sequential driver for the S3 preload.

Loop (sequential on purpose, so a local load is never timed while an import or a validation scan runs on the cluster):
  1. import every package from B/D that is ready (INBOX/preload/<label>/DONE.READY):
       SHA-256 of every file listed in SHA256SUMS (and every X.sha256) -> identical schema from the frozen catalog
       (bundle ddl/<label>.cql, keyspace ks_name('e12b3a', label)) -> per node: tar streamed into the node volume staging
       dir, chown cassandra, `nodetool import <ks> <table> <dir>` for every table -> exhaustive content validation
       (validate6, Step 6 S3 reference) -> preload/<label>/IMPORTED_OK.  Two failed imports of a label -> C loads it.
  2. otherwise claim the next free label of QUEUE.txt (`mkdir INBOX/preload/claims/<label>`) and load it on C with the
     frozen Step 6/7 loader binding (identical to Step 10 load_s3_C.py / bundle preload12.py), flush, validate ->
     LOAD_TIMES.json + preload/<label>/LOADED_ON_C;
  3. otherwise wait (2 min) for the packages of the labels claimed by B and D.
Ends when all 26 universe variants are present and content-validated -> PRESENT.json.
    python c1_preload_C.py            (run under sg docker with the repo .venv python)
"""
from __future__ import annotations

import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common12 as K  # noqa: E402

INBOX = Path(os.environ.get('SL_INBOX', '/home/hudson/Documents/schemalens/inbox'))
PRE = INBOX / 'preload'
BUNDLE = K.T / 'step12_tsbs_S3_preload_bundle'
FZ = json.loads((BUNDLE / 'PROTOCOL_TSBS_DL_1_1_FREEZE.json').read_text())
TAG = FZ['s3']['keyspace_tag']                     # e12b3a
DEV = FZ['s3']['deviation_ids']
COLS = {'protocol_version': FZ['protocol_version'], 'machine_id': 'C', 'cohort_scope': 'natural+aligned',
        'deviation_ids': DEV, 'source_campaign': 'step12'}
LT = K.HERE / 'LOAD_TIMES.json'
IMP = K.HERE / 'IMPORTS.json'
PRESENT = K.HERE / 'PRESENT.json'
ABORT = K.HERE / 'ABORT.flag'
SL = '/home/hudson/Documents/schemalens/sl_painel/sl_status.py'
STAGE = '/var/lib/cassandra/import_staging'
STEP10 = K.HERE / 'STEP10_KS_CHECK.json'


def log(*a):
    print(K.now(), *a, flush=True)


def panel(state, msg, progress=None, eta=None):
    cmd = [sys.executable, SL, 'set', '--state', state, '--phase', 'C1 pré-carga', '--msg', msg]
    if progress is not None:                       # sl_status expects a fraction 0..1; callers pass percent
        cmd += ['--progress', f'{progress / 100:.3f}']
    cmd += ['--detail', 'universo TSBS S3 = 26 variantes; 8 do Step 10 reaproveitadas; 18 novas: C carrega, B/D enviam snapshots (D15)']
    if eta:
        cmd += ['--eta', eta]
    subprocess.run(cmd, capture_output=True)


def sh(cmd, timeout=7200, inp=None):
    r = subprocess.run(cmd, capture_output=True, text=inp is None, timeout=timeout, stdin=inp)
    return r.returncode, (r.stdout if isinstance(r.stdout, str) else r.stdout.decode(errors='replace')), \
        (r.stderr if isinstance(r.stderr, str) else r.stderr.decode(errors='replace'))


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


def queue():
    return [l.strip() for l in (PRE / 'QUEUE.txt').read_text().splitlines() if l.strip() and not l.startswith('#')]


def universe():
    return [v['label'] for v in FZ['universe']['variants']]


def alias(label):
    return {v: k for k, v in FZ['universe']['aliases'].items()}[label]


def claim(label):
    try:
        os.mkdir(PRE / 'claims' / label)
    except FileExistsError:
        return False
    (PRE / 'claims' / label / 'OWNER').write_text(f'C {K.now()}\n')
    return True


def owner(label):
    d = PRE / 'claims' / label
    if (d / 'OWNER').exists():
        return (d / 'OWNER').read_text().split()[0]
    for m in ('MANIFEST.json', 'SNAPSHOT_MANIFEST.json'):
        j = K.jload(PRE / label / m, {}) or {}
        if j.get('loader_machine') or j.get('machine_id'):
            return j.get('loader_machine') or j.get('machine_id')
    for p in sorted((PRE / label).glob('*')) if (PRE / label).exists() else []:
        m = re.search(r'host([BD])|machine[_-]?([BD])|_([BD])[_.]', p.name)
        if m:
            return next(g for g in m.groups() if g)
    return 'B|D'


# ------------------------------------------------------------------ schema
def ddl(label):
    return (BUNDLE / 'ddl' / f'{label}.cql').read_text().replace('__KEYSPACE__', K.M.ks_name(TAG, label))


def create_schema(label, ks):
    st = K.setup(); KE = st['KE']
    if ks in K.keyspaces():
        log('drop partial keyspace (own Step 12 keyspace, D7)', ks)
        rc, o, e = sh(['docker', 'exec', KE.NAMES[0], 'cqlsh', '--request-timeout=600', '-e', f'DROP KEYSPACE {ks}'])
        if rc:
            raise RuntimeError('drop failed: ' + e[-400:])
        KE.K.wait_healthy()
        for n in KE.NAMES:                                    # drop leaves an auto-snapshot; remove it (own keyspace)
            sh(['docker', 'exec', n, 'nodetool', 'clearsnapshot', '--all', '--', ks])
            sh(['docker', 'exec', n, 'sh', '-c', f'rm -rf /var/lib/cassandra/data/{ks}'])
    f = K.LOGS / f'ddl_{label}.cql'; f.write_text(ddl(label))
    sh(['docker', 'cp', str(f), f'{KE.NAMES[0]}:/tmp/ddl_{label}.cql'])
    rc, o, e = sh(['docker', 'exec', KE.NAMES[0], 'cqlsh', '--request-timeout=600', '-f', f'/tmp/ddl_{label}.cql'])
    if rc or 'Error' in e:
        raise RuntimeError('DDL failed: ' + e[-400:])
    KE.K.wait_healthy()
    return sorted(re.findall(r'CREATE TABLE \S+?\.(\w+)', ddl(label)))


# ------------------------------------------------------------------ import
def verify_package(d):
    checked = {}
    sums = d / 'SHA256SUMS'
    if sums.exists():
        for line in sums.read_text().splitlines():
            if not line.strip():
                continue
            h, name = line.split(None, 1); name = name.strip().lstrip('*')
            p = d / name
            if not p.exists():
                p = d / Path(name).name
            if not p.exists():
                raise RuntimeError(f'SHA256SUMS lists missing file {name}')
            got = sha(p)
            if got != h:
                raise RuntimeError(f'SHA-256 mismatch {name}')
            checked[p.name] = h
    for s in d.glob('*.sha256'):
        x = d / s.name[:-7]
        if x.exists() and x.name not in checked:
            h = s.read_text().split()[0]
            if sha(x) != h:
                raise RuntimeError(f'SHA-256 mismatch {x.name}')
            checked[x.name] = h
    tars = sorted(p for p in d.iterdir() if re.search(r'\.tar(\.gz|\.zst)?$', p.name))
    if not tars:
        raise RuntimeError('no tar in package')
    if not all(t.name in checked for t in tars):
        raise RuntimeError('tar without SHA-256: ' + ','.join(t.name for t in tars if t.name not in checked))
    node = {}
    for t in tars:
        m = re.search(r'(?:_n|node[_-]?|rf3_n|n)([123])(?=\D*\.tar)', t.name)
        if not m:
            raise RuntimeError(f'cannot map tar to node: {t.name}')
        node[int(m.group(1))] = t
    if sorted(node) != [1, 2, 3]:
        raise RuntimeError(f'expected one tar per node, got {sorted(node)}')
    return node, checked


def import_node(n, tar, ks, tables):
    stage = f'{STAGE}/{ks}'
    sh(['docker', 'exec', n, 'sh', '-c', f'rm -rf {stage} && mkdir -p {stage}'])
    comp = 'z' if tar.name.endswith('.gz') else ''
    with open(tar, 'rb') as f:
        rc, o, e = sh(['docker', 'exec', '-i', n, 'tar', f'-x{comp}', '-C', stage], inp=f)
    if rc:
        raise RuntimeError(f'{n}: tar extract failed {e[-300:]}')
    sh(['docker', 'exec', n, 'chown', '-R', 'cassandra:cassandra', stage])
    rc, o, e = sh(['docker', 'exec', n, 'find', stage, '-name', '*-Data.db'])
    dirs = sorted({str(Path(x).parent) for x in o.split()})
    per = {}
    for dd in dirs:
        t = None
        for c in reversed(Path(dd).parts):
            base = re.sub(r'-[0-9a-f]{32}$', '', c)
            if base in tables:
                t = base; break
        if t is None:
            raise RuntimeError(f'{n}: cannot map {dd} to a table of {ks}')
        per.setdefault(t, []).append(dd)
    if sorted(per) != sorted(tables):
        raise RuntimeError(f'{n}: tables in package {sorted(per)} != schema {sorted(tables)}')
    res = {}
    for t, ds in per.items():
        nfiles = int(sh(['docker', 'exec', n, 'sh', '-c', f'ls {" ".join(ds)} | grep -c -- -Data.db'])[1].strip() or 0)
        t0 = time.time()
        rc, o, e = sh(['docker', 'exec', n, 'nodetool', 'import', '--', ks, t, *ds], timeout=7200)
        left = sh(['docker', 'exec', n, 'sh', '-c', f'find {" ".join(ds)} -name "*-Data.db" | wc -l'])[1].strip()
        if rc or 'fail' in (o + e).lower() or left != '0':
            raise RuntimeError(f'{n} {t}: nodetool import rc={rc} left={left} {(o + e)[-400:]}')
        res[t] = {'sstables': nfiles, 'dirs': len(ds), 'seconds': round(time.time() - t0, 1)}
    sh(['docker', 'exec', n, 'rm', '-rf', stage])
    return res


def do_import(label, imps):
    st = K.setup(); KE = st['KE']
    d = PRE / label; ks = K.M.ks_name(TAG, label)
    rec = imps['variants'].setdefault(label, {'label': label, 'alias': alias(label), 'keyspace': ks, 'attempts': []})
    att = {'started_utc': K.now(), 'loader_machine': owner(label)}
    rec['attempts'].append(att); K.jdump(IMP, imps)
    panel('running', f'importando {alias(label)} ({label}) de {att["loader_machine"]}: SHA-256, esquema, nodetool import, validação',
          progress=progress())
    try:
        K.swap_guard()
        t0 = time.time()
        node, checked = verify_package(d)
        att['sha256_verified'] = checked
        tables = create_schema(label, ks)
        att['tables'] = tables
        att['nodes'] = {}
        for i, n in enumerate(KE.NAMES, 1):
            att['nodes'][n] = {'tar': node[i].name, **{'tables': import_node(n, node[i], ks, tables)}}
            K.jdump(IMP, imps)
        att['import_seconds'] = round(time.time() - t0, 1)
        ex = K.validate(ks, label)
        att['validation'] = {k: ex[k] for k in ('status', 'seconds', 'reference', 'keyspace', 'utc') if k in ex}
        att['validation']['per_table'] = {t: {k: y.get(k) for k in ('rows_read', 'rows_written', 'count_equal', 'digest_equal')}
                                          for t, y in ex.get('per_table', {}).items()}
        if ex['status'] != 'PASS':
            raise RuntimeError('content validation FAIL after import')
        for j in d.glob('*.json'):                         # loader-side records shipped with the package (load times, D17)
            try:
                att.setdefault('package_json', {})[j.name] = json.loads(j.read_text())
            except Exception:  # noqa: BLE001
                pass
        att['status'] = 'IMPORTED_VALIDATED'; att['finished_utc'] = K.now()
        rec['status'] = 'IMPORTED_VALIDATED'; rec['source'] = f'imported_{att["loader_machine"]}'
        K.jdump(IMP, imps)
        (d / 'IMPORTED_OK').write_text(f'{ks} content PASS (validate6 vs Step 6 S3 reference) {K.now()} machine C\n')
        log('IMPORTED_OK', label, ks, att['import_seconds'], 's')
        return True
    except Exception as e:  # noqa: BLE001
        att['status'] = 'FAILED'; att['error'] = str(e)[-800:]; att['finished_utc'] = K.now()
        rec['status'] = 'IMPORT_FAILED'
        K.jdump(IMP, imps)
        log('IMPORT FAILED', label, e)
        return False


# ------------------------------------------------------------------ local load
_LOADER = {}


def loader():
    if _LOADER:
        return _LOADER
    st = K.setup(); LD = st['LD']
    dsm = importlib.import_module('methodology.tsbs.stage9.dataset'); orig = dsm.load_cpu_dataset
    dsm.load_cpu_dataset = lambda path, max_observations: orig(path, max_observations=max(max_observations, K.HOSTS_S3 * 216 + 1))
    frozen_load_variant = K.M.load_variant

    def tsbs_load_unit(self, proxy, v, scale, shard, first):        # identical to run7 / Step 10 / bundle preload12 binding
        ds_ = self.load_cpu_dataset(LD.C.TMP / f'tsbs_shards/shard_{shard:04d}.txt.gz', max_observations=50000)
        return frozen_load_variant(proxy, proxy.keyspace_target, v, self.deps, self.writes, ds_, lambda **k: None)['physical_writes']
    LD.Bench.tsbs_load_unit = tsbs_load_unit
    _LOADER['byl'] = {v['label']: v for v in json.loads((K.REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())['variants']}
    return _LOADER


def do_load(label, times, why='claimed by C'):
    st = K.setup(); KE, C4, LD = st['KE'], st['C4'], st['LD']
    byl = loader()['byl']; ks = K.M.ks_name(TAG, label)
    panel('running', f'carregando {alias(label)} ({label}) em C ({why}); ~25–30 min por variante', progress=progress())
    sg = K.swap_guard()
    if any(v['swap.current'] for v in sg['nodes'].values()):
        log('swap.current > 0 before load -> cold restart (frozen procedure) to clear swap')
        KE.K.cold_restart(); K.swap_guard()
    if ks in K.keyspaces():
        create_schema_drop_only(ks)
    gate = C4.disk_gate(int(st['fz']['disk_gate_bytes']['tsbs']['S3']), K.HERE / 'logs/disk_checks.jsonl', f'before load {ks}')
    rec = {**COLS, 'label': label, 'alias': alias(label), 'keyspace': ks, 'reason': why, 'started_utc': K.now(),
           'disk_free_bytes': gate.get('free_bytes'), 'status': 'LOADING'}
    times['variants'][label] = rec; K.jdump(LT, times)
    t0 = time.time()
    ld = LD.load_deployment('tsbs', byl[label], 'S3', ks, K.LOGS, flag=str(ABORT))
    t_load = time.time() - t0
    for n in KE.NAMES:
        KE.K.nodetool(n, 'flush', ks)
    ex = K.validate(ks, label)
    ref = K.reference(label)
    loader_eq = ld['digest_per_table'] == ref['digest_per_table'] and ld['writes_per_table'] == ref['writes_per_table']
    ok = ex['status'] == 'PASS' and loader_eq
    rec.update({'load_seconds': ld['seconds'], 'load_wall_seconds': round(t_load, 1), 'writes': sum(ld['writes_per_table'].values()),
                'writes_per_table': ld['writes_per_table'], 'digest_per_table': ld['digest_per_table'], 'retries': ld['retries'],
                'loader_digest_equals_step6': loader_eq, 'validation_step6_reference': ex['status'],
                'validation_seconds': ex.get('seconds'), 'seconds_total': round(time.time() - t0, 1), 'finished_utc': K.now(),
                'status': 'LOADED_VALIDATED' if ok else 'VALIDATION_FAILED'})
    K.jdump(LT, times)
    (PRE / label).mkdir(exist_ok=True)
    if ok:
        (PRE / label / 'LOADED_ON_C').write_text(f'{ks} {K.now()}\n')
    log('LOADED', label, ks, rec['status'], rec['load_seconds'])
    if not ok:
        raise SystemExit(f'P2: content validation failed for {ks}')


def create_schema_drop_only(ks):
    st = K.setup(); KE = st['KE']
    log('drop partial keyspace before reload (own Step 12 keyspace, D7)', ks)
    sh(['docker', 'exec', KE.NAMES[0], 'cqlsh', '--request-timeout=600', '-e', f'DROP KEYSPACE {ks}'])
    KE.K.wait_healthy()
    for n in KE.NAMES:
        sh(['docker', 'exec', n, 'nodetool', 'clearsnapshot', '--all', '--', ks])
        sh(['docker', 'exec', n, 'sh', '-c', f'rm -rf /var/lib/cassandra/data/{ks}'])


# ------------------------------------------------------------------ status
def present_map():
    s10 = K.jload(STEP10, {'variants': {}})['variants']
    out = {}
    for a, r in s10.items():
        if r.get('status') == 'PASS':
            out[r['label']] = {'alias': a, 'keyspace': r['keyspace'], 'source': 'step10_reused (D13/D15)', 'validation': 'PASS'}
    times = K.jload(LT, {'variants': {}}); imps = K.jload(IMP, {'variants': {}})
    for l, r in times.get('variants', {}).items():
        if r.get('status') == 'LOADED_VALIDATED':
            out[l] = {'alias': alias(l), 'keyspace': r['keyspace'], 'source': 'loaded_C', 'validation': 'PASS'}
    for l, r in imps.get('variants', {}).items():
        if r.get('status') == 'IMPORTED_VALIDATED' and l not in out:
            out[l] = {'alias': alias(l), 'keyspace': r['keyspace'], 'source': r.get('source', 'imported'), 'validation': 'PASS'}
    return out


def progress():
    return round(100 * len(present_map()) / len(universe()))


def main():
    times = K.jload(LT, None) or {**COLS, 'scale': 'S3', 'keyspace_tag': TAG,
                                  'loader': 'Step 6 bounded-memory loader, Step 7 loading policy (run7 TSBS binding)',
                                  'raw_reference_for_D17': {'label': 'H_4c07db3d50ba', 'load_seconds': 1356.78,
                                                            'source': 'step10_tsbs_S3_hostC LOAD (same machine, same frozen loader)'},
                                  'variants': {}}
    imps = K.jload(IMP, None) or {**COLS, 'variants': {}}
    st = K.setup(); KE = st['KE']
    KE.K.wait_healthy()
    os.sched_setaffinity(0, set(st['fz']['loading_policy']['worker_cpus']) | {8, 9, 10, 11})
    mon_csv = K.HERE / f'logs/monitor_c1_{time.strftime("%Y%m%dT%H%M%S")}.csv'
    mon = subprocess.Popen(['taskset', '-c', '22,23', sys.executable, str(K.S7 / 'monitor7.py'), str(mon_csv), str(ABORT)],
                           stdout=subprocess.DEVNULL, stderr=open(str(mon_csv) + '.err', 'w'))
    last_panel = 0
    try:
        while True:
            if ABORT.exists():
                raise SystemExit('ABORT flag: ' + ABORT.read_text())
            pres = present_map()
            # 1. imports ready
            ready = [l for l in queue() if l not in pres and (PRE / l / 'DONE.READY').exists() and not (PRE / l / 'IMPORTED_OK').exists()]
            did = False
            for l in ready:
                fails = sum(1 for a in imps['variants'].get(l, {}).get('attempts', []) if a.get('status') == 'FAILED')
                if fails >= 2:
                    continue
                do_import(l, imps); did = True
            if did:
                continue
            # two failed imports -> load on C
            for l in queue():
                fails = sum(1 for a in imps['variants'].get(l, {}).get('attempts', []) if a.get('status') == 'FAILED')
                if l not in present_map() and fails >= 2 and times['variants'].get(l, {}).get('status') != 'LOADED_VALIDATED':
                    do_load(l, times, why='2 imports failed (v7 C1)'); did = True; break
            if did:
                continue
            # 2. claim next free label
            for l in queue():
                if l in pres:
                    continue
                if claim(l):
                    do_load(l, times); did = True; break
                if (PRE / 'claims' / l / 'OWNER').exists() and (PRE / 'claims' / l / 'OWNER').read_text().startswith('C') \
                        and times['variants'].get(l, {}).get('status') != 'LOADED_VALIDATED':
                    do_load(l, times, why='resume own claim'); did = True; break
            if did:
                continue
            # 3. done?
            pres = present_map()
            if len(pres) == len(universe()):
                K.jdump(PRESENT, {**COLS, 'finished_utc': K.now(), 'n': len(pres), 'variants': pres})
                panel('running', f'C1 concluída: {len(pres)}/26 variantes presentes e validadas', progress=100)
                log('C1 COMPLETE', len(pres))
                return 0
            if time.time() - last_panel > 240:
                waiting = [alias(l) for l in queue() if l not in pres]
                panel('waiting_file', f'{len(pres)}/26 presentes e validadas; aguardando pacotes de B/D: {" ".join(waiting)}',
                      progress=round(100 * len(pres) / 26))
                last_panel = time.time()
                K.jdump(PRESENT, {**COLS, 'updated_utc': K.now(), 'n': len(pres), 'variants': pres, 'complete': False})
            time.sleep(120)
    finally:
        Path(str(mon_csv) + '.stop').touch()
        try:
            mon.wait(timeout=180)
        except Exception:  # noqa: BLE001
            mon.kill()


if __name__ == '__main__':
    sys.exit(main())
