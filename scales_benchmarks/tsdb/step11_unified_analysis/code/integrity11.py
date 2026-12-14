"""Step 11 integrity guard: SHA-256 of every pre-existing file under scales_benchmarks/tsdb (Steps 1-8, 8D, Step 10 of
machine A) plus the 8D protected set (via lib10). New files (step11 itself and the extracted result packages of B, C, D)
are outside the protected set.

    python integrity11.py before   -> manifests/HASHES_BEFORE.json (refuses to overwrite)
    python integrity11.py after    -> manifests/HASHES_AFTER.json ; exit 1 on any change
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
S11 = HERE.parent
TS = S11.parent
sys.path.insert(0, str(TS / 'step10_tsbs_deadline/code'))
import lib10 as L  # noqa: E402

NEW = {'step11_unified_analysis', 'step10_tpcx_S2_hostB', 'step10_tsbs_S3_hostC', 'step10_tpcx_S3_hostD'}


def files():
    out = {}
    for top in sorted(p for p in TS.iterdir() if p.is_dir() and p.name not in NEW):
        for p in sorted(top.rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts and not p.name.endswith('.pyc'):
                out[str(p.relative_to(TS))] = L.sha(p)
    return out


def main(mode):
    b = S11 / 'manifests/HASHES_BEFORE.json'
    snap = {'utc': L.now(), 'machine_id': 'A', 'files': files(), 'i8d': L.snapshot()['categories']}
    if mode == 'before':
        if b.exists():
            raise SystemExit('HASHES_BEFORE.json exists (never overwritten)')
        L.jdump(b, snap); print('BEFORE', len(snap['files']), 'files'); return 0
    old = L.jload(b)
    changed = sorted(k for k, v in old['files'].items() if snap['files'].get(k) != v)
    added = sorted(set(snap['files']) - set(old['files']))
    i8 = L._i8d().compare(old['i8d'], snap['i8d'])
    snap['comparison'] = {'changed_or_removed': changed, 'added_outside_new_dirs': added, 'i8d_changed': i8,
                          'identical': not changed and not i8}
    L.jdump(S11 / 'manifests/HASHES_AFTER.json', snap)
    print('AFTER identical:', snap['comparison']['identical'], 'changed', len(changed), 'added', len(added), 'i8d', {k: len(v) for k, v in i8.items()})
    return 0 if snap['comparison']['identical'] else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
