"""Step 9 planning - V20/V60 reassessment from the Step 6 capacity measurements (paper analysis; nothing is created).

    python v2060_9.py -> STEP09_V20_V60_OPTIONS.csv (+ numbers used in STEP09_V20_V60_REASSESSMENT.md)
Options: A reference-deployment occupancy; B largest-deployment occupancy; C genuine capacity-limited volumes (quota volumes on this
host, independent hosts); D controlled filesystem occupancy with external allocated files (frozen S3 data + filler); E alternative
feasible thresholds. Fit check ("all frozen configurations fit"): the Step 7 protocols keep the WHOLE comparison universe resident
(TSBS: all 25 keyspaces loaded before measuring; IoT: 4 keyspaces; TPCx: one keyspace per window, never dropped during the run, so
5 reps x 12 windows), hence
    need_node = universe_node + compaction_headroom x largest_node + commitlog_node + outputs (2% of universe)
must fit the per-node volume minus its reserve (shared SSD: 3 x need_node + reserve <= free space). Step 6 checked only the largest
deployment; the co-resident universe is the stricter, protocol-faithful condition.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TS = HERE.parents[1]
S6 = TS / 'step06_storage_calibration'
sys.path.insert(0, str(S6)); sys.path.insert(0, str(S6 / 'analysis'))
_s = importlib.util.spec_from_file_location('capacity6', S6 / 'analysis/capacity6.py'); K = importlib.util.module_from_spec(_s); _s.loader.exec_module(K)
GB = 1e9
TPCX_WINDOWS = 60                      # 5 reps x 12 variants, keyspaces kept until the end of the run (measure.py never DROPs)


def main():
    bs = K.basis(); d = K.C.disk_state(); fs, free, reserve = d['total_bytes'], d['free_bytes'], d['reserve_bytes']
    H, CL = K.HEADROOM, K.CL_NODE
    rows = []

    def need(b, units):
        x = bs[b]; uni = x['universe_bpu_node'] * units * (TPCX_WINDOWS / 12 if b == 'tpcx' else 1)
        big = x['largest_bpu_node'] * units
        return uni, big, uni + H * big + CL + 0.02 * uni

    def add(b, opt, infra, cap_node, occ, units, shared, vol_reserve, note):
        uni, big, nd = need(b, units); ents = units / K.UNIT_PER_ENTITY[b]
        avail = (free - reserve) / 3 if shared else cap_node - vol_reserve
        status = []
        if ents > K.MAX_ENTITIES[b][0]:
            status.append(K.MAX_ENTITIES[b][1].split(' ')[0])
        if nd > avail:
            status.append('INFEASIBLE_UNIVERSE_DOES_NOT_FIT')
        rows.append({'benchmark': b, 'option': opt, 'infrastructure': infra, 'capacity_per_node_gb': round(cap_node / GB, 1), 'target_occupancy': occ,
                     'occupancy_definition': {'A': 'reference keyspace bytes / node capacity', 'B': 'largest deployment bytes / node capacity',
                                              'C': 'reference keyspace bytes / genuinely limited volume', 'D': '(frozen S3 universe + external filler) / filesystem',
                                              'E': 'maximum reference occupancy reachable'}[opt[0]],
                     'entities_required': round(ents), 'entity': K.ENTITY[b], 'within_generator_or_contract': ents <= K.MAX_ENTITIES[b][0],
                     'universe_per_node_gb': round(uni / GB, 2), 'largest_per_node_gb': round(big / GB, 2), 'need_per_node_gb': round(nd / GB, 2),
                     'available_per_node_gb': round(avail / GB, 1), 'all_frozen_configurations_fit': nd <= avail,
                     'status': 'FEASIBLE' if not status else '+'.join(status), 'real_data_growth': opt[0] in 'ABC', 'label': 'EXTRAPOLATION_FROM_MEASURED_S3', 'note': note})

    for b, x in bs.items():
        for occ in (0.2, 0.6):
            # A: reference occupancy on the shared SSD (each node's volume is the whole filesystem)
            add(b, 'A_reference_occupancy', 'shared SSD (this host)', fs, occ, occ * fs / x['ref_bpu_node'], True, 0, 'Step 6 definition')
            # B: largest-deployment occupancy on the shared SSD
            add(b, 'B_largest_deployment_occupancy', 'shared SSD (this host)', fs, occ, occ * fs / x['largest_bpu_node'], True, 0,
                'denominator defined by the largest member of the frozen universe')
            # C: genuinely capacity-limited volumes: quota volumes on this host (paper) and independent hosts (hypothetical)
            q = (free - reserve) / 3
            add(b, 'C_quota_volume', f'3 quota volumes of {q / GB:.0f} GB (paper)', q, occ, occ * q / x['ref_bpu_node'], False, 0.1 * q, 'volumes must fit the shared free space')
            for cap in (250e9, 1000e9):
                add(b, 'C_independent_hosts', f'independent {cap / GB:.0f} GB per node (hypothetical)', cap, occ, occ * cap / x['ref_bpu_node'], False, 0.2 * cap,
                    'no such hosts exist')
            # D: frozen S3 data (measured universe) + external filler to reach the occupancy of the shared filesystem
            units = x['logical_units']; uni, big, nd = need(b, units)
            filler = occ * fs - (fs - free) - 3 * uni                  # already-used space counts toward the filesystem occupancy
            free_after = fs * (1 - occ)
            ok = 3 * (nd - uni) + reserve <= free_after                # headroom + commitlog + outputs must stay free; universe already counted
            rows.append({'benchmark': b, 'option': 'D_filesystem_occupancy_with_filler', 'infrastructure': 'shared SSD (this host), paper only', 'capacity_per_node_gb': round(fs / GB, 1),
                         'target_occupancy': occ, 'occupancy_definition': '(frozen S3 universe + external filler) / filesystem', 'entities_required': round(units / K.UNIT_PER_ENTITY[b]),
                         'entity': K.ENTITY[b], 'within_generator_or_contract': True, 'universe_per_node_gb': round(uni / GB, 2), 'largest_per_node_gb': round(big / GB, 2),
                         'need_per_node_gb': round(nd / GB, 2), 'available_per_node_gb': round((free_after - reserve) / 3 / GB, 1), 'all_frozen_configurations_fit': ok,
                         'status': ('FEASIBLE' if ok else 'INFEASIBLE_HEADROOM') + ('_ALREADY_EXCEEDED_BY_EXISTING_FILES' if filler < 0 else ''),
                         'real_data_growth': False, 'label': 'MEASURED_S3_DATA + PAPER_FILLER',
                         'note': f'filler needed {max(0, filler) / GB:.0f} GB; current filesystem occupancy {(fs - free) / fs:.1%} from unrelated files; '
                                 'free-space pressure only, data volume unchanged'})
        # E: maximum reference occupancy reachable with the contract-limited data (S3 = maximum) and the universe fitting
        units_max = K.MAX_ENTITIES[b][0] * K.UNIT_PER_ENTITY[b]
        uni, big, nd = need(b, units_max)
        for infra, cap, shared, vres in (('shared SSD (this host)', fs, True, 0), ('volume sized to fit the universe + 10% reserve', nd / 0.9, False, 0.1 * nd / 0.9)):
            occ = x['ref_bpu_node'] * units_max / cap
            rows.append({'benchmark': b, 'option': 'E_max_reachable_reference_occupancy', 'infrastructure': infra, 'capacity_per_node_gb': round(cap / GB, 2),
                         'target_occupancy': round(occ, 5), 'occupancy_definition': 'maximum reference occupancy reachable', 'entities_required': K.MAX_ENTITIES[b][0],
                         'entity': K.ENTITY[b], 'within_generator_or_contract': True, 'universe_per_node_gb': round(uni / GB, 2), 'largest_per_node_gb': round(big / GB, 2),
                         'need_per_node_gb': round(nd / GB, 2), 'available_per_node_gb': round(((free - reserve) / 3 if shared else cap - vres) / GB, 2),
                         'all_frozen_configurations_fit': True, 'status': 'FEASIBLE', 'real_data_growth': False, 'label': 'MEASURED_S3',
                         'note': 'smallest volume that still holds the co-resident universe with STCS headroom and commitlog: occupancy is bounded by '
                                 'reference/universe, not by the disk'})
    with (HERE / 'STEP09_V20_V60_OPTIONS.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (HERE / 'v2060_basis.json').write_text(json.dumps({'disk': {k: d[k] for k in ('total_bytes', 'free_bytes', 'reserve_bytes')}, 'headroom': H, 'commitlog_node': CL,
                                                       'basis': bs}, indent=1, default=str) + '\n')
    for r in rows:
        print(r['benchmark'], r['option'][:30].ljust(30), r['infrastructure'][:38].ljust(38), r['target_occupancy'], r['entities_required'], r['need_per_node_gb'],
              r['available_per_node_gb'], r['status'])


if __name__ == '__main__':
    main()
