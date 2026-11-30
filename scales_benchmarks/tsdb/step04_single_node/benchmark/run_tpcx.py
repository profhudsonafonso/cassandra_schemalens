"""Step 4 TPCx-IoT harness: the frozen V2 protocol-v1 harness (tpcx_iot/v2_protocolo_v1/tpcx_v1/measure.py, unchanged
on disk) with a Step 4 registration. In-memory substitutions (declared): new dedicated container/port/run tag,
LOCAL_QUORUM default consistency, disk gate before every variant load and repetition, physical storage captured
(a) right after the seed load + flush (post-seed point) and (b) after the full ingestion workload (tablestats point).
Workload, read probes, 2 read threads, watermark semantics, oracle and generator are unchanged.

    python run_tpcx.py --out DIR
"""
from __future__ import annotations

import argparse
import importlib
import json
import subprocess
import sys
from pathlib import Path

STEP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STEP))
import common_s4 as C  # noqa: E402

V2 = C.REPO / 'tpcx_iot/v2_protocolo_v1'


def run(out):
    cfg = C.read(STEP / 'manifests/PROTOCOL_FREEZE.json')['tpcx']
    for p in (V2 / 'frozen_design', C.PROTOCOL_DIR, V2 / 'tpcx_v1'):
        sys.path.insert(0, str(p))
    CP = importlib.import_module('common_paths'); M = importlib.import_module('measure')
    v2 = C.read(V2 / 'PREREGISTRATION_TPCX_V1.json')
    if out.exists():
        raise SystemExit(f'{out} exists; Step 4 outputs are never overwritten')
    out.parent.mkdir(parents=True, exist_ok=True)
    hreg = {'status': 'STEP4_HARNESS_REGISTRATION (S0; from manifests/PROTOCOL_FREEZE.json)', 'variants': v2['variants'], 'aa_pairs': v2['aa_pairs'],
            'container': cfg['container'], 'port': cfg['port'], 'run_tag': cfg['run_tag'], 'measurement_seed_base': cfg['measurement_seed_base'],
            'code_sha256': CP.code_hashes(), 'design_phase': {'frozen_sha256': CP.frozen_hashes()}, 'consistency': C.CONSISTENCY,
            'workload': M.WORKLOAD}
    reg_path = out.parent / f'{out.name}_HARNESS_REGISTRATION.json'
    with reg_path.open('x') as f:
        json.dump(hreg, f, indent=2, sort_keys=True, default=str)
    sto = out.parent / f'{out.name}_storage'; sto.mkdir(exist_ok=True)
    E = M.E
    C.patch_env(E, sto, cfg['container'], 2 * 1024 ** 3, 'tpcx-after-ingestion')
    orig_gate = E.flush_gate

    def flush_gate(name, keyspaces):                         # called once per run, right after the seed load + flush
        g = orig_gate(name, keyspaces)
        C.append_jsonl(sto / 'seed_storage.jsonl', {'point': 'AFTER_SEED_LOAD_AND_FLUSH', **C.physical_storage(name, keyspaces)})
        return g
    E.flush_gate = flush_gate
    orig_rv = M.run_variant

    def run_variant(v, rep, pos, attempt, *a, **k):
        C.disk_gate(100 * 1024 ** 2, sto / 'disk_checks.jsonl', f"before variant {v['label']} rep {rep} attempt {attempt}")
        return orig_rv(v, rep, pos, attempt, *a, **k)
    M.run_variant = run_variant
    M.PREREG = reg_path
    C.dump(out.parent / f'{out.name}_CONSISTENCY.json', C.set_consistency())
    sys.argv = ['measure.py', '--out', str(out)]
    try:
        M.main()
    finally:
        subprocess.run(['docker', 'stop', cfg['container']], capture_output=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True, type=Path)
    run(ap.parse_args().out.resolve())
