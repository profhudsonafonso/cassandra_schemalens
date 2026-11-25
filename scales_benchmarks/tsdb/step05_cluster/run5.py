"""Step 5 runner: executes the Step 4 harnesses UNCHANGED on the RF3 cluster through cluster_env (in-memory adapter).

    python run5.py --benchmark iot|tpcx|tsbs --mode correctness|benchmark --out DIR

* iot  : step04 benchmark/run_iot.py (correctness = 229 x 6 live oracle comparisons; benchmark = frozen Step 4 protocol)
* tpcx : correctness = frozen V2 harness smoke mode (12 variants, oracle on every read + material audit of every physical
         table); benchmark = step04 benchmark/run_tpcx.py
* tsbs : step04 benchmark/run_tsbs.py on S0-NESTED; correctness = 1 repetition, 0 warm-ups, 1 round: the
         harness oracle pre-check of every (variant, instance) on live RF3 data + 1 oracle-checked round
A telemetry process runs during every execution; it raises an abort flag if the disk reserve is violated.
"""
from __future__ import annotations

import argparse
import importlib
import json
import subprocess
import sys
from pathlib import Path

STEP5 = Path(__file__).resolve().parent
REPO = STEP5.parents[2]
STEP4 = REPO / 'scales_benchmarks/tsdb/step04_single_node'
for p in (STEP5, STEP4, STEP4 / 'benchmark', REPO / 'methodology/protocolo_v1'):
    sys.path.insert(0, str(p))
import cluster_env as KE  # noqa: E402
import common_s4 as C4  # noqa: E402
import cassandra_env as E  # noqa: E402  (the module object every harness uses)

ABORT = STEP5 / 'manifests/ABORT_DISK.flag'
CLUSTER_NAME = 'sl_scales_tsdb_rf3_cluster'


class _NoStop:
    """Harness `finally: docker stop <container>` must never stop campaign nodes or Step 4 containers."""
    def __getattr__(self, k):
        return getattr(subprocess, k)

    def run(self, cmd, *a, **k):
        if isinstance(cmd, list) and cmd[:2] == ['docker', 'stop']:
            return subprocess.CompletedProcess(cmd, 0, '', '')
        return subprocess.run(cmd, *a, **k)


def start_telemetry(out):
    csvp = out.parent / f'{out.name}_telemetry.csv'; csvp.touch()
    p = subprocess.Popen([sys.executable, str(STEP5 / 'telemetry.py'), str(csvp), str(ABORT)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return p, csvp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--benchmark', required=True, choices=['iot', 'tpcx', 'tsbs'])
    ap.add_argument('--mode', required=True, choices=['correctness', 'benchmark'])
    ap.add_argument('--out', required=True, type=Path)
    a = ap.parse_args(); out = a.out.resolve()
    if out.exists():
        raise SystemExit(f'{out} exists; completed runs are never overwritten')
    out.parent.mkdir(parents=True, exist_ok=True)
    KE.patch_driver(out.parent / f'{out.name}_adapter_logs')
    KE.apply(E, C4, ABORT)
    tel, csvp = start_telemetry(out)
    try:
        if a.benchmark == 'iot':
            R = importlib.import_module('run_iot')
            R.CONTAINERS = {'correctness': (CLUSTER_NAME, 9042), 'benchmark': (CLUSTER_NAME, 9042)}
            R.PREFIX = {'correctness': 'sl_s5_iotc_', 'benchmark': 'sl_s5_iot_'}
            R.subprocess = _NoStop()
            (R.correctness if a.mode == 'correctness' else R.benchmark)(out)
        elif a.benchmark == 'tpcx':
            if a.mode == 'benchmark':
                T = importlib.import_module('run_tpcx'); T.subprocess = _NoStop(); T.run(out)
            else:
                v2 = REPO / 'tpcx_iot/v2_protocolo_v1'
                for p in (v2 / 'frozen_design', v2 / 'tpcx_v1'):
                    sys.path.insert(0, str(p))
                M = importlib.import_module('measure')
                C4.set_consistency()
                sys.argv = ['measure.py', '--out', str(out), '--smoke']
                M.main()
        else:
            S = importlib.import_module('run_tsbs'); S.subprocess = _NoStop()
            if a.mode == 'correctness':
                orig = S.C.read

                def read(p):
                    d = orig(p)
                    if str(p).endswith('PROTOCOL_FREEZE.json'):
                        d = json.loads(json.dumps(d)); d['tsbs_nested']['warmup'] = 0; d['tsbs_nested']['rounds'] = 1   # 0 rounds -> empty raw csv rejected by the harness (attempt 1)
                        d['tsbs_nested']['run_tag'] = 'c5c002'   # own keyspaces (c5c001 = attempt 1, kept); frozen tag stays free for 5D
                    return d
                S.C.read = read
                proto = E.protocol(); proto['repetitions']['repetitions'] = 1; E.protocol = lambda: proto
            S.run('nested', out)
    finally:
        Path(str(csvp) + '.stop').touch(); tel.wait(timeout=120)


if __name__ == '__main__':
    main()
