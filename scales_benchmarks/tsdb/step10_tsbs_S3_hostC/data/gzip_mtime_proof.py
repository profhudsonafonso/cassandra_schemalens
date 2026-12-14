"""Proof that every C dataset file equals machine A's byte for byte except the 4-byte gzip MTIME header field
(Python gzip.open stamps the wall clock; `gzip -n` in the generator does not). For each file, search A's MTIME in a
window derived from A's manifests and record the value that reproduces A's SHA-256."""
import hashlib, struct, json, datetime as dt, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; REPO = HERE.parents[3]
m = json.loads((REPO / 'scales_benchmarks/tsdb/step04_single_node/recovery/TSBS_MASTER_MANIFEST.json').read_text())
U = lambda s: int(dt.datetime.fromisoformat(s).timestamp())
W = {('S0-N','raw'):(U('2026-11-24T18:00:00+00:00'),7200), ('S0-N','double'):(U('2026-11-24T18:00:00+00:00'),7200),
     ('S1-N','raw'):(U('2026-11-24T18:00:00+00:00'),7200), ('S1-N','double'):(U('2026-11-24T18:00:00+00:00'),7200),
     ('S2-N','raw'):(U('2026-11-24T18:23:00+00:00'),600), ('S2-N','double'):(U('2026-11-24T18:25:30+00:00'),900),
     ('S3-N','double'):(U('2026-11-24T15:47:00+00:00'),640)}
res = {}
for (sid, kind), (t0, span) in W.items():
    s = m['subsets'][sid]; p = REPO / s[kind + '_path']; target = s[kind + '_sha256']
    b = bytearray(p.read_bytes()); mine = struct.unpack('<I', b[4:8])[0]; found = None
    for t in range(t0, t0 + span):
        b[4:8] = struct.pack('<I', t)
        if hashlib.sha256(b).hexdigest() == target: found = t; break
    res[f'{sid}/{kind}'] = {'file': s[kind + '_path'], 'A_sha256': target, 'C_mtime': mine, 'A_mtime_found': found,
                            'A_mtime_utc': found and dt.datetime.fromtimestamp(found, dt.timezone.utc).isoformat(),
                            'byte_identical_except_mtime': found is not None}
    print(sid, kind, found is not None, flush=True)
res['ALL_BYTE_IDENTICAL_EXCEPT_GZIP_MTIME'] = all(v['byte_identical_except_mtime'] for v in res.values() if isinstance(v, dict))
res['note'] = 'S3-N raw (generator output, gzip -n) is byte-identical to A without any adjustment.'
(HERE / 'GZIP_MTIME_PROOF_C.json').write_text(json.dumps(res, indent=2) + '\n'); print('ALL', res['ALL_BYTE_IDENTICAL_EXCEPT_GZIP_MTIME'])
