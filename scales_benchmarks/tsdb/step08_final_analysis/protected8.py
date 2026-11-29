"""Step 8 protected snapshot: Step 2 methodology categories (TS0-TS8, M1-M5, Stage 3 activation, CandidateSpecs, QueryPlans, WritePlans, Stage 7/8 V3, Pareto, HBench, DDL, historical measurement outputs) + every file of the Step 1-7 evidence folders."""
import hashlib, importlib.util, json, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
HERE = Path(__file__).resolve().parent; REPO = HERE.parents[2]
_s = importlib.util.spec_from_file_location('s2', REPO / 'scales_benchmarks/tsdb/step02_contracts/run_step02_contracts.py')
S2 = importlib.util.module_from_spec(_s); _s.loader.exec_module(S2)
EVID = ['step01_audit', 'step02_contracts', 'step03_datasets', 'step04_single_node', 'step05_cluster', 'step06_storage_calibration', 'step07_performance']

def snapshot():
    cats = S2.protected_hashes()
    for e in EVID:
        files = {str(p.relative_to(REPO)): S2.sha(p) for p in sorted((REPO / 'scales_benchmarks/tsdb' / e).rglob('*'))
                 if p.is_file() and '__pycache__' not in p.parts and '.pytest_cache' not in p.parts and 'outboxes' not in p.parts and '_views' not in p.parts}
        cats[f'evidence_{e}'] = {'n_files': len(files), 'aggregate_sha256': S2.sha_obj(files), 'files': files}
    git = {c: subprocess.run(c.split(), capture_output=True, text=True, cwd=REPO).stdout.strip() for c in ('git rev-parse HEAD', 'git branch --show-current', 'git status --short')}
    return {'utc': datetime.now(timezone.utc).isoformat(), 'git': git, 'categories': cats, 'containers': S2.containers()}

if __name__ == '__main__':
    out = HERE / 'manifests' / ('PROTECTED_HASHES_' + sys.argv[1].upper() + '.json')
    snap = snapshot()
    if sys.argv[1] == 'after':
        b = json.loads((HERE / 'manifests/PROTECTED_HASHES_BEFORE.json').read_text())['categories']
        ch = {k: sorted(f for f in set(v['files']) | set(snap['categories'][k]['files']) if v['files'].get(f) != snap['categories'][k]['files'].get(f)) for k, v in b.items()}
        snap['comparison'] = {'identical': not any(ch.values()), 'changed': {k: v for k, v in ch.items() if v}}
    out.write_text(json.dumps(snap, indent=1, sort_keys=True) + '\n')
    print(out.name, snap.get('comparison', {}).get('identical', 'recorded'), {k: v['n_files'] for k, v in snap['categories'].items()})
