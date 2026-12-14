"""Import paths + the unchanged Step 5 cluster adapter, applied in memory exactly as run7.py does, EXCEPT that
cluster_ctl.verify() is never called (Step 7 incident: it rewrites Step 5 evidence files). Nothing is written outside the
step10_tpcx_S2_hostB folder."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ['PYTHONDONTWRITEBYTECODE'] = '1'; sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
STEPDIR = HERE.parents[1]                                  # .../step12_tpcx_S2_full_hostB (B) or step12_tpcx_S3_full_hostD (D)
REPO = STEPDIR.parents[2]
V2 = REPO / 'tpcx_iot/v2_protocolo_v1'
for p in (REPO / 'methodology/protocolo_v1', REPO / 'scales_benchmarks/tsdb/step04_single_node',
          REPO / 'scales_benchmarks/tsdb/step05_cluster', V2 / 'frozen_design', V2 / 'tpcx_v1', HERE):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

MACHINE_ID = os.environ.get('TPCXDL_MACHINE_ID', 'B')      # machine D runs the same files with TPCXDL_MACHINE_ID=D
STATIONS = {'S0': 2, 'S1': 20, 'S2': 200, 'S3': 500}      # run7.py STATIONS (frozen generator, <= 500 stations)
# TPCX-DL-1.1 (D2*, D13): the 6 viable deployments not measured in Step 10 + the R7 anchors H2 and baseline
VARIANTS = ['h_6745757bf865', 'h_aba788b8e7b7', 'h_977291c72920', 'h_6276d5b68197', 'h_b4bea9150d2e', 'h_a9983e2318a9',
            'h_3f1449e05468', 'b_tpcx_logical_raw']
ANCHORS = ['h_3f1449e05468', 'b_tpcx_logical_raw']
_DONE = {}


def setup(log_dir):
    if _DONE:
        return _DONE['mods']
    import cluster_env as KE                               # Step 5 adapter (unchanged file)
    import common_s4 as C4
    import cassandra_env as E
    KE.patch_driver(Path(log_dir))
    KE.apply(E, C4, str(STEPDIR / 'ABORT.flag'))
    E.start_container = lambda name, port, proto=None: KE.K.wait_healthy()   # never K.verify()
    import common_paths as CP
    import measure as M                                    # frozen tpcx_v1/measure.py (functions reused, file unchanged)
    _DONE['mods'] = (KE, C4, E, CP, M)
    return _DONE['mods']
