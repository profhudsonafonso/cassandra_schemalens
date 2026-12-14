"""Freeze the TSBS-DL-1.1a amendment (deviation D18, machine A S2 only). Refuses to overwrite.

    python freeze12a.py   -> PROTOCOL_TSBS_DL_1_1a_FREEZE.json + .sha256
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
S12 = HERE.parent
sys.path.insert(0, str(HERE))
import run12 as RW  # noqa: E402

L = RW.L
OUT = S12 / 'PROTOCOL_TSBS_DL_1_1a_FREEZE.json'
BASE = S12 / 'PROTOCOL_TSBS_DL_1_1_FREEZE.json'


def main():
    if OUT.exists():
        raise SystemExit('freeze exists (never overwritten)')
    base = json.loads(BASE.read_text())
    man = json.loads((S12 / 'runs/S2_full/RUN.json').read_text())
    hist = {k: [{x: a.get(x) for x in ('attempt', 'status', 'started_utc', 'finished_utc')} for a in v['attempts']] for k, v in man['repetitions'].items()}
    fz = {
        'protocol_amendment': 'TSBS-DL-1.1a', 'protocol_version_in_records': base['protocol_version'], 'frozen_utc': L.now(),
        'base_freeze': {'path': str(BASE.relative_to(L.REPO)), 'sha256': L.sha(BASE)},
        'scope': 'machine A, TSBS S2 campaign runs/S2_full only; every window launched under this amendment (all remaining windows); '
                 'TSBS S3 on machine C and TPCx are not affected',
        'deviation': {'D18': {
            'rule': 'Isolation guard: a window is discarded if any sample (15 s, one sampler per node, frozen sampler) shows an active '
                    'sstable task on a MEASURED keyspace, if any sample raised an error, or if compaction_history gained rows for a '
                    'measured keyspace. Active tasks on non-measured keyspaces (system.*, other tags) are recorded, not disqualifying. '
                    'Step 7 infrastructure checks (swap, OOM, JVM pause > 5 s, 3 nodes UN) unchanged.',
            'sensitivity': 'the frozen guard verdict (any active task on any keyspace) is recorded per window and per node in '
                           'runs/S2_full/guard_samples/; the analysis reports results restricted to frozen-guard-valid windows as sensitivity',
            'records': 'raw rows of windows under 1.1a carry deviation_ids ' + RW.DEVIATIONS12 + ';D18',
            'motivation': 'rep 1 attempts 2 and 3 (17.5 h windows, 12 rounds x 20 variants x 2 cohorts) were discarded by the frozen '
                          'compaction guard with 7680/7680 completed_correct, 0 incorrect/timeout/error, 0 compaction_history rows in '
                          'the measured keyspaces and all infrastructure checks passed. Cassandra logs during those windows show only '
                          'short background tasks on system.* tables (42 compactions, 3.5 s total; hourly index-summary '
                          'redistribution 10-20 ms; periodic system flushes). The frozen guard does not persist its samples, so the '
                          'triggering task could not be identified. Step 10 S2 windows (3.6 h) passed 5/5 under the same guard.',
            'decided_by': 'user, 2026-12-09, before any window under D18 was measured; no latency result of the discarded windows '
                          'was inspected (they are kept in runs/S2_full/discarded/ and never analysed)',
            'unchanged': 'deadline 60 s, rounds, repetitions, cohorts, schedule seed, variants, keyspaces, oracle, D8 check, cold restart, '
                         'flush gate, P1-P4 stops, R6-R10'}},
        'attempts_before_amendment': hist,
        's2': base['s2'], 'deadline_s': base['deadline_s'],
        'code_sha256': {f: L.sha(S12 / f) for f in ('code/run12a.py', 'code/guard12.py', 'code/run12.py', 'code/freeze12a.py')},
    }
    L.jdump(OUT, fz)
    (S12 / (OUT.name + '.sha256')).write_text(f'{L.sha(OUT)}  {OUT.name}\n')
    print('FROZEN 1.1a', L.sha(OUT))


if __name__ == '__main__':
    main()
