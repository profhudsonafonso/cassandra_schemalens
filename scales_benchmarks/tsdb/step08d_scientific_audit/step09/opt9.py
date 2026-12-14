"""Step 9 planning - optimization options (paper evaluation; nothing executed) -> STEP09_OPTIMIZATION_OPTIONS.csv

All runtime/resource figures are ESTIMATES derived from MEASURED components in STEP09_RUNTIME_DECOMPOSITION.csv and from the Step 8
estimates (TSBS_REDUCED_RUNTIME_ESTIMATE.csv, TPCX_COMPACTION_AWARE_PROTOCOL_V2.md). The Step 8 TSBS runtime model under-predicted the
measured S1-N run (model 14.6 h vs measured 19.8 h): estimates below are multiplied by the calibration factor 19.8/14.6 = 1.36.
Every option keeps the full frozen comparison universe (TPCx 9 viable + baseline + A/A; TSBS 24 viable + baseline + A/A).
"""
from __future__ import annotations

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAL = 19.8 / 14.6
TSBS_S2 = {k: h * CAL for k, h in ((3, 57.5), (6, 85.3), (12, 140.9))}
TSBS_S3 = {k: h * CAL for k, h in ((3, 580.4), (6, 861.5))}

OPTIONS = [
    ('O1', 'TPCx compaction-aware protocol V2', 'TPCx S2 (and S3)',
     'removes the structural failure cause: S2 benchmark lost 1.92 h in 3 discarded attempts of one window and could not complete; S0/S1 windows had 0 compactions (already V2-admissible)',
     'guard change: compaction in the measured keyspace recorded as covariate (per-window compaction count/bytes/duration), compaction elsewhere still invalidates; analysis adds compaction-stratified sensitivity',
     'latency/ingestion at S2+ include self-induced compaction (part of a realistic workload); not comparable to V1 windows that excluded it unless S0/S1 are reported as V2-admissible (they are: 0 compactions)',
     'YES (admission criterion)', 'S0 smoke under V2 reproducing the V1 S0 ranking (tau, tie set) + one S2 window per design class with compaction telemetry',
     'S2 ~50-60 h; S3 ~180-280 h (Step 8 estimates); disk: outbox ~35 GB (S2) / ~88 GB (S3) + keyspaces ~4.2 / 10.4 GB', 'ESTIMATE'),
    ('O2', 'Outbox processing and disk usage', 'TPCx all scales',
     'disk only: outboxes measured 3.66 GB (S1 benchmark), 2.93 GB for 5 S2 windows (~0.59 GB/window -> ~35 GB for 60); hash + verify + compress/remove after each window bounds disk to one window',
     'post-window step: sha256 of the SQLite ledger recorded in the manifest, audit already PASS, then compress (or delete with authorization); no change inside the timed path',
     'none on measurements: the outbox commit inside seed/ingestion stays as frozen; batching or WAL changes would alter ingestion timing and are NOT proposed',
     'NO (post-processing only)', 'compare hash-before-compress with re-hash after decompress on S0', 'saves ~34 GB (S2) / ~87 GB (S3) of peak disk; adds ~seconds per window', 'ESTIMATE'),
    ('O3', 'TSBS memory-bounded oracle', 'TSBS S3 (prerequisite), S2 optional',
     'enables S3 correctness: in-memory Oracle(events) over 86.4 M S3 observations does not fit the current design; precheck + per-execution comparison measured/derived at ~5.5 h of 19.8 h at S1 (28%)',
     'per-shard/per-host streaming aggregation (or an embedded columnar store) producing identical answers; answers precomputed once and cached by instance key',
     'none if answers are bit-identical to the in-memory oracle; comparison still per execution', 'NO (implementation of the same oracle)',
     'byte-identical answers vs the frozen Oracle on S0, S1 and S2 for all 96 instances', 'implementation ~2-4 days; S3 precompute est. several CPU-hours; memory bounded by shard', 'ESTIMATE'),
    ('O4', 'Reduced-round protocol (TSBS)', 'TSBS S2-N / S3-N',
     f"S2-N full 12 rounds est. {TSBS_S2[12]:.0f} h -> k=6 {TSBS_S2[6]:.0f} h, k=3 {TSBS_S2[3]:.0f} h; S3-N k=3 est. {TSBS_S3[3]:.0f} h (still impractical on one host)",
     'k must be a multiple of 3 (balanced instances); same warm-up, restarts, A/A, bootstrap',
     'retrospective analysis: aligned cohort stable at k=3 (tau >= 0.85, regret 0); natural cohort ranking unstable at k=3 (tau 0.11-0.41) though noise-equivalent inclusion held in all subsets',
     'YES (fewer rounds)', 'prospective: run S1-N with k=6 once and compare with the full S1-N result (tau, tie set, regret) before S2-N', f'S1-N k=6 check ~{8.9 * CAL:.0f} h; S2-N k=6 ~{TSBS_S2[6]:.0f} h', 'ESTIMATE (calibrated x1.36)'),
    ('O5', 'Controlled query concurrency', 'TSBS, TPCx',
     'upper bound: overlapping the untimed parts (precheck, oracle comparison) with execution could save up to ~28% of TSBS wall time; concurrent timed queries would cut measurement time roughly by the parallelism degree',
     'option a: move oracle comparison out of the timed loop (store results, compare after the window); option b: parallel precheck; option c (not recommended): concurrent timed queries',
     'a/b leave each timed execution unchanged but make windows denser (shorter drift exposure); c changes latency through client/server contention and invalidates comparison with S0/S1',
     'a/b: MINOR (window composition); c: YES', 'a/b: rerun S0-N and verify identical per-class means within the A/A floor; c: full new baseline at all scales',
     'a/b: S1-N est. ~14 h instead of 19.8 h; S2-N k=12 est. ~140 h instead of ~190 h', 'ESTIMATE'),
    ('O6', 'Sequential vs simultaneous deployment materialization', 'TSBS S2/S3, TPCx seed',
     'TSBS loads are small at S1 (0.20 h measured) but the Step 6 bounded concurrent loader measured 2.22 h (S2) and 15.3 h (S3) for the universe; TPCx seed loading measured 288-601 s per S2 window (60 windows -> ~5-10 h)',
     'reuse the Step 6 bounded loader (validated: exhaustive read-back + digest) before the windows; then flush, compaction wait, cold restart as frozen',
     'TSBS: none for the timed window (materialization is outside the measurement); TPCx: seed via bulk loader changes the seed path and its outbox ledger (dynamic ingestion unchanged)',
     'TSBS: NO; TPCx: YES (seed path)', 'row digests equal to the frozen materializer (Step 6 equivalence test) on S0/S1', 'TSBS S3 load ~15 h (measured Step 6); TPCx S2 seed saving ~5-10 h', 'ESTIMATE'),
    ('O7', 'Resource allocation across independent physical hosts', 'all incomplete scenarios',
     'run TPCx and TSBS campaigns concurrently on separate clusters (wall time = max instead of sum); removes shared-SSD and CPU contention between nodes',
     'two or more hosts, each >= 12 cores, >= 32 GB RAM, >= 250 GB SSD free (TPCx S3: outbox 88 GB + keyspaces); same image digest, pinning and adapter',
     'new environment: absolute latencies not comparable with the single-host S0/S1; nodes on separate hosts add network RTT',
     'YES (environment)', 'repeat S0 (and S1) control on each new host before any larger scale; report environment as a factor',
     'TPCx S2 V2 (~55 h) in parallel with TSBS S2-N k=6 (~116 h): ~5 days wall instead of ~7', 'ESTIMATE'),
]


def main():
    head = ['id', 'option', 'applies_to', 'expected_benefit', 'implementation_requirements', 'scientific_validity_implications', 'changes_experimental_protocol',
            'required_prospective_validation', 'estimated_runtime_and_resources', 'label']
    with (HERE / 'STEP09_OPTIMIZATION_OPTIONS.csv').open('w', newline='') as f:
        w = csv.writer(f); w.writerow(head + ['preserves_full_frozen_universe']); w.writerows([list(o) + ['YES'] for o in OPTIONS])
    print('OPT9', len(OPTIONS), 'options; TSBS S2 calibrated', {k: round(v) for k, v in TSBS_S2.items()}, 'S3', {k: round(v) for k, v in TSBS_S3.items()})


if __name__ == '__main__':
    main()
