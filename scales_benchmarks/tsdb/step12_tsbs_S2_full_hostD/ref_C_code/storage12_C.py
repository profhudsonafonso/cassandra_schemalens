"""R10 storage objective (machine C, Step 12): live SSTable bytes of every universe keyspace, summed over the 3 replicas,
from `nodetool tablestats <ks>` on each node (same definition as Step 6/8: space used (live) summed over replicas).
Read-only; run after C1 (all 26 present) and before C2 -> STORAGE_S3.json.
Note: 8 keyspaces were loaded on C in Step 10, 2+ in Step 12, the rest were imported from B/D snapshots; compaction state
can differ by loader machine; the 2 % storage tolerance (Step 8) is the pre-declared materiality.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common12 as K  # noqa: E402

NODES = ['sl_scales_tsdb_rf3_n1', 'sl_scales_tsdb_rf3_n2', 'sl_scales_tsdb_rf3_n3']


def stats(node, ks):
    out = subprocess.run(['docker', 'exec', node, 'nodetool', 'tablestats', '--', ks], capture_output=True, text=True, timeout=600).stdout
    res = {}; cur = None
    for line in out.splitlines():
        m = re.match(r'\s+Table: (\S+)', line)
        if m:
            cur = m.group(1); res[cur] = {}
            continue
        if cur:
            for key, name in (('Space used (live)', 'live'), ('Space used (total)', 'total'), ('SSTable count', 'sstables'),
                              ('Compacted partition maximum bytes', 'max_partition')):
                m = re.match(rf'\s+{re.escape(key)}: (\d+)', line)
                if m:
                    res[cur][name] = int(m.group(1))
    return res


def main():
    pres = json.loads((K.HERE / 'PRESENT.json').read_text())
    fz = json.loads((K.T / 'step12_tsbs_S3_preload_bundle/PROTOCOL_TSBS_DL_1_1_FREEZE.json').read_text())
    out = {'protocol_version': fz['protocol_version'], 'machine_id': 'C', 'cohort_scope': 'natural+aligned',
           'deviation_ids': fz['s3']['deviation_ids'], 'source_campaign': 'step12', 'utc': K.now(),
           'definition': 'nodetool tablestats Space used (live), summed over tables and over the 3 replicas', 'variants': {}}
    for label, p in pres['variants'].items():
        per = {n: stats(n, p['keyspace']) for n in NODES}
        live = sum(t.get('live', 0) for n in per.values() for t in n.values())
        total = sum(t.get('total', 0) for n in per.values() for t in n.values())
        out['variants'][label] = {'alias': p['alias'], 'keyspace': p['keyspace'], 'source': p['source'], 'live_bytes': live,
                                  'total_bytes': total, 'per_node': per}
        print(p['alias'], p['keyspace'], live, flush=True)
    K.jdump(K.HERE / 'STORAGE_S3.json', out)


if __name__ == '__main__':
    main()
