"""Machine C - regenerate TSBS S3 master with the Step 3 generator (same commit, seed, flags, pinned golang image)
and the Step 4A nested extraction (byte-for-byte selection host_id < N), then verify every hash against the
capsule manifests (07_tsbs_generation_manifest.json, TSBS_MASTER_MANIFEST.json). Writes only under
scales_benchmarks_data/ (git-ignored) and step10_tsbs_S3_hostC/data/.
    python gen_tsbs_C.py master | extract | verify
"""
import gzip, json, subprocess, sys, time, importlib.util
from datetime import datetime, timezone
from pathlib import Path
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
CAP = Path('/home/hudson/Documents/schemalens/capsule/schemalens_env_capsule')
sys.path.insert(0, str(REPO / 'scales_benchmarks/tsdb/step03_datasets'))
import lib_step03 as L
spec = importlib.util.spec_from_file_location('rec', REPO / 'scales_benchmarks/tsdb/step04_single_node/recovery/tsbs_recovery.py')
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
M3 = json.loads((CAP / 'methodology/step03/07_tsbs_generation_manifest.json').read_text())['scales']['S3']
MM = json.loads((REPO / 'scales_benchmarks/tsdb/step04_single_node/recovery/TSBS_MASTER_MANIFEST.json').read_text())
FP = json.loads((CAP / 'ENV_FINGERPRINT_A.json').read_text())
GOLANG = FP['generators']['golang_image_repo_digests'][0]
COMMIT = '8323e59c74027b108f4ad5ec5d3e498b0101a02e'
LOG = HERE / 'GENERATION_LOG_C.json'
def now(): return datetime.now(timezone.utc).isoformat()
def log(k, v):
    d = json.loads(LOG.read_text()) if LOG.exists() else {}; d[k] = v; LOG.write_text(json.dumps(d, indent=2, sort_keys=True) + '\n')

def master():
    ds = R.MASTER_DIR
    if R.MASTER_RAW.exists(): raise SystemExit('master exists; refusing to overwrite')
    ds.mkdir(parents=True, exist_ok=True)
    gen_cmd = M3['command']
    cmd = (f"set -e; for i in 1 2 3 4 5 6; do go install github.com/timescale/tsbs/cmd/tsbs_generate_data@{COMMIT} && break; sleep 15; done; "
           f"{gen_cmd} | gzip -n > /out/tsbs_cpu_only_cassandra.txt.gz; "
           f"go version -m $(go env GOPATH)/bin/tsbs_generate_data > /out/tsbs_build_info.txt; gzip --version | head -1 > /out/gzip_version.txt; chown $(stat -c %u:%g /out) /out/*")
    t0 = time.time(); st = now()
    r = subprocess.run(['docker', 'run', '--rm', '--cpuset-cpus', '16-23', '-v', f'{ds}:/out', GOLANG, 'bash', '-c', cmd], capture_output=True, text=True)
    (HERE / 'generation_S3.log').write_text(r.stdout[-20000:] + r.stderr[-20000:])
    if r.returncode != 0: raise SystemExit('generator failed: ' + r.stderr[-800:])
    for f in ('tsbs_build_info.txt', 'gzip_version.txt'): (ds / f).rename(HERE / f)
    gen_s = round(time.time() - t0, 1)
    n = L.tsbs_adapt(R.MASTER_RAW, R.MASTER_DOUBLE)
    h, nf, size = L.write_manifest(ds)
    log('S3_master', {'started_at': st, 'finished_at': now(), 'generator_seconds': gen_s, 'total_seconds': round(time.time() - t0, 1),
                      'golang_image': GOLANG, 'command': gen_cmd, 'adapted_lines': n, 'dataset_manifest_sha256': h, 'file_count': nf, 'raw_bytes': size})
    print('MASTER', h, n, size)

def extract():
    outs = {}
    for sid, n in R.SCALES.items():
        if sid == 'S3-N': continue
        raw, _ = R.paths(sid)
        if raw.exists(): raise SystemExit(f'{raw} exists; refusing')
        raw.parent.mkdir(parents=True, exist_ok=True); outs[sid] = (n, gzip.open(raw, 'wt', compresslevel=6))
    t0 = time.time(); lines = 0
    with gzip.open(R.MASTER_RAW, 'rt') as src:          # identical loop to tsbs_recovery.extract()
        for line in src:
            h = R.host_id(line); lines += 1
            for n, f in outs.values():
                if h < n: f.write(line)
    for _, f in outs.values(): f.close()
    adapted = {sid: L.tsbs_adapt(*R.paths(sid)) for sid in outs}
    log('nested_extract', {'finished_at': now(), 'seconds': round(time.time() - t0, 1), 'master_lines': lines, 'adapted': adapted})
    print('EXTRACTED', lines, adapted)

def verify():
    res = {'created_utc': now(), 'checks': []}
    def chk(name, exp, got):
        res['checks'].append({'item': name, 'expected_A': exp, 'got_C': got, 'match': exp == got})
    g = json.loads(LOG.read_text())
    chk('S3 dataset_manifest_sha256 (07_tsbs_generation_manifest)', M3['dataset_manifest_sha256'], g['S3_master']['dataset_manifest_sha256'])
    chk('S3 adapted_lines', M3['adapted_lines'], g['S3_master']['adapted_lines'])
    chk('S3 raw_bytes', M3['raw_bytes'], g['S3_master']['raw_bytes'])
    chk('S3 master raw sha256', MM['master_dataset_sha256'], L.sha_file(R.MASTER_RAW))
    chk('S3 master double sha256', MM['master_double_sha256'], L.sha_file(R.MASTER_DOUBLE))
    for sid, s in MM['subsets'].items():
        raw, dbl = R.paths(sid)
        if raw.exists():
            chk(f'{sid} raw sha256', s['raw_sha256'], L.sha_file(raw)); chk(f'{sid} double sha256', s['double_sha256'], L.sha_file(dbl))
    res['ALL_MATCH'] = all(c['match'] for c in res['checks'])
    (HERE / 'DATASET_HASH_VERIFICATION_C.json').write_text(json.dumps(res, indent=2) + '\n')
    for c in res['checks']: print(('OK  ' if c['match'] else 'FAIL'), c['item'])
    print('ALL_MATCH', res['ALL_MATCH'])

if __name__ == '__main__':
    {'master': master, 'extract': extract, 'verify': verify}[sys.argv[1]]()
