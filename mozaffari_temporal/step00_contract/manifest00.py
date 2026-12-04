"""Step 00 manifests: SHA-256 of inputs/outputs and protected-hash snapshots (methodology + frozen V3 + historical benchmarks).

    python step00_contract/manifest00.py before|after|io
before/after: protected categories of the Step 2 contract (TS0-TS8, M1-M5, Stage 3, CandidateSpecs, QueryPlans, WritePlans, Stage 7/8 V3,
HBench, DDL, measurement outputs) + every file of methodology/unified_stage7_v3 and policy files. BEFORE is never overwritten; AFTER is
compared with BEFORE and with the independent reference snapshot taken by Step 8D earlier (HASHES_AFTER_8D.json); exit 1 on change.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
REPO = MT.parent
_s = importlib.util.spec_from_file_location('s2', REPO / 'scales_benchmarks/tsdb/step02_contracts/run_step02_contracts.py')
S2 = importlib.util.module_from_spec(_s); _s.loader.exec_module(S2)
REF8D = REPO / 'scales_benchmarks/tsdb/step08d_scientific_audit/manifests/HASHES_AFTER_8D.json'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


def snapshot():
    cats = S2.protected_hashes()
    v3 = {str(p.relative_to(REPO)): sha(p) for p in sorted((REPO / 'methodology/unified_stage7_v3').rglob('*'))
          if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'}
    cats['methodology_unified_stage7_v3_all_files'] = {'n_files': len(v3), 'aggregate_sha256': S2.sha_obj(v3), 'files': v3}
    git = lambda *a: subprocess.run(['git', *a], cwd=REPO, capture_output=True, text=True).stdout
    return {'utc': datetime.now(timezone.utc).isoformat(), 'head': git('rev-parse', 'HEAD').strip(), 'branch': git('branch', '--show-current').strip(),
            'working_tree_status': git('status', '--porcelain').splitlines(), 'categories': cats}


def compare(a, b, keys=None):
    out = {}
    for k in (keys or set(a) | set(b)):
        fa, fb = a.get(k, {}).get('files', {}), b.get(k, {}).get('files', {})
        d = sorted(f for f in set(fa) | set(fb) if fa.get(f) != fb.get(f))
        if d:
            out[k] = d
    return out


def main(cmd):
    m = HERE / 'manifests'; m.mkdir(exist_ok=True)
    if cmd == 'before':
        p = m / 'PROTECTED_HASHES_BEFORE.json'
        if p.exists():
            raise SystemExit('BEFORE exists (never overwritten)')
        s = snapshot()
        ref = json.loads(REF8D.read_text())['categories']
        common = [k for k in s['categories'] if k in ref]
        s['comparison_with_step08d_reference'] = {'reference': str(REF8D.relative_to(REPO)), 'categories_compared': common, 'changed': compare(ref, s['categories'], common)}
        p.write_text(json.dumps(s, indent=1, sort_keys=True) + '\n')
        print('BEFORE; vs Step 8D reference changed:', s['comparison_with_step08d_reference']['changed'] or 'none')
    elif cmd == 'after':
        b = json.loads((m / 'PROTECTED_HASHES_BEFORE.json').read_text()); a = snapshot()
        a['comparison'] = {'changed': compare(b['categories'], a['categories'])}; a['comparison']['identical'] = not a['comparison']['changed']
        (m / 'PROTECTED_HASHES_AFTER.json').write_text(json.dumps(a, indent=1, sort_keys=True) + '\n')
        print('AFTER identical:', a['comparison']['identical']); sys.exit(0 if a['comparison']['identical'] else 1)
    else:                                                           # io: inputs and outputs of Step 00
        ins = [MT / 'source/mozaffari2026_tkde.pdf', *sorted(p for p in (MT / 'source/mzf_code').rglob('*') if p.is_file() and '.git' not in p.parts)]
        outs = sorted(p for p in HERE.rglob('*') if p.is_file() and 'manifests' not in p.parts and '__pycache__' not in p.parts and '.pytest_cache' not in p.parts)
        outs += sorted((MT / 'source/reported').glob('*'))
        rec = {'inputs': {str(p.relative_to(MT)): sha(p) for p in ins}, 'outputs': {str(p.relative_to(MT)): sha(p) for p in outs},
               'mzf_code_commit': subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=MT / 'source/mzf_code', capture_output=True, text=True).stdout.strip()}
        (m / 'STEP00_IO_SHA256.json').write_text(json.dumps(rec, indent=1, sort_keys=True) + '\n')
        print('IO manifest:', len(rec['inputs']), 'inputs,', len(rec['outputs']), 'outputs')


if __name__ == '__main__':
    main(sys.argv[1])
