"""Realistic TSBS S2/S3 runtime for candidate schedules (5 reps, 2 warm-ups, k measured rounds), from MEASURED S1 timing:
per-round time split into full-roster vs fixed-subset classes (S1 raw trace), growth per x10 hosts = measured S0->S1 class growth
(full-roster ~10.2x, subset ~1.06x); plus measured restarts, Step 6 measured load times, a correctness pass (pre-check of all
96 keys x 26 variants + 1 round) and oracle construction. ESTIMATES, not measurements."""
import csv, json, statistics as st
from pathlib import Path
HERE = Path(__file__).resolve().parent; S7 = HERE.parents[1] / 'step07_performance'; S6 = HERE.parents[1] / 'step06_storage_calibration'
raw = list(csv.DictReader((S7 / 'benchmark/tsbs/S1-N/run1/raw_latencies.csv').open()))
roster = {i['instance_key']: bool(i['params'].get('complete_host_roster')) for i in json.loads((S7 / 'benchmark/tsbs/S1-N/run1_BOUND_INSTANCES.json').read_text())}
man = json.loads((S7 / 'benchmark/tsbs/S1-N/run1/manifest.json').read_text())
valid = [r for r in man['repetitions'] if r['isolation_guard']['passed']]
win = st.mean(r['window_seconds'] for r in valid); per_round_s1 = win / 14          # 2 warm-up + 12 measured rounds per window
tot = sum(float(r['latency_ms']) for r in raw); full = sum(float(r['latency_ms']) for r in raw if roster[r['instance_id']])
share_full = full / tot
g = {r['complete_host_roster']: [] for r in csv.DictReader((S7 / 'analysis/TSBS_ROSTER_GROWTH.csv').open())}
for r in csv.DictReader((S7 / 'analysis/TSBS_ROSTER_GROWTH.csv').open()):
    g[r['complete_host_roster']].append(float(r['ratio_S1_over_S0']))
gf, gs = st.median(g['True']), st.median(g['False'])
load = {r['scale']: float(r['estimated_load_hours_universe']) * 26 / 25 for r in csv.DictReader((S6 / 'analysis/STEP7_REQUIREMENTS.csv').open()) if r['benchmark'] == 'tsbs'}
rows = []
for s, steps in (('S1', 0), ('S2', 1), ('S3', 2)):
    pr = per_round_s1 * (share_full * gf ** steps + (1 - share_full) * gs ** steps)
    for k in (3, 6, 9, 12):
        meas = 5 * (2 + k) * pr; restarts = 5 * 95; corr = 4 * pr + 0.5 * 3600 * (10 ** steps) / 10   # pre-check ~3 rounds + 1 round; oracle build
        total = meas + restarts + corr + load[s] * 3600 * 2                                       # benchmark + correctness keyspaces loaded
        rows.append({'scale': s + '-N', 'k_measured_rounds': k, 'est_seconds_per_round': round(pr), 'est_measurement_h': round(meas / 3600, 1),
                     'est_correctness_h': round(corr / 3600, 1), 'est_loading_h': round(load[s] * 2, 1), 'est_total_h': round(total / 3600, 1),
                     'oracle_note': 'in-memory Oracle feasible at S2 (864k observations); S3 (8.64M) needs a bounded per-shard oracle (not implemented)' if s != 'S1' else 'measured scale',
                     'label': 'MEASURED_BASIS' if s == 'S1' and k == 12 else 'ESTIMATE'})
with (HERE / 'TSBS_REDUCED_RUNTIME_ESTIMATE.csv').open('w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print('per_round_s1', round(per_round_s1), 'share_full', round(share_full, 3), 'growth', round(gf, 2), round(gs, 2))
for r in rows: print(r['scale'], r['k_measured_rounds'], r['est_seconds_per_round'], r['est_total_h'])
