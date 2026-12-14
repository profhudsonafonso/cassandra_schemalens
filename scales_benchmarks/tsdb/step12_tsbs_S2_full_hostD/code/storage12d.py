"""R10 storage objective (machine D, Step 12-E, S2): live SSTable bytes of every universe keyspace (tag e12d02), summed over
tables and over the 3 replicas, from `nodetool tablestats <ks>` on each node (same definition as Step 6/8 and machine C,
storage12_C.py). Read-only; run after the S2 campaign -> STORAGE_S2.json."""
import json, re, subprocess
from datetime import datetime, timezone
from pathlib import Path
S12 = Path(__file__).resolve().parent.parent
NODES = ['sl_scales_tsdb_rf3_n1', 'sl_scales_tsdb_rf3_n2', 'sl_scales_tsdb_rf3_n3']

def stats(node, ks):
    out = subprocess.run(['docker', 'exec', node, 'nodetool', 'tablestats', '--', ks], capture_output=True, text=True, timeout=600).stdout
    res = {}; cur = None
    for line in out.splitlines():
        m = re.match(r'\s+Table: (\S+)', line)
        if m:
            cur = m.group(1); res[cur] = {}; continue
        if cur:
            for key, name in (('Space used (live)', 'live'), ('Space used (total)', 'total'), ('SSTable count', 'sstables')):
                m = re.match(rf'\s+{re.escape(key)}: (\d+)', line)
                if m:
                    res[cur][name] = int(m.group(1))
    return res

fz = json.loads((S12 / 'PROTOCOL_TSBS_DL_1_2_FREEZE.json').read_text())
lt = json.loads((S12 / 'LOAD_TIMES.json').read_text())
out = {'protocol_version': fz['protocol_version'], 'machine_id': 'D', 'cohort_scope': 'natural+aligned', 'deviation_ids': fz['deviation_ids']['S2_D'],
       'source_campaign': 'step12', 'scale': 'S2', 'utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
       'definition': 'nodetool tablestats Space used (live), summed over tables and over the 3 replicas', 'variants': {}}
for label, v in lt['variants'].items():
    per = {n: stats(n, v['keyspace']) for n in NODES}
    assert all(per[n] for n in NODES), (label, 'empty tablestats')
    out['variants'][label] = {'alias': v['alias'], 'keyspace': v['keyspace'], 'source': 'loaded on D (Step 12-E)',
                              'live_bytes': sum(t.get('live', 0) for n in per.values() for t in n.values()),
                              'total_bytes': sum(t.get('total', 0) for n in per.values() for t in n.values()), 'per_node': per}
    print(v['alias'], v['keyspace'], out['variants'][label]['live_bytes'], flush=True)
(S12 / 'STORAGE_S2.json').write_text(json.dumps(out, indent=1) + '\n')
