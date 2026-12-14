"""Build the TSBS S3 preload bundle (Step 12, FASE A0.2, machine A).

    python bundle12.py prepare   # bundle_src/: ddl/ (frozen DDL per variant), reference/ (Step 6 S3 digests, A shard manifest,
                                 #   repo file hashes), step10 executor code copy  (read-only on the cluster: DESCRIBE KEYSPACE)
    python bundle12.py build     # tsbs_S3_preload_bundle_<date>.tar (freeze + code + ddl + reference + S3 dataset) + SHA256SUMS

Tar layout (extract at <repo>/):
  scales_benchmarks/tsdb/step12_tsbs_S3_preload_bundle/{PROTOCOL_TSBS_DL_1_1_FREEZE.json, code/, ddl/, reference/, step10_code/, SHA256SUMS, README.md}
  scales_benchmarks_data/tsbs/S3/dataset/{tsbs_cpu_only_cassandra_double.txt.gz, MANIFEST.sha256}
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
S12 = HERE.parent
TS = S12.parent
sys.path.insert(0, str(HERE))
import run12 as RW  # noqa: E402

L = RW.L
REPO = L.REPO
SRC = S12 / 'bundle_src'
DDL_SOURCE_TAG = 'a7b12b'          # Step 7 S1 benchmark keyspaces (all 26 variants, created by the frozen loader/schema code)
DEPS = ['scales_benchmarks/tsdb/step04_single_node', 'scales_benchmarks/tsdb/step05_cluster', 'scales_benchmarks/tsdb/step06_storage_calibration',
        'scales_benchmarks/tsdb/step07_performance', 'tsbs/v2_protocolo_v1', 'tsbs/v3_unified/PREREGISTRATION_V3.json', 'methodology']


def prepare():
    import measure as M  # noqa: F401  (available through run10 imports)
    (SRC / 'ddl').mkdir(parents=True, exist_ok=True); (SRC / 'reference').mkdir(parents=True, exist_ok=True)
    ddl_man = {}
    for l in RW.UNIVERSE:
        ks = RW.R.M.ks_name(DDL_SOURCE_TAG, l)
        out = subprocess.run(['docker', 'exec', 'sl_scales_tsdb_rf3_n1', 'cqlsh', '-e', f'DESCRIBE KEYSPACE {ks}'], capture_output=True, text=True, timeout=120)
        if out.returncode or 'CREATE KEYSPACE' not in out.stdout:
            raise SystemExit(f'DESCRIBE failed for {ks}: {out.stderr[:300]}')
        txt = re.sub(rf'\b{ks}\b', '__KEYSPACE__', out.stdout.strip()) + '\n'
        (SRC / 'ddl' / f'{l}.cql').write_text(txt)
        ddl_man[l] = {'source_keyspace': ks, 'tables': re.findall(r'CREATE TABLE __KEYSPACE__\.(\w+)', txt), 'sha256': L.sha(SRC / 'ddl' / f'{l}.cql')}
    ref = {'source': 'scales_benchmarks/tsdb/step06_storage_calibration/calibration/tsbs/S3/<label>/RESULT.json (loads.load), machine A',
           'note': 'H_b232019d3428_aa uses the H_b232019d3428 reference (same design)', 'variants': {}}
    for l in RW.UNIVERSE:
        if l.endswith('_aa'):
            continue
        r = json.loads((TS / f'step06_storage_calibration/calibration/tsbs/S3/{l}/RESULT.json').read_text())
        ld = r['loads']['load']
        ref['variants'][l] = {k: ld[k] for k in ('writes_per_table', 'digest_per_table', 'columns_per_table')}
        ref['variants'][l]['step6_status'] = r['status']; ref['variants'][l]['step6_load_seconds'] = ld.get('seconds')
    for l, d in ddl_man.items():
        assert sorted(d['tables']) == sorted(ref['variants'][l.replace('_aa', '')]['writes_per_table']), f'DDL tables != reference tables for {l}'
    L.jdump(SRC / 'reference/STEP6_S3_REFERENCE.json', ref)
    shutil.copy2(TS / 'step06_storage_calibration/manifests/TSBS_SHARDS.json', SRC / 'reference/TSBS_SHARDS_A.json')
    L.jdump(SRC / 'reference/DDL_MANIFEST.json', ddl_man)
    tracked = subprocess.run(['git', '-C', str(REPO), 'ls-files', *DEPS], capture_output=True, text=True, check=True).stdout.split()
    dirty = set(subprocess.run(['git', '-C', str(REPO), 'diff', '--name-only', 'HEAD'], capture_output=True, text=True, check=True).stdout.split())
    files = {f: L.sha(REPO / f) for f in tracked if f.endswith(('.py', '.json')) and f not in dirty and (REPO / f).is_file()
             and '/benchmark/' not in f and '/calibration/' not in f and '/analysis/' not in f}
    head = subprocess.run(['git', '-C', str(REPO), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
    L.jdump(SRC / 'reference/REPO_FILES_SHA256.json', files)
    L.jdump(SRC / 'reference/REPO_COMMIT.json', {'commit': head, 'files': len(files), 'scope': DEPS})
    if (SRC / 'step10_code').exists():
        shutil.rmtree(SRC / 'step10_code')
    shutil.copytree(TS / 'step10_tsbs_deadline/code', SRC / 'step10_code', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    print('PREPARED ddl', len(ddl_man), 'reference', len(ref['variants']), 'repo files', len(files), 'commit', head)


def build():
    fz = S12 / 'PROTOCOL_TSBS_DL_1_1_FREEZE.json'
    if not fz.exists():
        raise SystemExit('freeze first')
    date = time.strftime('%Y%m%d')
    out = S12 / 'outbox' / f'tsbs_S3_preload_bundle_{date}.tar'; out.parent.mkdir(exist_ok=True)
    if out.exists():
        raise SystemExit(f'{out} exists')
    stage = S12 / 'outbox' / 'stage' / 'scales_benchmarks/tsdb/step12_tsbs_S3_preload_bundle'
    if stage.parent.parent.parent.exists():
        shutil.rmtree(stage.parent.parent.parent)
    stage.mkdir(parents=True)
    shutil.copy2(fz, stage / fz.name); shutil.copy2(str(fz) + '.sha256', stage / (fz.name + '.sha256'))
    for d in ('code', 'ddl', 'reference', 'step10_code'):
        shutil.copytree(SRC / d, stage / d, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    (stage / 'README.md').write_text(README)
    sums = []
    for p in sorted(stage.rglob('*')):
        if p.is_file():
            sums.append(f'{L.sha(p)}  {p.relative_to(stage)}')
    (stage / 'SHA256SUMS').write_text('\n'.join(sums) + '\n')
    ds = REPO / 'scales_benchmarks_data/tsbs/S3/dataset'
    with tarfile.open(out, 'w') as t:
        t.add(stage, arcname='scales_benchmarks/tsdb/step12_tsbs_S3_preload_bundle')
        for f in ('tsbs_cpu_only_cassandra_double.txt.gz', 'MANIFEST.sha256'):
            t.add(ds / f, arcname=f'scales_benchmarks_data/tsbs/S3/dataset/{f}')
    shutil.rmtree(S12 / 'outbox' / 'stage')
    (out.parent / (out.name + '.sha256')).write_text(f'{L.sha(out)}  {out.name}\n')
    print('BUNDLE', out, L.sha(out))


README = """# Pacote de pré-carga TSBS S3 (Step 12, TSBS-DL-1.1) — gerado na máquina A

Extraia na raiz do repositório `cassandra_schemalens` (o tar contém `scales_benchmarks/...` e `scales_benchmarks_data/...`):

    tar -xf tsbs_S3_preload_bundle_<data>.tar -C <repo>
    cd <repo>/scales_benchmarks/tsdb/step12_tsbs_S3_preload_bundle && sha256sum -c SHA256SUMS
    sha256sum -c <repo>/scales_benchmarks_data/tsbs/S3/dataset/MANIFEST.sha256   (rodar dentro da pasta dataset)

Uso (machine = B, C ou D; a saída fica em `scales_benchmarks/tsdb/step12_tsbs_S3_preload_host<machine>/`):

    python code/preload12.py check                     # arquivos congelados do repositório == hashes do pacote; dataset
    python code/preload12.py shards --machine B        # 1000 shards de 40 hosts, comparados com o manifesto da máquina A
    python code/preload12.py load --machine B Raw      # primeira carga em B e D: Raw, só para calibrar o tempo (D17; não enviar)
    python code/preload12.py load --machine B <LABEL>  # carga + validação exaustiva contra a referência do Step 6 -> LOAD_TIMES.json
    python code/preload12.py validate --machine C <LABEL>   # em C, depois do nodetool import
    python code/preload12.py ddl <LABEL>               # DDL congelado da variante (keyspace = ks_name('e12b3a', LABEL))

Nomes de keyspace iguais em B, C e D: `v1tsbs_e12b3a_<label>`. A mecânica de reserva, snapshot, envio e importação está na
Seção 6 do `prompts_universo_completo_v7.md`. `PROTOCOL_TSBS_DL_1_1_FREEZE.json` tem a lista completa das 26 variantes, os
aliases e as regras R7–R10. `step10_code/` é o executor TSBS-DL-1.0 do Step 10 (mesmos hashes do freeze 1.0).
"""

if __name__ == '__main__':
    {'prepare': prepare, 'build': build}[sys.argv[1]]()
