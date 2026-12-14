"""FASE C0: which Step 10 S3 keyspaces (tag c10b3a) still exist and pass content validation -> STEP10_KS_CHECK.json."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common12 as K  # noqa: E402

LABELS = {'H1': 'H_b232019d3428', 'H2': 'H_a3de37f3ff0e', 'H3': 'H_86ec1f5bf644', 'H4': 'H_b9a08f03123b', 'H5': 'H_4829284e27af',
          'Raw': 'H_4c07db3d50ba', 'B': 'B_tsbs_series_bigint', 'H1-AA': 'H_b232019d3428_aa'}
OUT = K.HERE / 'STEP10_KS_CHECK.json'

if __name__ == '__main__':
    import measure as M
    res = K.jload(OUT, {'tag': 'c10b3a', 'variants': {}})
    present = K.keyspaces()
    for alias, label in LABELS.items():
        ks = M.ks_name('c10b3a', label)
        if res['variants'].get(alias, {}).get('status') == 'PASS':
            continue
        if ks not in present:
            res['variants'][alias] = {'label': label, 'keyspace': ks, 'exists': False, 'status': 'MISSING'}
        else:
            ex = K.validate(ks, label)
            res['variants'][alias] = {'label': label, 'keyspace': ks, 'exists': True, 'status': ex['status'], 'validation': ex}
        K.jdump(OUT, res)
        print(alias, ks, res['variants'][alias]['status'], flush=True)
    res['finished_utc'] = K.now(); K.jdump(OUT, res)
