"""FASE A4 preflight (TSBS S2): swap = 0 in every node cgroup, pinned image digest + release 4.1.12, disk above the frozen gate
+ projected S2 load, 3 nodes UN in every view, no pending compaction, other running containers recorded.

    python preflight10.py --scale S2      -> manifests/PREFLIGHT_<scale>.json (exit 1 if any check fails)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lib10 as L  # noqa: E402

sys.path.insert(0, str(L.TS / 'step07_performance'))
import run7 as R7  # noqa: E402

DIGEST = 'sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455fc11ff8041fc'
IMAGE_ID = 'sha256:d4f138ee00e8fc2664905ef566645a152a2bf87ce36a48b4b76366913126a203'


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=300).stdout


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--scale', required=True); a = ap.parse_args()
    K = R7.KE.K; res = {'utc': L.now(), 'scale': a.scale, 'checks': {}}
    nodes = R7.NODES
    insp = {n: json.loads(sh(['docker', 'inspect', n]))[0] for n in nodes}
    res['checks']['image_digest'] = all(i['Config']['Image'].endswith(DIGEST) and i['Image'] == IMAGE_ID for i in insp.values())
    rel = {n: sh(['docker', 'exec', n, 'nodetool', 'version']).strip() for n in nodes}
    res['release'] = rel; res['checks']['release_4_1_12'] = all('4.1.12' in v for v in rel.values())
    cg = {}
    for n in nodes:
        cid = insp[n]['Id']; p = Path(f'/sys/fs/cgroup/system.slice/docker-{cid}.scope')
        cg[n] = {'swap.max': (p / 'memory.swap.max').read_text().strip(), 'swap.current': int((p / 'memory.swap.current').read_text()),
                 'memory.max': (p / 'memory.max').read_text().strip()}
    res['cgroup'] = cg
    res['checks']['swap_zero'] = all(v['swap.max'] == '0' and v['swap.current'] == 0 for v in cg.values())
    res['checks']['memory_6GiB'] = all(v['memory.max'] == str(6 * 1024 ** 3) for v in cg.values())
    res['checks']['cpusets'] = [insp[n]['HostConfig']['CpusetCpus'] for n in nodes] == ['0-3', '4-7', '12-15']
    views = {n: K.status_map(n) for n in nodes}
    res['checks']['all_UN'] = all(set(v.values()) == {'UN'} and len(v) == 3 for v in views.values())
    pend = {n: sh(['docker', 'exec', n, 'nodetool', 'compactionstats']).splitlines()[0] for n in nodes}
    res['pending_compactions'] = pend; res['checks']['no_pending_compaction'] = all(p.strip().endswith(': 0') for p in pend.values())
    fz = json.loads(R7.FZ.read_text()); gate = int(fz['disk_gate_bytes']['tsbs'][a.scale])
    st = os.statvfs(str(L.REPO)); free = st.f_bavail * st.f_frsize
    proj_load = {'S1': 0.05e9, 'S2': 4.5e9, 'S3': 45e9}[a.scale]      # 8 variants x 3 replicas, from Step 6/8 storage calibration
    res['disk'] = {'free_bytes': free, 'gate_bytes': gate, 'projected_load_bytes': proj_load}
    res['checks']['disk'] = free - proj_load > gate
    res['other_running_containers'] = [l for l in sh(['docker', 'ps', '--format', '{{.Names}}\t{{.Image}}\t{{.Status}}']).splitlines()
                                       if not l.startswith('sl_scales_tsdb_rf3_n')]
    res['passed'] = all(res['checks'].values())
    L.jdump(HERE.parent / f'manifests/PREFLIGHT_{a.scale}.json', res)
    print(json.dumps(res['checks']), 'PASSED' if res['passed'] else 'FAILED')
    sys.exit(0 if res['passed'] else 1)


if __name__ == '__main__':
    main()
