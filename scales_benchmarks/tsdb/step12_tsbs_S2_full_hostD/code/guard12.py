"""D18 isolation guard (TSBS-DL-1.1a, machine A, S2 only). Declared 2026-12-09 after rep 1 attempts 2 and 3 (17.5 h windows,
100% completed_correct, zero compaction_history rows in the measured keyspaces, infrastructure checks all passed) were discarded
by the frozen Step 7 compaction guard, whose samples are not persisted, so the triggering task could not be identified.

Rule D18 (applies to every window launched under PROTOCOL_TSBS_DL_1_1a_FREEZE.json, uniformly for all remaining windows):
  * the sampler, interval (15 s), connection and compaction_history check are the frozen ones (subclass, nothing re-implemented);
  * a window FAILS if any sample shows an active sstable task on a MEASURED keyspace, if any sample raised an error, or if
    compaction_history gained rows for a measured keyspace (all as before);
  * active tasks on non-measured keyspaces (system.*, other tags) are recorded but do not fail the window;
  * the frozen verdict (any active task anywhere) is kept next to the D18 verdict for every window (sensitivity analysis);
  * every non-empty sample is persisted to runs/<run>/guard_samples/rep<r>_attempt<a>_<node ip>.json (the Step 5 cluster
    adapter runs one sampler per node, each subclassing this class; the window passes only if every node passes).
install() must run BEFORE run10.setup(): cluster_env.apply() subclasses whatever E.IsolationGuard is at that moment.
The Step 7 infrastructure extension (swap, OOM, JVM pause > 5 s, 3 nodes UN) wraps this class unchanged (run7.extend_guard).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

RUN_DIR: Path | None = None          # set by run12a before measure()


def install(E, run_dir):
    global RUN_DIR
    RUN_DIR = Path(run_dir)
    Frozen = E.IsolationGuard

    class Guard12(Frozen):
        def report(self):
            r = super().report()                                    # frozen verdict (any active task, errors, history rows)
            errors = [s for s in self.samples if s.get('error')]
            busy = [s for s in self.samples if s.get('active_tasks')]
            measured = [s for s in busy if any(t.split('.', 1)[0] in self.keyspaces for t in s['active_tasks'])]
            d18 = not errors and not measured and r['compaction_history_new_rows'] == 0
            kinds = {}
            for s in busy:
                for t in s['active_tasks']:
                    kinds[t] = kinds.get(t, 0) + 1
            rec = {'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'rule': 'D18', 'samples': len(self.samples),
                   'interval_s': self.interval, 'window_seconds': r['window_seconds'],
                   'frozen_guard_passed': r['passed'], 'd18_passed': d18,
                   'error_samples': len(errors), 'busy_samples': len(busy), 'busy_samples_measured_keyspaces': len(measured),
                   'compaction_history_new_rows': r['compaction_history_new_rows'], 'task_counts': kinds,
                   'nonempty_samples': errors + busy, 'loadavg1_max': r.get('loadavg1_max')}
            rep, att = _current_attempt(); rec['node_ip'] = getattr(self, 'ip', None)
            out = RUN_DIR / 'guard_samples' / f'rep{rep}_attempt{att}_{rec["node_ip"]}.json'
            out.parent.mkdir(exist_ok=True); out.write_text(json.dumps(rec, indent=1))
            r['frozen_guard_passed'] = r['passed']; r['d18_passed'] = d18; r['passed'] = d18
            return r

    E.IsolationGuard = Guard12
    return Guard12


def _current_attempt():
    try:
        man = json.loads((RUN_DIR / 'RUN.json').read_text())
        for rep, v in man['repetitions'].items():
            for a in v['attempts']:
                if a.get('status') == 'RUNNING':
                    return rep, a['attempt']
    except Exception:                                                # noqa: BLE001
        pass
    return 'x', time.strftime('%Y%m%dT%H%M%S')
