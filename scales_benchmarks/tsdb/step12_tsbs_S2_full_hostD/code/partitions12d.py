"""Step 12-E (D): max compacted partition bytes per variant (S2), nodetool tablestats on n1 (RF3: every node holds the full
replica), read-only -> PARTITIONS_S2.json. Separate from STORAGE_S2.json (which the analysis hashed)."""
import json, re, subprocess
from pathlib import Path
from datetime import datetime, timezone
S12 = Path(__file__).resolve().parent.parent
lt = json.loads((S12 / 'LOAD_TIMES.json').read_text())['variants']
out = {'machine_id': 'D', 'scale': 'S2', 'protocol_version': 'TSBS-DL-1.2', 'utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
       'definition': 'max over tables and over the 3 nodes of nodetool tablestats "Compacted partition maximum bytes"', 'variants': {}}
for l, v in lt.items():
    mx = 0
    for n in ('sl_scales_tsdb_rf3_n1', 'sl_scales_tsdb_rf3_n2', 'sl_scales_tsdb_rf3_n3'):
        s = subprocess.run(['docker', 'exec', n, 'nodetool', 'tablestats', '--', v['keyspace']], capture_output=True, text=True, timeout=600).stdout
        mx = max([mx] + [int(x) for x in re.findall(r'Compacted partition maximum bytes: (\d+)', s)])
    out['variants'][l] = {'alias': v['alias'], 'max_partition_bytes': mx}
(S12 / 'PARTITIONS_S2.json').write_text(json.dumps(out, indent=1) + '\n')
print({v['alias']: v['max_partition_bytes'] for v in out['variants'].values()})
