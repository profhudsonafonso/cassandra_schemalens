"""Step 7A (read-only, offline): CQL request counts per TSBS (variant, instance) when the frozen instances are bound to
the S0-S3 host inventories, using the frozen planner (bind_read_requests) and V3 routes; fit of Step 5 latency per
request for a runtime estimate. No Cassandra access."""
import csv, collections, importlib, json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[4]
TS = R / 'tsbs/v2_protocolo_v1'
for p in (TS / 'frozen_design', TS / 'tsbs_v1', R / 'scales_benchmarks/tsdb/step04_single_node', R / 'methodology/protocolo_v1'):
    sys.path.insert(0, str(p))
F2 = importlib.import_module('freeze'); from tsbs_instances import bind_instances
from methodology.tsbs.stage5.runtime import bind_read_requests
from methodology.tsbs.stage9.instances import route_instance
_, plans, _ = F2.design_objects()
v3 = json.loads((R / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())
inst0 = json.loads((TS / 'data/query_instances.json').read_text())
step5 = R / 'scales_benchmarks/tsdb/step05_cluster/benchmark/tsbs/nested_run1/raw_latencies.csv'
raw = list(csv.DictReader(step5.open()))
# per-request cost at S0 (Step 5): mean latency / mean requests per (variant, instance)
agg = collections.defaultdict(list)
for r in raw:
    agg[(r['variant'], r['instance_id'])].append((float(r['latency_ms']), int(r['cql_requests'])))
lat0 = {k: sum(x for x, _ in v) / len(v) for k, v in agg.items()}; req0 = {k: v[0][1] for k, v in agg.items()}
out = []
for scale, hosts in (('S0', 40), ('S1', 400), ('S2', 4000), ('S3', 40000)):
    inv = [f'host_{i}' for i in range(hosts)]
    inst, _ = bind_instances(inst0, inv)
    for v in v3['variants']:
        base = v['kind'] == 'baseline' or v.get('replica_of') == 'B_tsbs_series_bigint'
        dep = {'deployment_id': v['deployment_id'], 'candidate_ids': v.get('candidates'), 'v3_routes': v.get('v3_routes')}
        for i in inst:
            if base:
                plan = plans[f"{i['query_id']}__ts0_metric_raw"]
            else:
                plan = plans[v['v3_routes'][i['instance_key']]]
            n = len(bind_read_requests(plan, **i['params']))
            k = (v['label'], i['instance_key']); l0 = lat0.get(k); r0 = req0.get(k)
            est = l0 * max(1.0, n / r0) if l0 and r0 else None   # linear in requests (lower bound when rows/request grow)
            out.append({'scale': scale, 'variant': v['label'], 'instance_key': i['instance_key'], 'cohort': i['cohort'],
                        'complete_host_roster': bool(i['params'].get('complete_host_roster')), 'requests': n,
                        'step5_s0_requests': r0, 'step5_s0_mean_ms': l0, 'est_ms_linear_in_requests': est})
with (Path(__file__).parent / 'TSBS_REQUEST_COUNTS.csv').open('w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
for s in ('S0', 'S1', 'S2', 'S3'):
    x = [r for r in out if r['scale'] == s]
    per_round = sum(r['est_ms_linear_in_requests'] or 0 for r in x) / 1000      # one round = every (variant, instance) once
    fr = [r for r in x if r['complete_host_roster']]
    print(s, 'requests/round', sum(r['requests'] for r in x), 'full-roster share', round(sum(r['requests'] for r in fr) / sum(r['requests'] for r in x), 3),
          'est s/round', round(per_round), 'max req one exec', max(r['requests'] for r in x))
