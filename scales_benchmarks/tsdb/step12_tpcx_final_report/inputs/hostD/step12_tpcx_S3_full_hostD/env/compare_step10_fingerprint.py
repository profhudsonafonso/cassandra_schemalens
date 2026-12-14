#!/usr/bin/env python3
"""Compara ENV_FINGERPRINT_D.json (Step 12) com o do Step 10 (mesma máquina D). Diferença crítica -> P1."""
import json, sys
old = json.load(open(sys.argv[1])); new = json.load(open(sys.argv[2])); out = sys.argv[3]
CRIT_PREFIX = ('image.', 'cassandra_release_version', 'host.cpu_model', 'host.logical_cpus', 'network', 'git.repo_head')
CRIT_NODE = ('cpuset', 'memory', 'memory_swap', 'env', 'ip', 'image', 'image_id', 'volume', 'restart_policy',
             'cgroup_memory_swap_max', 'config_sha256')
VOLATILE = ('created_utc', 'uptime', 'mhz', 'load', 'free', 'started', 'pid', 'foreign', 'docker.containers', 'docker.mem_free',
            'disk', 'state', 'status', 'running')
def flat(d, p=''):
    r = {}
    if isinstance(d, dict):
        for k, v in d.items(): r.update(flat(v, f'{p}{k}.'))
    else: r[p[:-1]] = d
    return r
fo, fn = flat(old), flat(new)
rows = []
for k in sorted(set(fo) | set(fn)):
    if any(v in k.lower() for v in VOLATILE): continue
    a, b = fo.get(k, '<ausente>'), fn.get(k, '<ausente>')
    if a == b: continue
    crit = k.startswith(CRIT_PREFIX) or (k.startswith('nodes.') and k.split('.')[2] in CRIT_NODE)
    rows.append((k, a, b, crit))
crit = [r for r in rows if r[3]]
L = ['# ENV_FINGERPRINT — Step 12 vs Step 10 (máquina D)', '',
     'protocol_version = TPCX-DL-1.1 · machine_id = D', '',
     f'Comparados {len(set(fo)|set(fn))} campos (voláteis excluídos). **{"P1: DIFERENÇA CRÍTICA" if crit else "Sem diferença crítica"}**; {len(rows)} diferenças no total.', '',
     '| Campo | Step 10 | Step 12 | Crítico |', '|---|---|---|---|']
for k, a, b, c in rows:
    L.append(f'| {k} | `{str(a)[:80]}` | `{str(b)[:80]}` | {"sim" if c else "não"} |')
open(out, 'w').write('\n'.join(L) + '\n')
print('critical', len(crit), [r[0] for r in crit]); print('all', [r[0] for r in rows])
