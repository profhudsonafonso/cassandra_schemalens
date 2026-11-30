"""Runtime binding of TSBS query instances to the CURRENT dataset population.

The frozen instance file stores, for all-host templates (complete_host_roster = True), an explicit list of the 40
S0 hosts. Step 4 never leaves that hidden fixed list in an all-host query: the roster is replaced by the host
inventory of the dataset being measured (sorted by numeric id). Host-subset instances keep their frozen hosts,
which must exist in the population. Parameters other than the roster are untouched."""
from __future__ import annotations

import copy
import hashlib
import json


def host_key(h):
    return int(h.split('_', 1)[1])


def bind_instances(instances, inventory):
    """Return (bound_instances, report). `inventory` = iterable of host names of the current dataset."""
    inv = sorted(set(inventory), key=host_key)
    inv_set = set(inv)
    out, all_hosts, subset, missing = [], 0, 0, []
    for i in instances:
        b = copy.deepcopy(i)
        p = b['params']
        if p.get('complete_host_roster'):
            p['hostnames'] = list(inv); all_hosts += 1
        else:
            subset += 1
            miss = [h for h in p.get('hostnames', []) if h not in inv_set]
            if miss:
                missing.append({'instance_key': i['instance_key'], 'missing': miss})
        out.append(b)
    rep = {'inventory_hosts': len(inv), 'inventory_sha256': hashlib.sha256(json.dumps(inv).encode()).hexdigest(),
           'all_host_instances_rebound': all_hosts, 'host_subset_instances': subset, 'missing_hosts': missing,
           'compatible': not missing}
    return out, rep
