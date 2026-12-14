"""ENV_FINGERPRINT_B.json with the same fields as the capsule's ENV_FINGERPRINT_A.json, and the field-by-field parity table.

    python -B env_fingerprint.py CAPSULE_DIR OUT_DIR
"""
import glob, hashlib, json, os, subprocess, sys
from collections import Counter
from datetime import datetime, timezone

cap, out = sys.argv[1], sys.argv[2]
sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout.strip()
dk = lambda c: sh(f'sg docker -c "{c}"')
A = json.load(open(f'{cap}/ENV_FINGERPRINT_A.json'))
info = json.loads(dk("docker info --format '{{json .}}'"))
ver = json.loads(dk("docker version --format '{{json .}}'"))
nodes = {}
for n in ('sl_scales_tsdb_rf3_n1', 'sl_scales_tsdb_rf3_n2', 'sl_scales_tsdb_rf3_n3'):
    i = json.loads(dk(f'docker inspect {n}'))[0]
    cfg = {}
    for f in sorted(os.listdir(f'{cap}/node_config/{n}/etc_cassandra')):
        cfg[f] = hashlib.sha256(subprocess.run(['sg', 'docker', '-c', f'docker exec {n} cat /etc/cassandra/{f}'], capture_output=True).stdout).hexdigest()
    nodes[n] = {'config_sha256': cfg, 'cpuset': i['HostConfig']['CpusetCpus'],
                'env': sorted(e for e in i['Config']['Env'] if e.startswith(('CASSANDRA_', 'MAX_HEAP', 'HEAP_NEW'))),
                'image': i['Config']['Image'], 'image_id': i['Image'], 'ip': i['NetworkSettings']['Networks']['sl_scales_tsdb_rf3_net']['IPAddress'],
                'labels': i['Config']['Labels'] and {k: v for k, v in i['Config']['Labels'].items() if k == 'campaign'}, 'memory': i['HostConfig']['Memory'],
                'memory_swap': i['HostConfig']['MemorySwap'], 'restart_policy': i['HostConfig']['RestartPolicy']['Name'],
                'volume': [m['Name'] for m in i['Mounts'] if m['Type'] == 'volume']}
net = json.loads(dk('docker network inspect sl_scales_tsdb_rf3_net'))[0]
gov = Counter(open(p).read().strip() for p in glob.glob('/sys/devices/system/cpu/cpu*/cpufreq/scaling_governor'))
epp = Counter(open(p).read().strip() for p in glob.glob('/sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference'))
osr = dict(l.strip().split('=', 1) for l in open('/etc/os-release') if '=' in l)
venv = '/home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens/.venv/bin'
F = {'machine_id': 'B', 'created_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
     'cassandra_release_version': sh("sg docker -c 'docker exec sl_scales_tsdb_rf3_n1 nodetool version'").split(':')[-1].strip(),
     'docker': {'cgroup_driver': info['CgroupDriver'], 'cgroup_version': info['CgroupVersion'], 'client_version': ver['Client']['Version'],
                'docker_root_dir': info['DockerRootDir'], 'installation': 'apt (docker-ce)', 'kernel': info['KernelVersion'], 'mem_total': info['MemTotal'],
                'ncpu': info['NCPU'], 'server_version': ver['Server']['Version'], 'storage_driver': info['Driver']},
     'host': {'cgroup_fs': sh('stat -fc %T /sys/fs/cgroup'), 'cpu_driver': sh('cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_driver'),
              'cpu_governor': dict(gov), 'cpu_model': sh("lscpu | sed -n 's/Model name: *//p'"), 'docker_root_mount': sh(f"findmnt -no SOURCE,FSTYPE,OPTIONS -T {info['DockerRootDir']}"),
              'epp': dict(epp), 'logical_cpus': os.cpu_count(),
              'nvme': [{'dev': 'nvme0', 'firmware_rev': sh('cat /sys/class/nvme/nvme0/firmware_rev'), 'model': sh('cat /sys/class/nvme/nvme0/model')}],
              'os': {'PRETTY_NAME': osr['PRETTY_NAME'].strip('"'), 'VERSION_ID': osr['VERSION_ID'].strip('"')},
              'sysctl': {k: sh(f'sysctl -n {k}') for k in A['host']['sysctl']},
              'thp': {'defrag': sh('cat /sys/kernel/mm/transparent_hugepage/defrag'), 'enabled': sh('cat /sys/kernel/mm/transparent_hugepage/enabled')},
              'uname_a': sh('uname -a')},
     'image': {'image_id': nodes['sl_scales_tsdb_rf3_n1']['image_id'], 'ref': nodes['sl_scales_tsdb_rf3_n1']['image'],
               'repo_digest': json.loads(dk("docker image inspect cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455fc11ff8041fc --format '{{json .RepoDigests}}'"))[0].split(':')[-1],
               'loaded_from': 'capsule image/cassandra_4.1.12_25f6a4d5.tar.gz (docker load, no pull)'},
     'network': {'driver': net['Driver'], 'gateway': net['IPAM']['Config'][0]['Gateway'], 'name': net['Name'], 'subnet': net['IPAM']['Config'][0]['Subnet']},
     'node_java': sh("sg docker -c 'docker exec sl_scales_tsdb_rf3_n1 java -version' 2>&1 | head -1"),
     'nodes': nodes,
     'python': {'cassandra_driver': sh(f'{venv}/python -c "import cassandra;print(cassandra.__version__)"'),
                'pip_freeze_sha256': hashlib.sha256(sh(f'{venv}/pip freeze').encode() + b'\n').hexdigest(), 'version': sh(f'{venv}/python --version')},
     'repo_branch': sh('git -C /home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens rev-parse --abbrev-ref HEAD'),
     'repo_head': sh('git -C /home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens rev-parse HEAD')}
json.dump(F, open(f'{out}/ENV_FINGERPRINT_B.json', 'w'), indent=1, sort_keys=True)

CRIT = {'image.repo_digest', 'image.image_id', 'cassandra_release_version', 'host.cpu_model', 'nodes.cpuset', 'nodes.memory', 'nodes.memory_swap'}
rows = []
def cmp(path, a, b, crit=False):
    rows.append((path, a, b, a == b, crit))
cmp('image.repo_digest', A['image']['repo_digest'], F['image']['repo_digest'], True)
cmp('image.image_id', A['image']['image_id'], F['image']['image_id'], True)
cmp('cassandra_release_version', A['cassandra_release_version'], F['cassandra_release_version'], True)
cmp('host.cpu_model', A['host']['cpu_model'], F['host']['cpu_model'], True)
cmp('host.logical_cpus', A['host']['logical_cpus'], F['host']['logical_cpus'])
for n in nodes:
    for k in ('cpuset', 'memory', 'memory_swap'):
        cmp(f'nodes.{n}.{k}', A['nodes'][n][k], nodes[n][k], True)
    akeys = {e.split('=', 1)[0] for e in A['nodes'][n]['env']}            # A recorded only the -e variables; image ENV (same image) excluded
    cmp(f'nodes.{n}.env (keys recorded by A)', A['nodes'][n]['env'], sorted(e for e in nodes[n]['env'] if e.split('=', 1)[0] in akeys))
    for k in ('ip', 'image', 'image_id', 'volume', 'restart_policy', 'labels'):
        cmp(f'nodes.{n}.{k}', A['nodes'][n][k], nodes[n][k])
    for f, h in A['nodes'][n]['config_sha256'].items():
        cmp(f'nodes.{n}.config_sha256.{f}', h, nodes[n]['config_sha256'].get(f))
cmp('network', A['network'], F['network'])
cmp('node_java', A['node_java'], F['node_java'])
for k in A['host']['sysctl']:
    cmp(f'host.sysctl.{k}', A['host']['sysctl'][k], F['host']['sysctl'][k])
cmp('host.thp', A['host']['thp'], F['host']['thp'])
cmp('host.cpu_governor', A['host']['cpu_governor'], F['host']['cpu_governor'])
cmp('host.epp', A['host']['epp'], F['host']['epp'])
cmp('host.cpu_driver', A['host']['cpu_driver'], F['host']['cpu_driver'])
cmp('host.nvme', A['host']['nvme'], F['host']['nvme'])
cmp('host.os', A['host']['os'], F['host']['os'])
cmp('host.kernel', A['docker']['kernel'], F['docker']['kernel'])
cmp('host.mem_total', A['docker']['mem_total'], F['docker']['mem_total'])
for k in ('server_version', 'client_version', 'installation', 'docker_root_dir', 'cgroup_driver', 'cgroup_version', 'storage_driver'):
    cmp(f'docker.{k}', A['docker'][k], F['docker'][k])
cmp('host.docker_root_mount (fs, options)', ' '.join(A['host']['docker_root_mount'].split()[1:]), ' '.join(F['host']['docker_root_mount'].split()[1:]))
for k in ('version', 'cassandra_driver', 'pip_freeze_sha256'):
    cmp(f'python.{k}', A['python'][k], F['python'][k])
cmp('repo_head', A['repo_head'], F['repo_head'])
json.dump([{'field': r[0], 'A': r[1], 'B': r[2], 'equal': r[3], 'critical': r[4]} for r in rows], open(f'{out}/ENV_PARITY_TABLE.json', 'w'), indent=1, default=str)
crit_bad = [r for r in rows if r[4] and not r[3]]; diff = [r for r in rows if not r[3]]
print(f'{len(rows)} fields compared; {len(diff)} differ; critical differing: {len(crit_bad)}')
for r in diff:
    print('DIFF', 'CRITICAL' if r[4] else 'non-critical', r[0], '| A:', r[1], '| B:', r[2])
