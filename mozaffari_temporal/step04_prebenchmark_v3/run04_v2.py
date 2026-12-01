"""Step 04 v2 (EMENDA-B) - Stage 7/8 V3 (unmodified unified_stage7_v3) on the Employees design space, freeze, verify and C6-R ablation.

    python run04.py stage78 <variant> --out DIR [--c6r]   # one Stage 7/8 run under guards.firewall() (also used by the fresh-process rerun)
    python run04.py all                                     # 6 variants -> outputs/<variant>/prebenchmark; freeze; verify; ablation
    python run04.py verify                                  # verify every freeze (ABORT on any change)
Freeze wrapper (unified_stage7_v3.freeze is bound to its four benchmarks; this reproduces its logic for the Employees variants):
FROZEN.sha256 = V3 code hashes (provenance.code_hashes), live input hashes (= 00_input_hashes.json), hashes of the deterministic outputs
00-11, scenario, protocol files and the Step 02 measurement inputs (sequences, pools, oracle), plus a byte-for-byte rerun in a fresh process.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
REPO = MT.parent
sys.path.insert(0, str(REPO / 'methodology'))
sys.path.insert(0, str(HERE))
from unified_stage7_v3 import guards  # noqa: E402
from unified_stage7_v3.provenance import code_hashes, dump, run_prebenchmark, sha  # noqa: E402

OUT = HERE / 'outputs_v2'
ABL = HERE / 'ablation_C6R_v2'
DET = ['00_input_hashes.json', '01_scenario.json', '02_query_read_vectors.json', '03_write_vectors.json', '04_candidate_footprints.json',
       '05_deployment_vectors.json', '06_complete_deployments.json', '07_pareto_front.json', '08_diversity_selection.json', '09_hbench_v3.json',
       '10_hbench_routes.json', '11_selection_trace.json']
PROTOCOL = ['methodology/protocolo_v1/protocol_v1.json', 'methodology/protocolo_v1/cassandra_env.py', 'methodology/protocolo_v1/slstats.py',
            'methodology/protocolo_v1/method_eval.py']
HARNESS = ['mozaffari_temporal/step02_workload_oracle/SEQUENCES.json', 'mozaffari_temporal/step02_workload_oracle/INSTANCE_POOLS.json',
           'mozaffari_temporal/step02_workload_oracle/oracle02.py', 'mozaffari_temporal/step02_workload_oracle/ORACLE_EXPECTED_SF1.json',
           'mozaffari_temporal/step01_dataset/lib01.py', 'mozaffari_temporal/step01_dataset/SCALE_MANIFEST.json']


def stage78(variant, out, c6r=False):
    import adapter_mzf_v2 as AD
    with guards.firewall():
        canon = AD.build(variant, c6r=c6r)
        man, complete, tr = run_prebenchmark(f'mozaffari_employees:{variant}' + (':C6R' if c6r else ''), canon, Path(out))
    dump(Path(out) / 'TABLES.json', canon['tables'])
    return man


def rerun(variant, c6r=False):
    with tempfile.TemporaryDirectory() as td:
        cmd = [sys.executable, str(HERE / 'run04_v2.py'), 'stage78', variant, '--out', str(Path(td) / 'pre')] + (['--c6r'] if c6r else [])
        subprocess.run(cmd, check=True, capture_output=True, cwd=HERE)
        return {n: sha(Path(td) / 'pre' / n) for n in DET}


def collect(pre):
    inputs = json.loads((pre / '00_input_hashes.json').read_text())
    return {'v3_code': code_hashes(), 'stage7_inputs_live': {k: sha(REPO / k) for k in sorted(inputs)},
            'stage7_8_outputs': {n: sha(pre / n) for n in DET}, 'scenario': sha(pre / '01_scenario.json'),
            'protocol': {k: sha(REPO / k) for k in PROTOCOL}, 'measurement_inputs': {k: sha(REPO / k) for k in HARNESS}}


def freeze(variant):
    pre = OUT / variant / 'prebenchmark'; fz = pre / 'FROZEN.sha256'
    if fz.exists():
        raise SystemExit(f'ABORT: {variant} already frozen')
    h = collect(pre)
    if h['stage7_inputs_live'] != json.loads((pre / '00_input_hashes.json').read_text()):
        raise SystemExit(f'ABORT: {variant} inputs changed since the run')
    det = rerun(variant)
    if det != h['stage7_8_outputs']:
        raise SystemExit(f'ABORT: {variant} Stage 7/8 not deterministic: ' + ', '.join(k for k in det if det[k] != h['stage7_8_outputs'][k]))
    rec = {**h, 'determinism_rerun_fresh_process': det, 'frozen_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
           'rule': 'any later difference => ABORT (verify() is called by every Step 06 entry point)'}
    with fz.open('x') as f:
        json.dump(rec, f, indent=2, sort_keys=True); f.write('\n')
    return rec


def verify(variant, rerun_check=False):
    pre = OUT / variant / 'prebenchmark'
    fr = json.loads((pre / 'FROZEN.sha256').read_text()); now = collect(pre)
    bad = [k for k in now if fr[k] != now[k]]
    if bad:
        raise SystemExit(f'ABORT: {variant} changed after freeze: {bad}')
    if rerun_check and rerun(variant) != fr['determinism_rerun_fresh_process']:
        raise SystemExit(f'ABORT: {variant} rerun differs')
    return True


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('variant', nargs='?'); ap.add_argument('--out'); ap.add_argument('--c6r', action='store_true')
    a = ap.parse_args()
    import adapter_mzf_v2 as AD
    if a.cmd == 'stage78':
        stage78(a.variant, a.out, a.c6r); return
    if a.cmd == 'verify':
        for v in AD.VARIANTS:
            print(v, 'verify', verify(v, rerun_check=True))
        return
    if a.cmd == 'all':
        for v in AD.VARIANTS:
            pre = OUT / v / 'prebenchmark'
            if pre.exists():
                raise SystemExit(f'ABORT: {pre} exists (never overwritten)')
            man = stage78(v, pre)
            print(v, 'complete', man['complete_deployments'], 'front', man['pareto_front_size'], 'HBench', man['hbench_ids'], flush=True)
        for v in AD.VARIANTS:
            freeze(v); print(v, 'frozen + verified', verify(v), flush=True)
        for v in AD.VARIANTS:                               # ablation: deterministic Stage 7/8 only, never frozen as primary
            pre = ABL / v / 'prebenchmark'
            if pre.exists():
                raise SystemExit(f'ABORT: {pre} exists')
            man = stage78(v, pre, c6r=True)
            det = rerun(v, c6r=True)
            same = det == {n: sha(pre / n) for n in DET}
            base = json.loads((OUT / v / 'prebenchmark/12_frozen_manifest.json').read_text())['hbench_ids']
            print(v, 'C6R: complete', man['complete_deployments'], 'HBench', man['hbench_ids'], 'deterministic', same, 'HBench changes:', man['hbench_ids'] != base, flush=True)


if __name__ == '__main__':
    main()
