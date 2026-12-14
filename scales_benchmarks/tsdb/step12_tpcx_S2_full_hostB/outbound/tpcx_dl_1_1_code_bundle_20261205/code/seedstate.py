"""D6 (seed state snapshot per variant, restored before every repetition) and D7 (DROP of completed new run keyspaces).

D6. After the frozen seed load of a variant into its own seed keyspace (+ flush, + frozen seed verification), every node
takes `nodetool snapshot -t <tag> <seed_ks>`; the snapshot content hash (sha256 of every SSTable component, per node, names
normalised to the component type) is recorded. Before each repetition the run keyspace is created FRESH with the frozen DDL
(as the frozen protocol does), and on every node the snapshot SSTables are copied in with
`nodetool import --copy-data <run_ks> <table> <snapshot_dir>` (RF=3 on 3 nodes: every node owns a full replica, so each node
imports its own replica; the snapshot directory is kept). After the import the content hash of the run keyspace SSTables must
equal the snapshot hash (D6 identity check), followed by the frozen flush gate.
D7. After a run is complete, audited (paginated full-content audit) and its SSTable hash recorded, the run keyspace is
DROPped. auto_snapshot=true (same yaml as machine A) makes Cassandra keep a 'dropped-*' snapshot of the dropped keyspace;
that automatic snapshot of THIS run keyspace is cleared too (it is part of the dropped run keyspace). Nothing else is deleted.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess

KS_RE = re.compile(r'^tpcxdl_[a-z0-9_]{1,40}$')


def sh(cmd, timeout=1800, check=True):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f'{cmd}: rc={r.returncode} {r.stderr[-600:]}{r.stdout[-300:]}')
    return r.stdout


def safe(ks):
    if not KS_RE.match(ks):
        raise ValueError('unsafe keyspace ' + ks)
    return ks


def table_dirs(node, ks):
    out = sh(['docker', 'exec', node, 'sh', '-c', f'ls -d /var/lib/cassandra/data/{safe(ks)}/*/ 2>/dev/null || true'])
    return {p.rstrip('/').split('/')[-1].rsplit('-', 1)[0]: p.rstrip('/') for p in out.split()}


def content_hash(node, ks, sub=''):
    """sha256 over the sorted multiset of (table, component, sha256(file)) of live SSTables (sub='') or of a snapshot dir
    (sub='snapshots/<tag>'). Generation numbers/ids in file names are normalised away (import renames generations)."""
    entries = []
    for table, d in sorted(table_dirs(node, ks).items()):
        out = sh(['docker', 'exec', node, 'sh', '-c', f'cd {d}/{sub} 2>/dev/null && sha256sum *.db 2>/dev/null || true'])
        for l in out.splitlines():
            h, f = l.split()
            comp = f.split('-')[-1]                  # e.g. Data.db, Index.db, Statistics.db ...
            entries.append((table, comp, h))
    entries.sort()
    return hashlib.sha256(json.dumps(entries).encode()).hexdigest(), len(entries)


def snapshot(nodes, ks, tag):
    res = {}
    for n in nodes:
        sh(['docker', 'exec', n, 'nodetool', 'snapshot', '-t', tag, safe(ks)])
        h, k = content_hash(n, ks, f'snapshots/{tag}')
        res[n] = {'sha256': h, 'files': k}
    return res


def restore(nodes, seed_ks, tag, run_ks, tables):
    """Import the seed snapshot of seed_ks into the (already created, empty) run_ks on every node."""
    res = {}
    for n in nodes:
        sd = table_dirs(n, seed_ks)
        for t in tables:
            src = f'{sd[t]}/snapshots/{tag}'
            out = sh(['docker', 'exec', n, 'nodetool', 'import', '--copy-data', safe(run_ks), t, src])
            if 'Failed' in out:
                raise RuntimeError(f'import failed on {n}: {out[-400:]}')
        h, k = content_hash(n, run_ks)
        res[n] = {'sha256': h, 'files': k}
    return res


def drop_run_keyspace(session, nodes, run_ks, own_tags=()):
    """D7: DROP the completed run keyspace, then clear the automatic 'dropped-*' snapshots of that keyspace and the
    campaign's own snapshot tags of that keyspace (own_tags, e.g. the seed snapshot of a seed keyspace at scale end).
    Empty directories may remain; the check is that no FILE of the keyspace remains."""
    session.execute(f'DROP KEYSPACE {safe(run_ks)}')
    cleared = {}
    for n in nodes:
        lst = sh(['docker', 'exec', n, 'nodetool', 'listsnapshots'], check=False)
        tags = sorted({l.split()[0] for l in lst.splitlines() if len(l.split()) > 2 and l.split()[1] == run_ks
                       and (l.split()[0].startswith('dropped-') or l.split()[0] in own_tags)})
        for tg in tags:
            sh(['docker', 'exec', n, 'nodetool', 'clearsnapshot', '-t', tg, '--', run_ks])
        rest = sh(['docker', 'exec', n, 'sh', '-c', f'find /var/lib/cassandra/data/{run_ks} -type f 2>/dev/null | wc -l'], check=False).strip()
        cleared[n] = {'snapshots_cleared': tags, 'remaining_files': int(rest or 0)}
    return cleared
