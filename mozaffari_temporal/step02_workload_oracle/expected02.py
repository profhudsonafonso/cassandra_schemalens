"""Step 02 - expected answers (digests) of every read of every SF1 sequence, replayed by the stateful oracle from a fresh state per run
(G8: every run starts from the same loaded state). -> ORACLE_EXPECTED_SF1.json (+ answer sizes). Other scales are replayed at load time.

    python expected02.py
"""
import json
from pathlib import Path

import oracle02 as O

HERE = Path(__file__).resolve().parent
seqs = json.loads((HERE / 'SEQUENCES.json').read_text())['sequences']['SF1']
out = {}
for w, runs in seqs.items():
    out[w] = []
    for seq in runs:
        o = O.Oracle('SF1')
        out[w].append([{'pos': i, 'op': x['op'], 'digest': O.digest(a), 'rows': len(a)} if a is not None else {'pos': i, 'op': x['op']}
                       for i, (x, a) in enumerate(o.replay(seq))])
    print(w, flush=True)
(HERE / 'ORACLE_EXPECTED_SF1.json').write_text(json.dumps({'scale': 'SF1', 'state_policy': 'fresh state per run', 'expected': out}) + '\n')
