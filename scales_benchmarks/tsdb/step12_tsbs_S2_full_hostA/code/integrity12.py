"""Step 12 integrity guard (machine A): SHA-256 of every file under scales_benchmarks/tsdb that belongs to Steps 1-11
(everything except the new step12_* / step13_* folders and the received Step 12 packages), plus the 8D protected set (lib10).

    python integrity12.py before   -> manifests/HASHES_BEFORE.json (refuses to overwrite)
    python integrity12.py after    -> manifests/HASHES_AFTER.json ; exit 1 on any change
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
S12 = HERE.parent
TS = S12.parent
sys.path.insert(0, str(TS / 'step10_tsbs_deadline/code'))
import lib10 as L  # noqa: E402


def new(name):
    return name.startswith('step12_') or name.startswith('step13_')


def files():
    out = {}
    for top in sorted(p for p in TS.iterdir() if p.is_dir() and not new(p.name)):
        for p in sorted(top.rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts and not p.name.endswith('.pyc'):
                out[str(p.relative_to(TS))] = L.sha(p)
    return out


def main(mode):
    b = S12 / 'manifests/HASHES_BEFORE.json'
    snap = {'utc': L.now(), 'machine_id': 'A', 'scope': 'Steps 1-11 under scales_benchmarks/tsdb + 8D protected set',
            'files': files(), 'i8d': L.snapshot()['categories']}
    if mode == 'before':
        if b.exists():
            raise SystemExit('HASHES_BEFORE.json exists (never overwritten)')
        L.jdump(b, snap); print('BEFORE', len(snap['files']), 'files'); return 0
    old = L.jload(b)
    changed = sorted(k for k, v in old['files'].items() if snap['files'].get(k) != v)
    added = sorted(set(snap['files']) - set(old['files']))
    i8 = L._i8d().compare(old['i8d'], snap['i8d'])
    snap['comparison'] = {'changed_or_removed': changed, 'added_outside_new_dirs': added, 'i8d_changed': i8,
                          'identical': not changed and not added and not i8}
    L.jdump(S12 / 'manifests/HASHES_AFTER.json', snap)
    print('AFTER identical:', snap['comparison']['identical'], 'changed', len(changed), 'added', len(added))
    return 0 if snap['comparison']['identical'] else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
