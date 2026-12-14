"""Freeze TSBS-DL-1.1 (Step 12, FASE A0, machine A) BEFORE any Step 12 measurement.

    python freeze12.py    -> PROTOCOL_TSBS_DL_1_1_FREEZE.json + .sha256 (refuses to overwrite)

TSBS-DL-1.1 = TSBS-DL-1.0 (step10_tsbs_deadline/PROTOCOL_TSBS_DL_FREEZE.json) + D2*, D13-D17 and rules R7-R10
(prompts_universo_completo_v7.md, Sections 3 and 5; v7 has precedence over v6).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
S12 = HERE.parent
TS = S12.parent
sys.path.insert(0, str(HERE))
import run12 as RW  # noqa: E402

L = RW.L
OUT = S12 / 'PROTOCOL_TSBS_DL_1_1_FREEZE.json'
FZ10 = RW.FZ10


def main():
    if OUT.exists():
        raise SystemExit('freeze exists (never overwritten)')
    fz10 = json.loads(FZ10.read_text())
    v3 = json.loads((L.REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())['variants']
    s10_alias = {l: a for a, l in RW.STEP10.items()}; new_alias = {l: a for a, l in RW.ALIASES12.items()}
    aud = {r['scenario']: r for r in csv.DictReader(open(TS / 'step08_final_analysis/statistical_analysis/PRESERVATION_AUDIT.csv')) if r['scale'] == 'S1'}
    hb = aud['tsbs_natural']['hbench'].split(';'); assert hb == aud['tsbs_aligned']['hbench'].split(';')
    an10 = json.loads((TS / 'step10_tsbs_deadline/runs/S2/analysis/ANALYSIS.json').read_text())
    floors10 = an10['aa_floor_pct']
    universe = []
    for v in v3:
        l = v['label']
        universe.append({'label': l, 'kind': v['kind'], 'alias': s10_alias.get(l) or new_alias.get(l),
                         'in_viable_space': v['kind'] == 'cover', 'hbench_rank': hb.index(l) + 1 if l in hb else None,
                         'measured_step10_S2_A': l in s10_alias, 'measured_step10_S3_C': l in s10_alias,
                         'step12_S2_A': 'anchor (re-measured)' if l in RW.ANCHORS.values() else ('new' if l in RW.NEW else 'reused from Step 10 (R7)'),
                         'step12_S3_C': 'measured (26 variants, both cohorts)'})
    aliases = {u['alias']: u['label'] for u in universe}
    fz = {
        'protocol_version': 'TSBS-DL-1.1', 'status': 'FROZEN_BEFORE_STEP12_MEASUREMENT', 'created_utc': L.now(), 'machine_of_freeze': 'A',
        'base_protocol': {'version': 'TSBS-DL-1.0', 'path': str(FZ10.relative_to(L.REPO)), 'sha256': L.sha(FZ10),
                          'inherited_unchanged': ['deadline semantics (D1, whole QueryPlan, censoring, drain off the clock)', 'metrics (QCR, TR, ER, IR, CML, capped quantiles)',
                                                  'statuses', 'D8 batch oracle + post-window check of every completed answer', 'D9 one warm-up round under the deadline',
                                                  'cold restart per repetition, flush gate, Step 7 guards (isolation, swap, OOM, JVM pause > 5 s, 3 nodes UN)',
                                                  'invalid window discarded and repeated (max 3 attempts), resume per repetition, INTERRUPTIONS.json',
                                                  'frozen schedule algorithm (seeded class order; seeded variant order reversed on even rounds)',
                                                  'R4 order (QCR uniform 0.1 pp desc, then CML asc)', 'R6 (never impute; never change the deadline after results)',
                                                  'topology, image digest, driver settings, Step 6 loader + exhaustive validation']},
        'sources': {'strategy': 'prompts_S2_S3/medicao_completa_prompts/prompts_universo_completo_v7.md (precedence), prompts_escalas_S2_S3_v6.md (Sections 4, 6, 6b), SchemaLens_novo_protocolo_TPCx_TSBS.md',
                    'reports_read': ['step10_tsbs_deadline/STEP10_TSBS_S2_REPORT.md', 'step11_unified_analysis/STEP11_REPORT.md']},
        'deadline_s': 60.0, 'deadline_note': 'same as Step 10 (rule R1 met at S3 and applied to S2 and S3); not changed',
        'deviations_new': {
            'D2*': 'Universo completo em vez do subconjunto: D2 deixa de valer nesta campanha (agora há métricas globais)',
            'D13': 'Reuso das variantes já medidas no Step 10 (mesma máquina, escala e protocolo), com 2 âncoras medidas de novo (regra R7)',
            'D14': 'TSBS S2 com 12 rodadas nas variantes novas: análise principal nas rodadas 1–6 de todas as 26 variantes; rodadas 7–12 validam o número de rodadas (R8). TSBS S3 mantém 3 rodadas',
            'D15': 'TSBS S3: variantes carregadas em B, C ou D e transferidas para C como snapshots por nó, conferidas por SHA-256, importadas com nodetool import e validadas pelo conteúdo (contagem + digest do Step 6); keyspaces do Step 10 presentes e válidas reaproveitadas; carga fora do cronômetro',
            'D16': 'TSBS S3 nas duas coortes (D10 deixa de valer); coorte natural medida de novo para as 8 variantes do Step 10 e comparada',
            'D17': 'Tempo de carga do TSBS S3 (objetivo de escrita no Pareto) calibrado por máquina carregadora pela variante comum Raw carregada em B, C e D (R10)'},
        'deviations_continuing': ['D1', 'D3 (S3: 3 rounds; S2 replaced by D14)', 'D8', 'D9', 'D11', 'D12', 'D4-D7 (TPCx only)'],
        'deviations_revoked': {'D2': 'replaced by D2*', 'D10': 'replaced by D16'},
        'deviation_ids': {'S2_A': RW.DEVIATIONS12, 'S3_C': 'D1;D2*;D3;D8;D9;D11;D12;D13;D15;D16;D17'},
        'record_columns': ['protocol_version', 'machine_id', 'cohort_scope', 'deviation_ids', 'source_campaign (step10 | step12)'],
        'universe': {'source': 'Step 7 TSBS roster = tsbs/v3_unified/PREREGISTRATION_V3.json (26 labels: 24 feasible covers + B + H1-AA), identical to the S0/S1 exhaustive campaign',
                     'size': len(universe), 'viable_space': sum(u['in_viable_space'] for u in universe), 'variants': universe, 'aliases': aliases,
                     'hbench': {'members_in_selector_order': hb, 'source': 'step08_final_analysis/statistical_analysis/PRESERVATION_AUDIT.csv (Step 7 HBench, both cohorts)'},
                     'excluded_from_viable_space_metrics': {'B_tsbs_series_bigint': 'external baseline (reported as reference)', 'H_b232019d3428_aa': 'A/A replica (noise only)'},
                     'measured_in_step10': sorted(RW.STEP10)},
        's2': {'machine': 'A', 'run': 'S2_full', 'scale': 'S2', 'cohorts': ['natural', 'aligned'], 'repetitions': 5, 'warmup_rounds': 1,
               'rounds_measured': 12, 'rounds_primary_analysis': [1, 2, 3, 4, 5, 6], 'rounds_validation': [7, 8, 9, 10, 11, 12],
               'measured_variants_alias_order': list(RW.ALIASES12), 'measured_variants': RW.ALIASES12, 'anchors': RW.ANCHORS,
               'reused_from_step10': {a: l for a, l in RW.STEP10.items() if a not in RW.ANCHORS},
               'keyspaces': {'new_tag': RW.TAG_NEW, 'anchor_tag_step10': RW.TAG_S10, 'reused_tag_step10': RW.TAG_S10},
               'seed_base': RW.SEED_BASE12, 'schedule': fz10['schedule']['order'],
               'oracle': 'Step 10 oracle_S2 reused with hash check (depends only on data and bound instances)',
               'aa_control_in_campaign': 'none (20 variants as specified by v7); A/A floor = Step 10 S2 floor of the cohort (H1 vs H1-AA, same machine/protocol)',
               'step10_aa_floor_pct': floors10, 'p3_ceiling_h': 120},
        's3': {'machine': 'C', 'scale': 'S3', 'cohorts': ['natural', 'aligned'], 'repetitions': 5, 'warmup_rounds': 1, 'rounds_measured': 3,
               'variants': 'all 26 (universe list above)', 'keyspace_tag': 'e12b3a', 'p3_ceiling_h': 192, 'deviation_ids': 'D1;D2*;D3;D8;D9;D11;D12;D13;D15;D16;D17',
               'dataset': {'path': 'scales_benchmarks_data/tsbs/S3/dataset/tsbs_cpu_only_cassandra_double.txt.gz',
                           'sha256': '244959072b9f6e7b99cb6a583abd450bb12acd98086a80131e7dbddec6587085',
                           'manifest': 'scales_benchmarks/tsdb/step03_datasets/07_tsbs_generation_manifest.json; Step 6 shard manifest TSBS_SHARDS.json'},
               'preload': 'v7 Section 6: atomic claim by ssh C mkdir INBOX/preload/claims/<variant>; loader flushes + snapshots 3 nodes; one tar per node with SHA256SUMS to C:INBOX/preload/<variant>/; DONE.READY; C imports node by node after creating the identical schema (bundle ddl/), validates content (Step 6 reference), writes IMPORTED_OK; then the loader deletes its temporary snapshot',
               'validation_reference': 'Step 6 S3 per-variant rows/digest/columns computed on machine A (bundle reference/STEP6_S3_REFERENCE.json); Step 10 C loads matched it for all 8 variants',
               'load_time_calibration': 'first variant loaded by B and D is Raw (H_4c07db3d50ba), for timing only (not sent); C loads its own Raw',
               'oracle_aligned': 'C precomputes the aligned-cohort S3 oracle (oracle10, bounded memory); natural from Step 10 with hash check'},
        'rules': {
            'R7': {'anchors': {'TSBS_S2': ['H1', 'Raw']}, 'statistic': 'CML ratio (anchor in Step 12 / same anchor in Step 10), rounds 1-6, per cohort',
                   'pass_if': '|ratio - 1| <= max(Step 10 A/A floor of the cell, 3 %) in each cohort',
                   'thresholds_pct': {c: max(float(f), 3.0) for c, f in floors10.items()},
                   'if_both_pass': 'Step 10 values of the reused variants (H2, H3, H4, H5, B, H1-AA) enter the universe',
                   'if_any_fails': 're-measure automatically all reused variants of the scale (no stop), record it'},
            'R8': {'scope': 'the 20 variants of the Step 12 S2 campaign, per cohort', 'compare': 'rounds 1-3 and rounds 1-6 vs rounds 1-12',
                   'pass_if': "Kendall tau-b >= 0.8 AND identical tie set with the best (R4) AND |CML_k / CML_12 - 1| < A/A floor (Step 10, cohort) for every variant",
                   'effect': 'label only: validated | declared limitation; does not change C (3 rounds)'},
            'R9': {'best': 'R4 order over the 24-variant viable space (QCR desc at 0.1 pp, then CML asc)',
                   'regret': 'CML(best HBench member by R4) / CML(best of universe) - 1; QCR difference reported with it when the two QCRs differ',
                   'secondary_S3': 'regret restricted to the query classes with no censoring in any variant',
                   'Ibest': 'measured best (point estimate) is an HBench member', 'Ibest_AA': 'some HBench member is in the tie set of the best',
                   'Inear': 'some HBench member within 5 % of the best CML (same QCR)', 'rank1_tied': 'HBench selector rank 1 is in the tie set of the best',
                   'top3': 'best in HBench[:3] or HBench[:3] intersects the tie set (Step 4/7/8 definition)',
                   'tie_TSBS': "frozen analyzer verdict (metrics10.verdict): TIE iff the 95 % paired-bootstrap CI (B = 2000, over the 5 repetitions) of the CML ratio contains 1 OR |ln ratio| < A/A floor; same-campaign pairs only",
                   'tie_cross_campaign_S2': 'pairs with one Step 10 reused variant and one Step 12 variant: unpaired bootstrap over repetitions (independent resampling of the 5 repetition means of each side, B = 2000, seed 20261212), same verdict rule',
                   'aa_floor_S2': 'Step 10 S2 floor of the cohort (no A/A replica in the Step 12 S2 campaign)', 'aa_floor_S3': 'H1 vs H1-AA in the C campaign (frozen analyzer)',
                   'values_S2': 'new variants and anchors from the Step 12 campaign (rounds 1-6); reused variants from Step 10 (6 rounds); sensitivity: anchors from Step 10'},
            'R10': {'objectives': {'S2': ['CML per cohort (rounds 1-6)', 'live storage bytes (sum over nodes)', 'load seconds at A (Step 6 loader)'],
                                   'S3': ['CML per cohort', 'live storage bytes', 'calibrated load time = load seconds / Raw load seconds on the same loading machine'],
                                   'S3_sensitivity': ['CML per cohort', 'live storage bytes']},
                    'viable_space': '24 feasible covers (B and H1-AA excluded, as Step 8)',
                    'tolerances': {'latency': 'A/A floor of the cell', 'storage': 0.02,
                                   'write': 'Step 8 TSBS S1 value 0.0496 (p95 of |ln(t1/t2)| over 26 paired independent loads, same machine and loader), carried over; S2 sensitivity: pairs (Step 6 S2 calibration load, Step 10/12 S2 load) when available'},
                    'strict_and_tolerance': 'strict front (method_eval.measured_pareto semantics) and epsilon-dominance front (Step 8 rule), both reported'},
            'R6': 'never impute latency; never change the deadline after seeing results'},
        'analysis_code': 'written after this freeze; implements the rules above verbatim; its hash is recorded in the analysis manifest; no rule is changed after results',
        'code_sha256': {'code/run12.py': L.sha(HERE / 'run12.py'), 'code/integrity12.py': L.sha(HERE / 'integrity12.py'),
                        'code/freeze12.py': L.sha(HERE / 'freeze12.py'), 'bundle_src/code/preload12.py': L.sha(S12 / 'bundle_src/code/preload12.py')},
        'frozen_step10_code_sha256': fz10['code_sha256'],
        'stops': {'P1': 'parity', 'P2': 'integrity (protected artifact changed, test failed, oracle not equivalent, unexplained incorrect answer)',
                  'P3': 'projected duration after repetition 1 > ceiling (S2 120 h; S3 192 h)', 'P4': 'persistent route failure'},
    }
    L.jdump(OUT, fz)
    (S12 / 'PROTOCOL_TSBS_DL_1_1_FREEZE.json.sha256').write_text(f'{L.sha(OUT)}  PROTOCOL_TSBS_DL_1_1_FREEZE.json\n')
    print('FROZEN', L.sha(OUT))


if __name__ == '__main__':
    main()
