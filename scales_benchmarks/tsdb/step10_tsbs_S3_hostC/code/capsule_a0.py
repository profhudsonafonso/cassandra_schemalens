"""FASE A0 - environment capsule of machine A (read-only with respect to machine A: no container is started or modified).

    ../../../.venv/bin/python code/capsule_a0.py build     # -> ~/schemalens_env_capsule/ + ~/schemalens_env_capsule_<date>.tar (+ SHA256SUMS)
Contents (prompt A, FASE A0): image (docker save | gzip) + inspect; docker version/info; node and network inspect; cluster
config + cluster_ctl.py + NODE_RUN_SPEC.md; node config files copied from the stopped nodes (docker cp, no start); host
facts; Python/driver/Java; Step 7 freeze + frozen code; Step 3 manifests; TPCx datasets S0-S3; original TPCx/TSBS S0/S1 results;
Step 9 runtime decomposition; ENV_FINGERPRINT_A.json; git bundle of c6a2c32. No TSBS/IoT data, no secrets.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lib10 as L  # noqa: E402

REPO = L.REPO; TS = L.TS
CAP = Path.home() / 'schemalens_env_capsule'
IMAGE = 'cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455fc11ff8041fc'
NODES = ['sl_scales_tsdb_rf3_n1', 'sl_scales_tsdb_rf3_n2', 'sl_scales_tsdb_rf3_n3']
NET = 'sl_scales_tsdb_rf3_net'
SECRET_RX = re.compile(r'(password|passwd|secret|token|apikey|api_key|credential|BEGIN [A-Z ]*PRIVATE KEY)', re.I)


def sh(cmd, check=True, **kw):
    r = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, **kw)
    if check and r.returncode:
        raise RuntimeError(f'{cmd}: {r.stderr[-400:]}')
    return r.stdout


def put(rel, text):
    p = CAP / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text); return p


def cp(src, rel):
    p = CAP / rel; p.parent.mkdir(parents=True, exist_ok=True)
    (shutil.copytree(src, p, dirs_exist_ok=True, ignore=shutil.ignore_patterns('outboxes', '__pycache__', '_views', '*.sqlite*'))
     if Path(src).is_dir() else shutil.copy2(src, p))
    return p


def read(p):
    try:
        return Path(p).read_text().strip()
    except OSError:
        return None


def build():
    if CAP.exists() and any(CAP.iterdir()):
        raise SystemExit(f'{CAP} not empty; refusing to overwrite')
    CAP.mkdir(parents=True, exist_ok=True)
    fp = {'machine_id': 'A', 'created_utc': L.now(), 'repo_head': sh(['git', '-C', str(REPO), 'rev-parse', 'HEAD']).strip(),
          'repo_branch': sh(['git', '-C', str(REPO), 'branch', '--show-current']).strip()}

    # -- image
    img = CAP / 'image/cassandra_4.1.12_25f6a4d5.tar.gz'; img.parent.mkdir(parents=True, exist_ok=True)
    sh(f'docker save {IMAGE} | gzip -1 > {img}')
    ii = json.loads(sh(['docker', 'image', 'inspect', IMAGE]))
    put('image/docker_image_inspect.json', json.dumps(ii, indent=1))
    fp['image'] = {'ref': IMAGE, 'repo_digest': '25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455fc11ff8041fc', 'image_id': ii[0]['Id'],
                   'archive': img.name, 'archive_sha256': L.sha(img)}

    # -- docker engine, nodes, network
    dv = sh(['docker', 'version', '--format', '{{json .}}']); put('docker/docker_version.json', dv)
    di = sh(['docker', 'info', '--format', '{{json .}}']); put('docker/docker_info.json', di)
    dvj, dij = json.loads(dv), json.loads(di)
    fp['docker'] = {'server_version': dvj['Server']['Version'], 'client_version': dvj['Client']['Version'], 'storage_driver': dij.get('Driver'),
                    'cgroup_driver': dij.get('CgroupDriver'), 'cgroup_version': dij.get('CgroupVersion'), 'docker_root_dir': dij.get('DockerRootDir'),
                    'kernel': dij.get('KernelVersion'), 'ncpu': dij.get('NCPU'), 'mem_total': dij.get('MemTotal'),
                    'installation': 'snap' if '/snap/' in dij.get('DockerRootDir', '') + json.dumps(dij.get('Runtimes', {})) else 'other'}
    nodes = {}
    for n in NODES:
        d = json.loads(sh(['docker', 'inspect', n]))[0]; put(f'docker/inspect_{n}.json', json.dumps(d, indent=1))
        h = d['HostConfig']
        nodes[n] = {'image': d['Config']['Image'], 'image_id': d['Image'], 'cpuset': h['CpusetCpus'], 'memory': h['Memory'], 'memory_swap': h['MemorySwap'],
                    'ip': d['NetworkSettings']['Networks'].get(NET, {}).get('IPAMConfig', {}) and d['NetworkSettings']['Networks'][NET]['IPAMConfig'].get('IPv4Address'),
                    'env': sorted(e for e in d['Config']['Env'] if e.split('=')[0] in ('MAX_HEAP_SIZE', 'HEAP_NEWSIZE', 'CASSANDRA_CLUSTER_NAME', 'CASSANDRA_SEEDS',
                                                                                      'CASSANDRA_ENDPOINT_SNITCH', 'CASSANDRA_DC', 'CASSANDRA_RACK', 'CASSANDRA_VERSION')),
                    'volume': [m['Name'] for m in d['Mounts'] if m['Type'] == 'volume'], 'labels': d['Config']['Labels'], 'restart_policy': h['RestartPolicy']['Name']}
        # node config files: docker cp works on stopped containers (no start, no change)
        dst = CAP / f'node_config/{n}'; dst.mkdir(parents=True, exist_ok=True)
        sh(['docker', 'cp', f'{n}:/etc/cassandra/.', str(dst / 'etc_cassandra')])
        keep = {p.name: L.sha(p) for p in sorted((dst / 'etc_cassandra').iterdir())
                if p.is_file() and (p.name in ('cassandra.yaml', 'cassandra-env.sh', 'cassandra-rackdc.properties', 'logback.xml') or p.name.startswith('jvm'))}
        for p in list((dst / 'etc_cassandra').iterdir()):
            if p.name not in keep:
                shutil.rmtree(p) if p.is_dir() else p.unlink()
        nodes[n]['config_sha256'] = keep
    net = json.loads(sh(['docker', 'network', 'inspect', NET]))[0]; put(f'docker/inspect_network_{NET}.json', json.dumps(net, indent=1))
    fp['nodes'] = nodes
    fp['network'] = {'name': NET, 'subnet': net['IPAM']['Config'][0]['Subnet'], 'gateway': net['IPAM']['Config'][0].get('Gateway'), 'driver': net['Driver']}
    ref = nodes[NODES[0]]['config_sha256']
    fp['node_config_identical_across_nodes'] = {f: all(nodes[n]['config_sha256'].get(f) == h for n in NODES) for f, h in ref.items()}
    ver = sh(['docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'bash', IMAGE, '-c', 'java -version 2>&1; cassandra -v 2>&1 | tail -1'], timeout=300)
    put('node_config/versions_from_image.txt', ver)
    fp['cassandra_release_version'] = ver.strip().splitlines()[-1]; fp['node_java'] = ver.splitlines()[0]
    fp['nodetool_version_note'] = ('nodes are stopped (A0 must not change machine A); release version read from the pinned image '
                                   '(`cassandra -v`) and from the Step 5/7 historical nodetool evidence in the repository')
    cfg = TS / 'step05_cluster/config/cluster_config.json'; ctl = TS / 'step05_cluster/cluster/cluster_ctl.py'
    cp(cfg, 'cluster/cluster_config.json'); cp(ctl, 'cluster/cluster_ctl.py')
    C = json.loads(cfg.read_text())
    lines = ['# NODE_RUN_SPEC — criação exata dos nós (máquina A)', '',
             'Fonte: `cluster_ctl.py run_node()` + `docker inspect` dos nós atuais. O Step 7 aplicou depois',
             '`docker update --memory 6g --memory-swap 6g` aos nós parados (swap desligado no contêiner); por isso a criação abaixo',
             'já inclui `--memory-swap 6g`. Partida sequencial: n1 (seed) até UN, depois n2, depois n3.', '',
             '```bash', f"docker network create --label campaign={C['campaign_label']} --subnet {C['network']['subnet']} --gateway {C['network']['gateway']} {C['network']['name']}"]
    for nd in C['nodes']:
        lines += [f"docker volume create --label campaign={C['campaign_label']} {nd['volume']}",
                  f"docker run -d --name {nd['name']} --label campaign={C['campaign_label']} --network {C['network']['name']} --ip {nd['ip']} \\",
                  f"  --cpuset-cpus {nd['cpuset']} --memory {nd['memory']} --memory-swap {nd['memory']} \\",
                  f"  -e MAX_HEAP_SIZE={nd['heap']} -e HEAP_NEWSIZE={nd['heap_newsize']} -e CASSANDRA_CLUSTER_NAME={C['cluster_name']} \\",
                  f"  -e CASSANDRA_SEEDS={C['nodes'][0]['ip']} -e CASSANDRA_ENDPOINT_SNITCH={C['snitch']} -e CASSANDRA_DC={C['datacenter']} -e CASSANDRA_RACK={C['rack']} \\",
                  f"  -v {nd['volume']}:/var/lib/cassandra {C['image']}",
                  f"# wait until nodetool status shows {C['nodes'].index(nd) + 1} node(s) UN before the next node"]
    lines += ['```', '', '## Verificações após a partida', '',
              '- `cat /sys/fs/cgroup/system.slice/docker-<id>.scope/memory.swap.max` = `0` e `memory.swap.current` = `0` em cada nó',
              '  (com Docker snap o caminho do cgroup pode ser `/sys/fs/cgroup/system.slice/snap.docker.dockerd.service/...`; localize por `find /sys/fs/cgroup -name memory.swap.max | grep <id>`).',
              '- `docker exec <nó> nodetool version` = `ReleaseVersion: 4.1.12`; `nodetool status`: 3 nós UN, dc1/rack1.',
              f"- Cliente de benchmark nas CPUs {','.join(map(str, C['client_cpu_affinity']))}; monitor nas CPUs {','.join(map(str, C['monitoring_cpu_affinity']))}.",
              '- `diff` vazio entre `node_config/<nó>/etc_cassandra/*` da cápsula e os arquivos de dentro dos nós da réplica.', '',
              '## Valores medidos na máquina A', '', '```json', json.dumps(nodes, indent=1, sort_keys=True), '```', '']
    put('cluster/NODE_RUN_SPEC.md', '\n'.join(lines))

    # -- host facts
    host = {}
    host['lscpu'] = sh('lscpu'); host['lscpu_e'] = sh('lscpu -e'); host['uname_a'] = sh('uname -a').strip(); host['os_release'] = read('/etc/os-release')
    host['cpu_model'] = re.search(r'Model name:\s*(.+)', host['lscpu']).group(1).strip()
    host['sysctl'] = {k: sh(f'sysctl -n {k}', check=False).strip() for k in ('vm.swappiness', 'vm.max_map_count', 'vm.dirty_ratio', 'vm.dirty_background_ratio',
                                                                           'vm.dirty_bytes', 'vm.dirty_background_bytes', 'vm.dirty_expire_centisecs',
                                                                           'vm.dirty_writeback_centisecs', 'vm.overcommit_memory')}
    host['thp'] = {k: read(f'/sys/kernel/mm/transparent_hugepage/{k}') for k in ('enabled', 'defrag')}
    gov = [read(p) for p in sorted(glob.glob('/sys/devices/system/cpu/cpu*/cpufreq/scaling_governor'))]
    host['cpu_governor'] = {g: gov.count(g) for g in set(gov)}
    host['cpu_driver'] = read('/sys/devices/system/cpu/cpu0/cpufreq/scaling_driver')
    host['epp'] = {v: [read(p) for p in glob.glob('/sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference')].count(v)
                   for v in set(read(p) for p in glob.glob('/sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference'))}
    host['nvme'] = [{'dev': Path(d).name, 'model': read(f'{d}/model'), 'firmware_rev': read(f'{d}/firmware_rev')} for d in sorted(glob.glob('/sys/class/nvme/nvme*'))]
    host['docker_root_mount'] = sh(f"findmnt -no SOURCE,FSTYPE,OPTIONS -T {fp['docker']['docker_root_dir']}", check=False).strip()
    host['repo_mount'] = sh(f'findmnt -no SOURCE,FSTYPE,OPTIONS -T {REPO}', check=False).strip()
    host['memory'] = read('/proc/meminfo').splitlines()[:3]; host['swap_host'] = sh('swapon --show --bytes', check=False)
    host['cgroup_fs'] = sh('stat -fc %T /sys/fs/cgroup').strip()
    host['sleep_targets'] = sh('systemctl is-enabled sleep.target suspend.target hibernate.target hybrid-sleep.target', check=False).split()
    put('host/HOST_FACTS.json', json.dumps(host, indent=1, sort_keys=True)); put('host/lscpu.txt', host['lscpu']); put('host/lscpu_e.txt', host['lscpu_e'])
    fp['host'] = {k: host[k] for k in ('cpu_model', 'uname_a', 'sysctl', 'thp', 'cpu_governor', 'cpu_driver', 'epp', 'nvme', 'docker_root_mount', 'cgroup_fs')}
    fp['host']['logical_cpus'] = int(re.search(r'^CPU\(s\):\s*(\d+)', host['lscpu'], re.M).group(1))
    fp['host']['os'] = dict(re.findall(r'^(PRETTY_NAME|VERSION_ID)="?([^"\n]+)', host['os_release'], re.M))

    # -- python / java
    py = str(REPO / '.venv/bin/python')
    put('python/python_version.txt', sh([py, '-VV'])); put('python/pip_freeze.txt', sh([py, '-m', 'pip', 'freeze']))
    cp(REPO / 'requirements-lock.txt', 'python/requirements-lock.txt'); cp(REPO / 'requirements.txt', 'python/requirements.txt')
    fp['python'] = {'version': sh([py, '-V']).strip(), 'cassandra_driver': sh([py, '-c', 'import cassandra; print(cassandra.__version__)']).strip(),
                    'pip_freeze_sha256': hashlib.sha256((CAP / 'python/pip_freeze.txt').read_bytes()).hexdigest(),
                    'requirements_lock_sha256': L.sha(REPO / 'requirements-lock.txt')}
    jv = subprocess.run(['java', '-version'], capture_output=True, text=True).stderr; put('python/host_java_version.txt', jv)
    gi = json.loads(sh(['docker', 'image', 'inspect', 'golang:1.22.5'], check=False) or '[{}]')[0]
    fp['generators'] = {'host_java': jv.splitlines()[0] if jv else None,
                        'tsbs_generator': 'timescale/tsbs tsbs_generate_data @ 8323e59c74027b108f4ad5ec5d3e498b0101a02e built by `go install` in disposable golang:1.22.5',
                        'golang_image_repo_digests': gi.get('RepoDigests'), 'golang_image_id': gi.get('Id'),
                        'tpcx_generator': 'frozen Python generator inside the TPCx harness (events regenerated in memory); TPCx datasets shipped in this capsule'}

    # -- methodology: Step 7 freeze + frozen code, Step 3 manifests, TPCx datasets, original results, Step 9 decomposition
    s7 = TS / 'step07_performance'
    cp(s7 / 'manifests/PROTOCOL_FREEZE.json', 'methodology/step07/PROTOCOL_FREEZE.json')
    freeze = json.loads((s7 / 'manifests/PROTOCOL_FREEZE.json').read_text())
    code_check = {}
    for rel, h in freeze['code_sha256'].items():
        cp(REPO / rel, f'methodology/frozen_code/{rel}'); code_check[rel] = (L.sha(REPO / rel) == h)
    for p in list(s7.glob('*.py')) + list(s7.glob('*.sh')) + [s7 / 'config', s7 / 'tests']:
        cp(p, f'methodology/frozen_code/scales_benchmarks/tsdb/step07_performance/{p.name}')
    fp['step07_frozen_code_matches_freeze'] = code_check
    for m in ('05_tpcx_generation_manifest.json', '07_tsbs_generation_manifest.json', '06_tpcx_nested_validation.json', '08_tsbs_nested_validation.json'):
        cp(TS / 'step03_datasets' / m, f'methodology/step03/{m}')
    cp(REPO / 'scales_benchmarks_data/tpcx', 'datasets/tpcx')
    ds = {str(p.relative_to(CAP / 'datasets')): L.sha(p) for p in sorted((CAP / 'datasets').rglob('*')) if p.is_file()}
    put('datasets/TPCX_DATASETS_SHA256.json', json.dumps(ds, indent=1, sort_keys=True))
    fp['tpcx_datasets'] = {'files': len(ds), 'aggregate_sha256': hashlib.sha256(json.dumps(ds, sort_keys=True).encode()).hexdigest()}
    an = s7 / 'analysis'
    for p in an.iterdir():
        if p.is_file() and not p.name.startswith('RAW_RECORDS_iot'):
            cp(p, f'results_step07/analysis/{p.name}')
    for sub in ('tsbs/S0-N', 'tsbs/S1-N', 'tpcx/S0', 'tpcx/S1'):
        cp(s7 / 'benchmark' / sub, f'results_step07/benchmark/{sub}')
    cp(s7 / 'STEP07_REPORT.md', 'results_step07/STEP07_REPORT.md')
    cp(TS / 'step08d_scientific_audit/step09/STEP09_RUNTIME_DECOMPOSITION.csv', 'results_step07/STEP09_RUNTIME_DECOMPOSITION.csv')

    # -- git bundle (public history up to c6a2c32 only)
    b = CAP / 'git/cassandra_schemalens_c6a2c32.bundle'; b.parent.mkdir(parents=True, exist_ok=True)
    sh(['git', '-C', str(REPO), 'bundle', 'create', str(b), 'experiment/scales-tsdb-stepwise'])
    sh(['git', '-C', str(REPO), 'bundle', 'verify', str(b)])
    put('git/cassandra_schemalens_c6a2c32.bundle.sha256', f'{L.sha(b)}  {b.name}\n')
    fp['git_bundle'] = {'file': b.name, 'sha256': L.sha(b), 'commit': 'c6a2c32bd073ab9ac26dd772b4847a612975c8a1',
                        'note': 'clone with `git clone <bundle> cassandra_schemalens` then `git checkout c6a2c32`'}

    put('ENV_FINGERPRINT_A.json', json.dumps(fp, indent=1, sort_keys=True))
    put('README_CAPSULE.md', README)

    # -- secret scan (text files) and checksums
    hits = []
    for p in CAP.rglob('*'):
        if p.is_file() and p.suffix in ('.json', '.txt', '.md', '.yaml', '.sh', '.py', '.options', '.properties', '.csv', '.xml'):
            for i, line in enumerate(p.read_text(errors='replace').splitlines(), 1):
                if SECRET_RX.search(line) and not line.lstrip().startswith('#'):
                    hits.append(f'{p.relative_to(CAP)}:{i}: {line.strip()[:160]}')
    put('SECRET_SCAN.txt', '\n'.join(hits) + '\n')
    sums = [f'{L.sha(p)}  {p.relative_to(CAP)}' for p in sorted(CAP.rglob('*')) if p.is_file() and p.name != 'SHA256SUMS']
    put('SHA256SUMS', '\n'.join(sums) + '\n')
    tar = Path.home() / f"schemalens_env_capsule_{datetime.now(timezone.utc).strftime('%Y%m%d')}.tar"
    with tarfile.open(tar, 'w') as t:
        t.add(CAP, arcname=CAP.name)
    Path(str(tar) + '.sha256').write_text(f'{L.sha(tar)}  {tar.name}\n')
    print(tar, tar.stat().st_size, L.sha(tar)); print('secret-scan hits:', len(hits))
    return tar


README = """# Cápsula de ambiente — máquina A (SchemaLens Cassandra, campanhas S2/S3)

Conteúdo (verifique primeiro `sha256sum -c SHA256SUMS` dentro desta pasta):
- `image/` — imagem Cassandra 4.1.12 fixada por digest (`docker load < image/cassandra_4.1.12_25f6a4d5.tar.gz`; nunca usar pull de tag).
- `docker/` — `docker version`, `docker info`, inspect dos 3 nós e da rede.
- `cluster/` — `cluster_config.json`, `cluster_ctl.py` e `NODE_RUN_SPEC.md` (comandos exatos de criação, com `--memory-swap 6g`).
- `node_config/<nó>/etc_cassandra/` — `cassandra.yaml`, `jvm*.options`, `cassandra-env.sh` copiados de dentro dos nós (diff deve ser vazio).
- `host/` — CPU, kernel, sistema, sysctl, THP, governador, SSD, montagens.
- `python/` — versão do Python, `pip freeze`, `requirements-lock.txt`, Java do host.
- `methodology/` — `PROTOCOL_FREEZE.json` e código congelado do Step 7; manifestos de datasets do Step 3.
- `datasets/tpcx/` — datasets TPCx S0–S3 (com `TPCX_DATASETS_SHA256.json`). Sem dados TSBS nem IoT.
- `results_step07/` — resultados originais TPCx/TSBS S0/S1 (QUERY_CLASS_RESULTS, RAW_RECORDS, análises) e STEP09_RUNTIME_DECOMPOSITION.csv.
- `git/` — bundle do repositório público até c6a2c32.
- `ENV_FINGERPRINT_A.json` — resumo comparável (gere o seu `ENV_FINGERPRINT_<X>.json` com os mesmos campos).
"""

if __name__ == '__main__':
    build()
