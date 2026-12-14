"""Writes PROTOCOL_TSBS_DL_1_2_FREEZE.json (machine D, Step 12-E) BEFORE any measurement under it; refuses to overwrite.

TSBS-DL-1.2 = TSBS-DL-1.1 (sha 303541...0575) + D18 (isolation guard of TSBS-DL-1.1a, sha 293d2c...fa63, file guard12.py unchanged)
             + D19 (TSBS S2 moved from machine A to machine D; user decision 2026-12-10).
    python freeze12d.py
"""
from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
S12 = HERE.parent
TS = S12.parent
REPO = TS.parents[1]
OUT = S12 / 'PROTOCOL_TSBS_DL_1_2_FREEZE.json'
FZ11 = TS / 'step12_tsbs_S2_full_hostA/PROTOCOL_TSBS_DL_1_1_FREEZE.json'
FZ11A = TS / 'step12_tsbs_S2_full_hostA/PROTOCOL_TSBS_DL_1_1a_FREEZE.json'
FZ10 = TS / 'step10_tsbs_deadline/PROTOCOL_TSBS_DL_FREEZE.json'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    if OUT.exists():
        raise SystemExit('freeze exists; refusing to overwrite')
    f11 = json.loads(FZ11.read_text()); f11a = json.loads(FZ11A.read_text())
    assert sha(FZ11) == '303541327f97bf4eba9cbcda3f1cca30c15b22d2dd0c05a1f8336a00ebe80575'
    assert sha(FZ11A) == '293d2c9dfa1d332ff6f8ac578f3b72f16ab3b6b71420381a6ab0b61a93c0fa63'
    rules = copy.deepcopy(f11['rules'])
    rules['R7'] = {'status': 'replaced for S2 by D19',
                   'reason': 'no Step 10 value enters the S2 universe: all 26 variants are measured on D in one campaign, so there is no reuse to anchor',
                   'replication_A_x_D': {'variants': 'the 8 Step 10 variants (H1-H5, Raw, B, H1-AA)',
                                         'reference': 'machine A, Step 10 S2 (TSBS-DL-1.0, runs/S2, rounds 1-6, 5 valid reps)',
                                         'statistics': ['CML ratio D/A per variant and cohort (rounds 1-6), with unpaired bootstrap 95 % CI over repetitions (B = 2000, seed 20261219)',
                                                        'geometric-mean D/A ratio per cohort', 'Kendall tau-b of the 8-variant CML ranking D vs A, per cohort',
                                                        'tie set with the best (R4, frozen analyzer verdict, same-campaign pairs) D vs A, per cohort'],
                                         'effect': 'descriptive (replication between machines); A data never enter S2 metrics'}}
    rules['R8'] = {**rules['R8'], 'scope': 'the 8 Step 10 variants (H1-H5, Raw, B, H1-AA), measured with 12 rounds on D, per cohort (user decision, Step 12-E prompt)',
                   'compare': 'rounds 1-3 and rounds 1-6 vs rounds 1-12', 'aa_floor': 'H1 vs H1-AA in the D campaign, rounds 1-12, per cohort (frozen analyzer)'}
    rules['R9'] = {**rules['R9'], 'aa_floor_S2': 'H1 vs H1-AA in the D S2 campaign (rounds 1-6, frozen analyzer), per cohort',
                   'tie_cross_campaign_S2': 'not applicable (single campaign on D)'}
    rules['R10'] = copy.deepcopy(rules['R10'])
    rules['R10']['objectives']['S2'] = ['CML per cohort (rounds 1-6)', 'live storage bytes (sum over nodes)', 'load seconds at D (Step 6 loader)']
    rules['S2_S3_growth'] = {'statistic': 'growth_S2_to_S3 per variant and cohort = CML_S3(C) / CML_S2(D), calibrated by the pilot: divided by r_C/D',
                             'r_C/D': 'geometric mean over the 8 pilot variants of CML_pilot_S1(C) / CML_pilot_S1(D), per cohort (C: step10_tsbs_S3_hostC/runs/pilot_S1_C; D: runs/pilot_S1_D); per-variant ratios reported',
                             'also_reported': 'r_D/A from the same pilots (A: step10_tsbs_deadline/runs/pilot_S1)'}
    code = {str((p).relative_to(REPO)): sha(p) for p in sorted((TS / 'step10_tsbs_deadline/code').glob('*.py'))}
    code.update({str(p.relative_to(REPO)): sha(p) for p in (HERE / 'run12d.py', HERE / 'guard12.py', HERE / 'freeze12d.py')})
    assert code['scales_benchmarks/tsdb/step12_tsbs_S2_full_hostD/code/guard12.py'] == f11a['code_sha256']['code/guard12.py']
    fz = {
        'protocol_version': 'TSBS-DL-1.2', 'status': 'FROZEN_BEFORE_MEASUREMENT_ON_D', 'machine_of_freeze': 'D',
        'created_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'base_freeze': {'version': 'TSBS-DL-1.1', 'path': str(FZ11.relative_to(REPO)), 'sha256': sha(FZ11)},
        'amendment_included': {'version': 'TSBS-DL-1.1a', 'path': str(FZ11A.relative_to(REPO)), 'sha256': sha(FZ11A), 'deviation': 'D18'},
        'step10_freeze': {'path': str(FZ10.relative_to(REPO)), 'sha256': sha(FZ10)},
        'deviations_new': {
            'D18': f11a['deviation']['D18']['rule'] + ' (TSBS-DL-1.1a, declared at A 2026-12-09; same file guard12.py; included in 1.2 by user decision 2026-12-10)',
            'D19': ('TSBS S2 transferido da máquina A para D por instabilidade de hardware (quedas de energia em 2026-12-07 e 2026-12-09); '
                    'as 26 variantes de S2 medidas em D; as medidas S2 da A (Step 10 e parciais do Step 12) não entram nas métricas de S2 '
                    'e servem só como replicação entre máquinas. Na decisão do usuário este desvio foi chamado D18; renumerado D19 porque '
                    'D18 já designa a guarda da 1.1a (decisão do usuário, 2026-12-10).')},
        'deviation_ids': {'S2_D': 'D1;D2*;D3;D8;D9;D11;D12;D14;D18;D19', 'pilot_S1_D': 'D1;D3;D8;D9;D11;D12;D18;D19'},
        'deviations_not_applicable_on_D': {'D13': 'no reuse in S2 (D19)', 'D15-D17': 'S3 only (machine C)'},
        'deadline_s': f11['deadline_s'], 'deadline_note': f11['deadline_note'],
        'universe': f11['universe'],
        'pilot_S1': {'purpose': 'calibration D vs C (and D vs A) for the S2->S3 growth; same protocol as the pilots of A and C',
                     'machine': 'D', 'scale': 'S1', 'tag': 'd12d01', 'run': 'pilot_S1_D', 'variants': 'the 8 Step 10 variants',
                     'rounds_measured': 6, 'warmup_rounds': 1, 'repetitions': 5, 'cohorts': ['natural', 'aligned'],
                     'oracle': 'Step 10 oracle_S1 reused with hash check', 'reference_pilots': {'A': 'step10_tsbs_deadline/runs/pilot_S1', 'C': 'step10_tsbs_S3_hostC/runs/pilot_S1_C'}},
        's2': {'machine': 'D', 'scale': 'S2', 'tag': 'e12d02', 'run': 'S2_full_D', 'variants': 'all 26 (aliases above; B and H1-AA included)',
               'rounds_measured': 12, 'rounds_all_variants': [1, 2, 3, 4, 5, 6], 'rounds_step10_variants_only': [7, 8, 9, 10, 11, 12],
               'rounds_primary_analysis': [1, 2, 3, 4, 5, 6], 'rounds_R8': 'rounds 1-12 of the 8 Step 10 variants',
               'warmup_rounds': 1, 'repetitions': 5, 'cohorts': ['natural', 'aligned'], 'seed_base': 20261219,
               'schedule': 'frozen run10 algorithm; the variant list of timed round r is all 26 labels if r <= 6, else the 8 Step 10 labels (one textual substitution in run10.window, asserted unique)',
               'oracle': 'Step 10 oracle_S2 reused with hash check (0590d2ce...43be)', 'load': 'Step 6 bounded-memory loader + exhaustive validation vs Step 6 S2 reference, LOAD_TIMES.json',
               'measuring_flag': '/home/hudson/schemalens/inbox/MEASURING during every window', 'p3_ceiling_h': 120},
        'environment_guard': ('frozen container memory configuration (HostConfig 6g/6g -> cgroup memory.swap.max = 0 on n1-n3) restored with '
                              '`docker update --memory 6g --memory-swap 6g` at start, after every cold restart and every 60 s if it drifted '
                              '(systemd daemon-reload returns it to max; same remedy as machine C, S12C-SWAPMAX-FIX); every re-application '
                              'logged in manifests/SWAP_PIN.jsonl; the Step 7 swap guard of each window is unchanged'),
        'superseded_before_use': 'first 1.2 freeze (af9a4bb2...0262, written 2026-12-10 before any measurement) superseded by this one only to add the swap guard to run12d.py; kept as PROTOCOL_TSBS_DL_1_2_FREEZE.json.superseded_af9a4bb2',
        'rules': rules, 'stops': f11['stops'] | {'P3': 'projected duration after repetition 1 > 120 h (S2 on D)'},
        'record_columns': f11['record_columns'], 'base_protocol_inherited_unchanged': f11['base_protocol']['inherited_unchanged'],
        'analysis_code': 'written after this freeze; implements the rules above verbatim; its hash is recorded in the analysis manifest; no rule is changed after results',
        'code_sha256': code,
    }
    OUT.write_text(json.dumps(fz, indent=1, ensure_ascii=False, sort_keys=True) + '\n')
    h = sha(OUT); (S12 / 'PROTOCOL_TSBS_DL_1_2_FREEZE.json.sha256').write_text(f'{h}  PROTOCOL_TSBS_DL_1_2_FREEZE.json\n')
    print('FROZEN', h)


if __name__ == '__main__':
    main()
