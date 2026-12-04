"""Review item 6 (measurement) - arm A at SF2_H and SF4_H with the Step 06 protocol (SchemaLens protocol, 5 cold repetitions).

    ../.venv/bin/python step09_scale/run09.py all        # SF2_H then SF4_H (load -> smoke -> block -> commit), re-entrant
Reuses step06_measurement/run06.py unchanged (imported; module globals re-pointed at run time):
  * outputs under step09_scale/<block>/ (step06 records untouched); monitor06.py copied verbatim next to this file;
  * keyspaces mzf_<x>_<sf> on the arm A cluster (campaign-owned, new names; SF1 keyspaces untouched);
  * Mozaffari DDL = THEIR notebook output for the intermittent TUML (step09_scale/configs_intermittent), the form their model gives to
    repeated relationship intervals; copy tables are keyed (..., <Rel>_StartTime), so U1/U2 address copy rows by their start time;
  * measured set = the preregistered set (SF1-frozen h1(Wi), 16 configurations, A/A copies); per-SF choices are reported separately
    (scale09.py) and any SF-specific h1 is added if Stage 7/8 at that SF selects a different deployment;
  * REDUCED_ROUNDS decided by a smoke run at each scale (same > 10 s rule).
"""
from __future__ import annotations

import gzip
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
S6 = MT / 'step06_measurement'
sys.path.insert(0, str(S6))
import run06 as R  # noqa: E402
import data06 as DA  # noqa: E402
import deploy06 as DP  # noqa: E402

R.HERE = HERE; R.STATE = HERE / 'STATE.json'
SCALE_BLOCKS = [('A_SF2_H', 'SF2_H'), ('A_SF4_H', 'SF4_H')]
CFG_INT = HERE / 'configs_intermittent'


# ------------------------------------------------------------------ data: intermittent DDL, deduplicated entity rows
def mz_config_tables_int(cid):
    tables, types = {}, []
    for st in DA._stmts((CFG_INT / cid / 'generated.cql').read_text()):
        m = re.match(r'CREATE TABLE IF NOT EXISTS (\w+) \((.*)\)$', st, re.S)
        if m:
            phys = DA.mz_physical_name(m.group(1), m.group(2)); tables[phys] = f'CREATE TABLE IF NOT EXISTS {phys} ({m.group(2)})'
        else:
            types.append(st)
    return tables, types


DA.mz_config_tables = mz_config_tables_int
_src_init = DA.Source.__init__


def _src_init_dedup(self, scale):
    _src_init(self, scale)
    # horizontal copies repeat entity rows (same id, no validity dates): keep one row per id (Cassandra would upsert them anyway)
    self.employees = list({r[0]: r for r in self.employees}.values()); self.departments = list(dict(self.departments).items())


DA.Source.__init__ = _src_init_dedup


# ------------------------------------------------------------------ executors: copy rows addressed by (key, start)
class MozaffariInt(DP.Mozaffari):
    def _emp_keys(self, rel, e):
        if self.d['Q4' if rel == 'works' else 'Q3'] == 'Ref':
            r = self.x(f'SELECT {rel}_dept_no FROM {self.emp} WHERE emp_no=?', (e,))
            return sorted({(v[0], v[1]) for v in (r[0][0] or ())}, key=str) if r else []
        return [(x[0], x[1]) for x in self.x(f'SELECT dept_no, {rel}_starttime FROM {{ks}}.departments_{rel}_employees WHERE emp_no=?', (e,))]

    def _dept_keys(self, rel, d):
        if self.d['Q1' if rel == 'works' else 'Q2'] == 'Ref':
            r = self.x(f'SELECT {rel}_emp_no FROM {self.dept} WHERE dept_no=?', (d,))
            return sorted({(v[0], v[1]) for v in (r[0][0] or ())}, key=str) if r else []
        return [(x[0], x[1]) for x in self.x(f'SELECT emp_no, {rel}_starttime FROM {{ks}}.employees_{rel}_departments WHERE dept_no=?', (d,))]

    def _u1(self, e, elem, sign, t0):
        n = 1
        self.x(f'UPDATE {self.emp} SET salaries = salaries {sign} ? WHERE emp_no=?', ({elem}, e))
        for rel, q in (('works', 'Q1'), ('manages', 'Q2')):
            if self.d[q] == 'Den':
                for dno, st in self._emp_keys(rel, e):
                    DP._deadline(t0)
                    self.x(f'UPDATE {{ks}}.employees_{rel}_departments SET salaries = salaries {sign} ? WHERE dept_no=? AND emp_no=? AND {rel}_starttime=?',
                           ({elem}, dno, e, st)); n += 2
        return n

    def _u2(self, dno, name, t0):
        n = 1
        self.x(f'UPDATE {self.dept} SET dept_name=? WHERE dept_no=?', (name, dno))
        for rel, q in (('manages', 'Q3'), ('works', 'Q4')):
            if self.d[q] == 'Den':
                keys = self._dept_keys(rel, dno); n += 1
                for e, st in keys:
                    DP._deadline(t0)
                    self.x(f'UPDATE {{ks}}.departments_{rel}_employees SET dept_name=? WHERE emp_no=? AND dept_no=? AND {rel}_starttime=?', (name, e, dno, st)); n += 1
        return n

    def state_errors(self, oracle_names, u1_items):
        err = 0
        for dno, nm in oracle_names.items():
            r = self.x(f'SELECT dept_name FROM {self.dept} WHERE dept_no=?', (dno,)); err += r[0][0] != nm
            for rel, q in (('manages', 'Q3'), ('works', 'Q4')):
                if self.d[q] == 'Den':
                    for e, st in self._dept_keys(rel, dno)[:200]:
                        v = self.x(f'SELECT dept_name FROM {{ks}}.departments_{rel}_employees WHERE emp_no=? AND dept_no=? AND {rel}_starttime=?', (e, dno, st))
                        err += v[0][0] != nm
        return err


_build = DP.build


def build_int(session_by_ks, ksmap, did, space, sl_deps):
    aa = did.endswith('_AA'); base = did[:-3] if aa else did
    if base.startswith('MZF_'):
        d = MozaffariInt(session_by_ks, ksmap['mz_aa' if aa else 'mz'], base[4:], space); d.name = did; return d
    return _build(session_by_ks, ksmap, did, space, sl_deps)


DP.build = build_int


# ------------------------------------------------------------------ per-scale keyspaces, smoke, block
def set_scale(scale):
    sfx = scale.lower()
    R.KS['A'] = {k: f'{v}_{sfx}' for k, v in {'sl': 'mzf_sl', 'sl_aa': 'mzf_sl_aa', 'mz': 'mzf_mz', 'mz_aa': 'mzf_mz_aa'}.items()}


def smoke(scale):
    p = HERE / f'SMOKE_ESTIMATE_{scale}.json'
    if p.exists():
        return json.loads(p.read_text())
    ctx = R.Ctx(scale); R.K.cold_restart('A'); R.K.flush_gate('A', list(R.KS['A'].values()))
    c, s = R.session('A'); ids = R.block_deployments('A_SF1'); deps = R.build_deps('A', s, ids); est = {}; t0 = time.time()
    raw = HERE / f'smoke_{scale}/raw_smoke.jsonl.gz'; raw.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(raw, 'wt') as fh:
        for d in ids:
            dep = deps[d]; est[d] = {'not_maintainable': dep.not_maintainable}
            for op in dep.ops:
                pool = ctx.pool[op]; times = []
                for i, x in enumerate(pool):
                    r = R.run_one(dep, op, x, ctx, ctx.expected[op][i] if op.startswith('Q') else None, {'block': f'SMOKE_{scale}', 'i': i}, fh)
                    times.append((i, r['ns'] / 1e9, r['ok'], r['error'], r['censored']))
                    if r['ns'] / 1e9 > 10:
                        break
                sizes = ctx.size.get(op)
                if len(times) < len(pool) and sizes:
                    per = times[-1][1] / max(1, sizes[times[-1][0]])
                    proj = [t for _, t, *_ in times] + [per * max(1, sizes[j]) for j in range(len(times), len(pool))]
                else:
                    proj = [t for _, t, *_ in times]
                est[d][op] = {'executed': len(times), 'pool': len(pool), 'measured_s': [round(t, 4) for _, t, *_ in times],
                              'projected_pass_s': round(sum(proj), 3), 'max_single_s': round(max(proj), 3), 'reduced_rounds': max(proj) > 10,
                              'mean_single_s': round(sum(proj) / len(proj), 4), 'oracle_ok': sum(1 for *_, ok, _e, _c in times if ok),
                              'oracle_bad': sum(1 for *_, ok, _e, _c in times if ok is False), 'errors': [e for *_, e, _c in times if e]}
                R.log('smoke', scale, d, op, est[d][op]['projected_pass_s'], 'REDUCED' if est[d][op]['reduced_rounds'] else '', est[d][op]['oracle_bad'], 'bad', est[d][op]['errors'][:1])
    c.shutdown()
    out = {'utc': R.now(), 'scale': scale, 'seconds': round(time.time() - t0, 1), 'estimates': est, 'raw_sha256': R.sha(raw),
           'oracle_divergences': {d: {op: v['oracle_bad'] for op, v in e.items() if isinstance(v, dict) and v.get('oracle_bad')} for d, e in est.items()}}
    out['oracle_divergences'] = {d: v for d, v in out['oracle_divergences'].items() if v}
    R.jdump(p, out)
    return out


def main_all():
    os.sched_setaffinity(0, DA.CLIENT_CPUS)
    (HERE / 'manifests').mkdir(exist_ok=True)
    if not (S6 / 'manifests/CLEANUP_LOG.json').exists():
        raise SystemExit('missing cleanup log')
    R.verify_freezes()
    if R.K.exists('container', R.K.names('RB')[0]) and R.K.running(R.K.names('RB')[0]):
        R.K.stop('RB')
    R.K.start('A')
    for block, scale in SCALE_BLOCKS:
        st = R.state()
        if st.get('blocks', {}).get(block):
            continue
        set_scale(scale)
        R.verify_freezes()
        R.prepare('A', scale)
        est = smoke(scale)
        if est['oracle_divergences']:
            R.stop_report('ORACLE_DIVERGENCE_SMOKE', {'scale': scale, 'divergences': est['oracle_divergences']})
        R.commit(f'{block}_SMOKE', f'carga {scale} (DDL intermittent de Mozaffari) e SMOKE_ESTIMATE_{scale}.json')
        stt, bad = R.run_sl_block(block, 'A', R.block_deployments('A_SF1'), est, scale=scale)
        if bad:
            R.stop_report('ORACLE_DIVERGENCE', {'block': block, 'deployments': bad})
        st = R.state(); st.setdefault('blocks', {})[block] = stt; R.save_state(st)
        R.commit(block, stt)
    R.K.stop('A')


if __name__ == '__main__':
    main_all() if sys.argv[1:] == ['all'] else print(json.dumps(R.state(), indent=1))
