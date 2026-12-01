"""Employees (Mozaffari et al. 2026) adapter for the Unified Stage 7 V3, FROZEN v2 (EMENDA-B, GATE 04): options A + B fixed.
A = only operations with f > 0 in the scenario + V9 routes.evaluate rule (written entity stored somewhere);
B = full-retention archive (one C0 base table per TUML entity) mandatory and canonical in every deployment.
Derived from adapter_mzf.py (v1, SUPERSEDED_BEFORE_MEASUREMENT); modelled on unified_stage7_v3/adapters/rubis.py.

build(variant, c6r=False) -> canon dict for provenance.run_prebenchmark.
* Design space: Step 03 canonical tables, produced by the unmodified V9 Stages 1-6 (sl9_adapter):
    SL-mix  W<i> : the space generated for that mix alone (WORKLOADS = (Wi,)), frequencies of Wi
    SL-unica     : the space generated for the five mixes together, frequencies = arithmetic mean of W1-W5 (as RUBiS, D-V3-009)
* QueryPlans / WritePlans: V9 routes.read_options / routes.write_needs (cost-free). Expected rows come from the V9 E4-format statistics of
  Step 03 (D-MZF-004), exactly as in the RUBiS adapter.
* Table rows, partitions, widest partition and text widths: exact on the SF1 state materialised in memory from test_db (no Cassandra).
* support_fn / feasible_fn / mandatory tables / exhaustive enumeration: same rules as the RUBiS adapter (D-V9-010 complete copy of every
  inserted entity; V9 supersedes admissibility).
* c6r=True: ABLATION ONLY (C6R_DEFINITION.json, SHA-256 frozen in DECISION_LOG before Stage 7). Adds, for every (UPDATE, table) pair marked
  'copia navegada ... sem indice reverso', the reverse maintenance lookup and makes the copy maintainable when that lookup is deployed.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
REPO = MT.parent
sys.path.insert(0, str(REPO / 'methodology'))
sys.path.insert(0, str(MT / 'step03_schemalens_stages1_6'))
sys.path.insert(0, str(MT / 'step01_dataset'))
from unified_stage7_v3.model import AccessStep, CandidateSpec, Column, Operation, QueryPlan, Workload, WritePlan  # noqa: E402
import sl9_adapter as SA  # noqa: E402
import lib01 as L  # noqa: E402

C6R_FILE = MT / 'step03_schemalens_stages1_6/C6R_DEFINITION.json'
C6R_SHA = '172e4c2f67474b955335805f2ca5e78a235c6a76fadd3580cb9191ffa1644451'
VARIANTS = ['SL_mix_W1', 'SL_mix_W2', 'SL_mix_W3', 'SL_mix_W4', 'SL_mix_W5', 'SL_unica']


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def dept_int(d):
    """D-MZF-002 surrogate: dXXX -> XXX; vertical dXXX_vC -> C*1000 + XXX."""
    base, _, v = d.partition('_v')
    return int(base[1:]) + (int(v) * 1000 if v else 0)


_STATE = {}


def state():
    """SF1 entity state (V9 attribute names), materialised in memory from the validated test_db dumps."""
    if _STATE:
        return _STATE
    T = {t: L.parse_table(t) for t in L.DUMPS}
    st = {'departments': {dept_int(d): {'id': dept_int(d), 'dept_name': n} for d, n in T['departments']},
          'employees': {e: {'id': e, 'first_name': fn, 'last_name': ln, 'birth_date': b, 'gender': g, 'hire_date': h} for e, b, fn, ln, g, h in T['employees']}}
    for ent, tab, cols in (('works', 'dept_emp', ('employee_id', 'department_id', 'from_date', 'to_date')),
                           ('manages', 'dept_manager', ('employee_id', 'department_id', 'from_date', 'to_date')),
                           ('salaries', 'salaries', ('employee_id', 'salary', 'from_date', 'to_date')),
                           ('titles', 'titles', ('employee_id', 'title', 'from_date', 'to_date'))):
        rows = {}
        for i, r in enumerate(T[tab], 1):
            d = dict(zip(cols, r)); d['id'] = i
            if 'department_id' in d:
                d['department_id'] = dept_int(d['department_id'])
            rows[i] = d
        st[ent] = rows
    _STATE.update(st)
    return _STATE


def nav(st, ent, row, ref):
    parts = ref.split('.')
    for rel in parts[:-1]:
        fk = {'employee': 'employee_id', 'department': 'department_id'}[rel]
        ent = {'employee': 'employees', 'department': 'departments'}[rel]
        row = st[ent][row[fk]]
    return row[parts[-1]]


def space(variant):
    """Step 03 canonical tables for the variant (unmodified V9 Stages 1-6)."""
    F, R, S = SA.load_v9()
    F.WORKLOADS = (variant.split('_')[-1],) if variant.startswith('SL_mix') else SA.MIXES
    ev, act, P, C, fus = S.generate()
    return F, R, C, P


def c6r_specs(F, R, C):
    """ABLATION: reverse maintenance lookups per frozen C6R_DEFINITION.json (activation: write_needs 'sem indice reverso')."""
    if sha(C6R_FILE) != C6R_SHA:
        raise RuntimeError('C6R_DEFINITION.json changed after freezing')
    out, links = [], {}
    for w in SA.WRITE_IDS:
        for t in C:
            n = R.write_needs(w, t)
            if n.get('affected') and not n.get('maintainable') and 'sem índice reverso' in n.get('reason', ''):
                ent = SA.CONTRACT[w]['entity']
                rel = next(r.split('.')[0] for r in t['columns'] if '.' in r and F.resolve(t['row_entity'], r)[0] == ent)
                fk = F.FK[t['row_entity']][rel]
                clus = t['partition'] + [c for c, _ in t['clustering']]
                spec = {'row_entity': t['row_entity'], 'partition': [fk], 'clustering': [[c, 'asc'] for c in clus], 'columns': [],
                        'family': 'C6-R', 'families': ['C6-R'], 'supersedes': [], 'lookups': [], 'origin_all': [{'statement': w, 'family': 'C6-R'}]}
                pid = hashlib.sha256(json.dumps({k: spec[k] for k in ('row_entity', 'partition', 'clustering', 'columns')}, sort_keys=True).encode()).hexdigest()[:12]
                cid = f'R{pid[:6]}'
                spec.update({'canonical_id': cid, 'physical_id': pid, 'name': f"{t['row_entity']}_c6r_by_{fk}_{pid[:6]}"})
                if cid not in {x['canonical_id'] for x in out}:
                    out.append(spec)
                links[(w, t['canonical_id'])] = (cid, fk)
    return out, links


def archive_specs(F, C):
    """DIAGNOSTIC OPTION B (not in the frozen primary): full-retention archive = one C0-style base table per TUML entity
    (partition id, every attribute incl. FKs, as phase2.specifications builds C0). Physically identical tables of C are reused."""
    from sl9_mzf.common import sha256_obj
    have = {t['physical_id']: t['canonical_id'] for t in C}
    out = []
    for ent in sorted(F.ATTR_TYPES):
        spec = {'row_entity': ent, 'partition': ['id'], 'clustering': [], 'columns': sorted(a for a in F.ATTR_TYPES[ent] if a != 'id')}
        pid = sha256_obj({k: spec[k] for k in ('row_entity', 'partition', 'clustering', 'columns')})[:12]
        if pid in have:
            out.append(have[pid]); continue
        spec.update({'canonical_id': f'A{pid[:6]}', 'physical_id': pid, 'name': f'{ent}_archive', 'families': ['C0-archive'], 'family': 'C0-archive',
                     'supersedes': [], 'lookups': [], 'origin_all': [{'statement': 'retention', 'family': 'C0-archive'}]})
        out.append(spec)
    return out


def build(variant, c6r=False, active_only=True, archive=True):
    F, R, C, P = space(variant)
    arch = archive_specs(F, C) if archive else []
    arch_ids = {a if isinstance(a, str) else a['canonical_id'] for a in arch}
    C = C + [a for a in arch if not isinstance(a, str)]
    st = state()
    mixes = json.loads((MT / 'step02_workload_oracle/MIXES.json').read_text())['mixes']
    ext, links = c6r_specs(F, R, C) if c6r else ([], {})
    allT = C + ext
    by = {t['canonical_id']: t for t in allT}
    stats, counts = F.stats()

    def colmeta(t, r):
        ty = 'int' if t.get('family') == 'C6-R' else F.coltype(t['row_entity'], r)
        if ty not in ('text', 'varchar', 'ascii'):
            return Column(F.colname(r), ty, None)
        vals = [nav(st, t['row_entity'], row, r) for row in st[t['row_entity']].values()]
        return Column(F.colname(r), ty, sum(len(str(v).encode()) for v in vals) / len(vals))

    inserted = {SA.CONTRACT[w]['entity'] for w in SA.WRITE_IDS if SA.CONTRACT[w]['op'] == 'INSERT'}
    complete_copy = {}
    for w in SA.WRITE_IDS:
        cw = SA.CONTRACT[w]
        if cw['op'] == 'INSERT':
            complete_copy[w] = [t['canonical_id'] for t in C if t['row_entity'] == cw['entity'] and set(cw['values']) <= R._avail(t) | {'id'}]
    canonical_ids = set(itertools.chain.from_iterable(complete_copy.values())) | arch_ids
    cands, tagmap = [], {}
    for t in allT:
        ent = t['row_entity']
        refs = t['partition'] + [r for r, _ in t['clustering']] + t['columns']
        cols = tuple(colmeta(t, r) for r in refs)
        part = Counter(tuple(nav(st, ent, row, k) for k in t['partition']) for row in st[ent].values())
        tags = ('table:' + t['canonical_id'], 'entity:' + ent) + tuple('family:' + f for f in t['families']) \
            + (('canonical:' + ent,) if t['canonical_id'] in canonical_ids else ('projection',)) + ('variant:' + ent + ':' + '+'.join(t['partition']),)
        tagmap[t['canonical_id']] = tags
        cands.append(CandidateSpec(t['canonical_id'], '+'.join(t['families']), cols, tuple(t['partition']), tuple(r for r, _ in t['clustering']),
                                   float(len(st[ent])), float(len(part)), float(max(part.values())), float(len(st[ent])),
                                   canonical_source_required=t['canonical_id'] not in canonical_ids, tags=tags))
    colsof = {c.candidate_id: tuple(x.name for x in c.columns) for c in cands}
    plans = {}
    for q in SA.READ_IDS:
        lst = []
        for o in R.read_options(q, C):
            lk = [l[3] for l in o['lookups']]
            steps = [AccessStep(o['main'], 1.0, 1.0, float(o['rows_main']), colsof[o['main']])]
            for l in lk:
                steps.append(AccessStep(l, float(o['rows_lookup_each']), float(o['rows_lookup_each']), float(o['rows_lookup_each']), colsof[l]))
            pid = f"{SA.OPS[q]}:{o['main']}" + ''.join('+' + l for l in lk)
            lst.append(QueryPlan(SA.OPS[q], pid, tuple(dict.fromkeys([o['main']] + lk)), tuple(steps), 1.0,
                                 assumptions=('V9 route synthesis; expected rows from the Step 03 E4-format statistics (D-MZF-004)',
                                              'complete answer: every page is read (G5)'), provenance='schemalens_v9.routes.read_options (unmodified)'))
        plans[SA.OPS[q]] = lst
    writes = {}
    fan = {(e, fk): stats['relationships'][lab]['fanout_per_target']['mean'] for lab in stats['relationships']
           for e, fk in [tuple(stats['relationships'][lab]['fk'].split('.'))]}
    for w in SA.WRITE_IDS:
        for t in allT:
            if t.get('family') == 'C6-R':
                continue
            n = R.write_needs(w, t)
            if not n['affected']:
                continue
            cid = t['canonical_id']
            if (w, cid) in links:                                   # ABLATION: copy maintained through the reverse lookup
                rcid, fk = links[(w, cid)]
                m = fan[(t['row_entity'], fk)]
                writes[(SA.OPS[w], cid)] = [WritePlan(SA.OPS[w], cid, float(m), float(m), 0.0, 0.0, colsof[cid], maintainable=True,
                                                      assumptions=(f'C6-R ablation: one UPDATE per copied row; copies per updated instance = E4 fan-out of {t["row_entity"]}.{fk}',),
                                                      provenance='C6R_DEFINITION.json (frozen, ablation only)')]
                continue
            writes[(SA.OPS[w], cid)] = [WritePlan(SA.OPS[w], cid, float(n.get('writes', 1)), float(n.get('writes', 1)), 0.0, 0.0, colsof[cid],
                                                  maintainable=n['maintainable'], warnings=(() if n['maintainable'] else (n['reason'],)),
                                                  provenance='schemalens_v9.routes.write_needs (unmodified)')]
    if variant.startswith('SL_mix'):
        m = variant.split('_')[-1]; freq = {o: mixes[m]['f_m_normalised'][o] for o in ('Q1', 'Q2', 'Q3', 'Q4', 'U1', 'U2')}
        fsrc, agg = f'step02 MIXES.json f_m({m})', f'SINGLE_MIX_{m}'
    else:
        freq = {o: sum(mixes[w]['f_m_normalised'][o] for w in SA.MIXES) / len(SA.MIXES) for o in ('Q1', 'Q2', 'Q3', 'Q4', 'U1', 'U2')}
        fsrc, agg = 'step02 MIXES.json', 'MEAN_OF_W1_W5 (equal weight, as RUBiS D-V3-009)'
    act_r = [q for q in SA.READ_IDS if freq[SA.OPS[q]] > 0 or not active_only]; act_w = [w for w in SA.WRITE_IDS if freq[SA.OPS[w]] > 0 or not active_only]
    ops = tuple(Operation(SA.OPS[q], 'read', freq[SA.OPS[q]]) for q in act_r) + tuple(Operation(SA.OPS[w], 'write', freq[SA.OPS[w]]) for w in act_w)
    workload = Workload(ops, fsrc, agg)

    def support_fn(dep):
        S = [by[c] for c in sorted(dep) if by[c].get('family') != 'C6-R']
        out, used, problems = {}, set(), []
        for w in (act_w if active_only else SA.WRITE_IDS):          # only writes that are part of the scenario
            sup = defaultdict(set)
            for t in S:
                n = R.write_needs(w, t)
                if n['affected'] and n['maintainable']:
                    for e2, attrs in n['support'].items():
                        sup[e2] |= set(attrs)
            nreq, nrows = 0, 0.0
            for e2, attrs in sorted(sup.items()):
                Lk = R._lookup_tables(S, e2, attrs)
                if Lk:
                    used.add(min(Lk, key=lambda x: (len(x['columns']), x['canonical_id']))['canonical_id']); nreq += 1; nrows += 1
                    continue
                for a in sorted(attrs):
                    Lk = R._lookup_tables(S, e2, {a})
                    if not Lk:
                        problems.append(f'write {w}: no support table for {e2}.{a}'); continue
                    used.add(min(Lk, key=lambda x: (len(x['columns']), x['canonical_id']))['canonical_id']); nreq += 1; nrows += 1
            for (w2, cid), (rcid, fk) in links.items():             # ABLATION: one reverse-lookup read per maintained copy table
                if w2 == w and cid in dep:
                    if rcid in dep:
                        used.add(rcid); nreq += 1; nrows += fan[(by[cid]['row_entity'], fk)]
                    else:
                        problems.append(f'write {w}: {cid} needs reverse maintenance lookup {rcid} (C6-R)')
            out[SA.OPS[w]] = (float(nreq), float(nrows))
        return out, used, problems

    def feasible_fn(dep):
        problems = []
        if active_only:                                      # V9 routes.evaluate: the written entity must be stored somewhere
            for w in act_w:
                if not any(R.write_needs(w, by[c]).get('affected') for c in dep if by[c].get('family') != 'C6-R'):
                    problems.append(f'write {w}: no table stores {SA.CONTRACT[w]["entity"]}')
        for w, full in complete_copy.items():
            if active_only and w not in act_w:
                continue
            if not set(full) & set(dep):
                problems.append(f'write {w}: no complete copy of {SA.CONTRACT[w]["entity"]}')
        for cid in sorted(dep):
            t = by[cid]
            for sp in t['supersedes']:
                for u in sorted(dep):
                    if u != cid and any(o['family'] == sp['family'] and o['statement'] == sp['statement'] for o in by[u]['origin_all']):
                        problems.append(f'{cid} supersedes {u}')
        return problems

    mandatory = set(arch_ids)
    for q, lst in plans.items():
        if active_only and q not in {SA.OPS[x] for x in act_r}:
            continue
        mandatory |= set.intersection(*(set(p.candidate_ids) for p in lst))
    optional = sorted(set(by) - mandatory)

    def enumerate_fn(est):
        for n in range(len(optional) + 1):
            for combo in itertools.combinations(optional, n):
                yield frozenset(mandatory | set(combo))
    inputs = [MT / 'step03_schemalens_stages1_6/v9run/stages' / d / n for d, n in (('E02_source_data', 'SOURCE_COUNTS.json'), ('E03_conceptual_schema', 'CONCEPTUAL_SCHEMA.json'),
                                                                                     ('E04_observed_stats', 'STATS.json'), ('E05_workload', 'WORKLOAD.json'))]
    inputs += [MT / 'step02_workload_oracle/MIXES.json', MT / 'step03_schemalens_stages1_6/sl9_adapter.py', HERE / 'adapter_mzf_v2.py',
               SA.V9SRC / 'catalog.yaml', SA.V9SRC / 'phase2.py', SA.V9SRC / 'routes.py', SA.V9SRC / 'phase2_stages.py']
    inputs += [L.TDB / f for fs in L.DUMPS.values() for f in fs] + ([C6R_FILE] if c6r else [])
    scenario = {'benchmark': 'Employees (Mozaffari et al. 2026 TUML; SchemaLens V9 Stages 1-6)', 'variant': variant, 'c6r_ablation': c6r,
                'diagnostic_options': {'active_only': active_only, 'archive': archive},
                'state': 'SF1 (test_db 56a76a9, validated), materialised in memory', 'entity_counts': {e: len(v) for e, v in st.items()},
                'frequencies': freq, 'frequency_source': fsrc, 'frequency_aggregation': agg, 'design_space_tables': sorted(by),
                'mandatory_tables': sorted(mandatory), 'optional_tables': optional, 'search': f'exhaustive 2^{len(optional)} subsets',
                'decisions': 'GATE00_DECISIONS.json; step03 DECISION_LOG.md (D-MZF-001..006, GATE 03)'}
    return {'candidates': cands, 'plans_by_query': plans, 'writes': writes, 'workload': workload, 'scenario': scenario,
            'enumerate_fn': enumerate_fn, 'deployments': None, 'support_fn': support_fn, 'feasible_fn': feasible_fn,
            'deployment_tags': lambda d: set().union(*(tagmap[c] for c in d)),
            'id_fn': lambda d: 'MZFSL_' + hashlib.sha256(','.join(sorted(by[c]['physical_id'] for c in d)).encode()).hexdigest()[:10],
            'tables': {t['canonical_id']: {k: t[k] for k in ('name', 'row_entity', 'partition', 'clustering', 'columns', 'families', 'physical_id')} for t in allT},
            'input_hashes': {str(p.relative_to(REPO)): sha(p) for p in inputs}}
