"""Pre-C1 self-test of the snapshot -> tar -> nodetool import -> validate path, on machine C only.
Source: Step 10 Raw keyspace (c10b3a, read-only snapshot 'c12test'); target: v1tsbs_e12b3a_h_4c07db3d50ba (own Step 12
keyspace, dropped afterwards; C measures the Step 10 Raw keyspace). Result -> IMPORT_SELFTEST.json."""
import json, subprocess, sys, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common12 as K
import c1_preload_C as P


def main():
    global L
    L = 'H_4c07db3d50ba'; SRC = K.M.ks_name('c10b3a', L); ROOT = K.REPO / 'scales_benchmarks_data/step12_import_test'
    P.PRE = ROOT; P.IMP = K.HERE / 'logs/IMPORT_SELFTEST_IMPORTS.json'; P.panel = lambda *a, **k: None
    d = ROOT / L; d.mkdir(parents=True, exist_ok=True); (ROOT / 'claims').mkdir(exist_ok=True)
    KE = K.setup()['KE']
    sums = []
    for i, n in enumerate(KE.NAMES, 1):
        P.sh(['docker', 'exec', n, 'nodetool', 'snapshot', '-t', 'c12test', '--', SRC])
        t = d / f'{L}_hostC_n{i}.tar'
        with open(t, 'wb') as f:
            subprocess.run(['docker', 'exec', n, 'sh', '-c', f'cd /var/lib/cassandra/data && tar -c {SRC}/*/snapshots/c12test'], stdout=f, check=True)
        sums.append(f'{P.sha(t)}  {t.name}')
        P.sh(['docker', 'exec', n, 'nodetool', 'clearsnapshot', '-t', 'c12test', '--', SRC])
    (d / 'SHA256SUMS').write_text('\n'.join(sums) + '\n'); (d / 'DONE.READY').touch()
    imps = {'variants': {}}
    ok = P.do_import(L, imps)
    ks = K.M.ks_name('e12b3a', L)
    P.create_schema_drop_only(ks)
    for t in d.glob('*.tar'):
        t.unlink()
    res = {'utc': K.now(), 'ok': ok, 'source': SRC, 'target': ks, 'dropped_after': ks not in K.keyspaces(), 'record': imps['variants'][L]}
    K.jdump(K.HERE / 'IMPORT_SELFTEST.json', res)
    print('SELFTEST', ok, res['dropped_after'])


if __name__ == '__main__':
    main()
