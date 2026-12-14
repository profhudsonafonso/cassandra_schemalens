"""Panel heartbeat for machine C, Step 12 (v6 Section 6b): every 4 min writes state/phase/progress/ETA to sl_painel/STATUS.json
from the C1 records (PRESENT/LOAD_TIMES/IMPORTS) or, once C2 started, from runs/S3_full/RUN.json. Read-only on everything else.
P3 check (v7): after repetition 1 is VALID, projected campaign duration > 192 h -> manifests/ABORT.flag + stopped_P3.
    python panel12_C.py            (background; exits when RUN.json status is COMPLETE/FAILED or STOP_PANEL exists)
"""
import json
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SL = '/home/hudson/Documents/schemalens/sl_painel/sl_status.py'
PRE = Path('/home/hudson/Documents/schemalens/inbox/preload')
RUN = HERE / 'runs/S3_full/RUN.json'
P3_H = 192.0
ALIAS = {v['label']: v['alias'] for v in json.loads((HERE.parent / 'step12_tsbs_S3_preload_bundle/PROTOCOL_TSBS_DL_1_1_FREEZE.json').read_text())['universe']['variants']}


def jl(p, d=None):
    try:
        return json.loads(Path(p).read_text())
    except Exception:  # noqa: BLE001
        return d


def setp(state, phase, msg, prog=None, eta=None, detail=None):
    cmd = [sys.executable, SL, 'set', '--state', state, '--phase', phase, '--msg', msg]
    if prog is not None:
        cmd += ['--progress', f'{prog:.3f}']
    if eta:
        cmd += ['--eta', eta]
    if detail:
        cmd += ['--detail', detail]
    subprocess.run(cmd, capture_output=True)


def iso(dt):
    return dt.astimezone(timezone(timedelta(hours=-3))).strftime('%Y-%m-%dT%H:%M-03:00')


def c1():
    pres = jl(HERE / 'PRESENT.json', {}) or {}
    lt = (jl(HERE / 'LOAD_TIMES.json', {}) or {}).get('variants', {})
    imp = (jl(HERE / 'IMPORTS.json', {}) or {}).get('variants', {})
    n = pres.get('n', 8)
    loading = [l for l, r in lt.items() if r.get('status') == 'LOADING']
    importing = [l for l, r in imp.items() if r.get('attempts') and r['attempts'][-1].get('status') is None]
    claims = sorted(p.name for p in (PRE / 'claims').iterdir()) if (PRE / 'claims').exists() else []
    who = {}
    for c in claims:
        o = PRE / 'claims' / c / 'OWNER'
        who[c] = o.read_text().split()[0] if o.exists() else 'B/D'
    queue = [l.strip() for l in (PRE / 'QUEUE.txt').read_text().splitlines() if l.strip() and not l.startswith('#')]
    free = [ALIAS[l] for l in queue if l not in claims]
    done_c = sum(1 for r in lt.values() if r.get('status') == 'LOADED_VALIDATED')
    done_i = sum(1 for r in imp.values() if r.get('status') == 'IMPORTED_VALIDATED')
    if loading:
        l = loading[0]; started = datetime.fromisoformat(lt[l]['started_utc'])
        mins = (datetime.now(timezone.utc) - started).total_seconds() / 60
        act = f'carregando {ALIAS[l]} em C há {mins:.0f} min'
    elif importing:
        act = f'importando {ALIAS[importing[0]]}'
    else:
        act = 'aguardando pacotes de B/D'
    bd = ' '.join(f'{ALIAS[c]}:{w}' for c, w in who.items() if w != 'C' and c in ALIAS)
    msg = (f'C1 pré-carga: {n}/26 presentes e validadas ({done_c} carregadas em C, {done_i} importadas de B/D); {act}; '
           f'reservadas por B/D: {bd or "nenhuma"}; livres na fila: {len(free)}')
    rem_c = len(free) + len(loading)
    eta = iso(datetime.now(timezone.utc) + timedelta(minutes=30 * max(rem_c, 1)))   # crude: ~30 min per remaining local load
    setp('running', 'C1 pré-carga (TSBS S3, D15)', msg, n / 26, eta,
         'universo TSBS S3 = 26 variantes; 8 do Step 10 reaproveitadas; 18 novas: C carrega, B/D enviam snapshots (D15)')


def c2(man):
    reps = man.get('reps', 5); R = man.get('rounds', 3)
    reprec = man.get('repetitions', {})
    valid = [r for r, x in reprec.items() if x.get('status') == 'VALID']
    cur = None; att = None
    for r in sorted(reprec, key=int):
        if reprec[r].get('status') != 'VALID':
            cur = r; att = reprec[r]['attempts'][-1] if reprec[r].get('attempts') else None
    wins = [a for x in reprec.values() for a in x.get('attempts', []) if a.get('status') == 'VALID']
    per_win = [a['timers_s'].get('window', 0) + a['timers_s'].get('cold_restart', 0) + a['timers_s'].get('flush_gate', 0)
               + a['timers_s'].get('prepare', 0) + a['timers_s'].get('oracle_check', 0) for a in wins]
    discarded = sum(1 for x in reprec.values() for a in x.get('attempts', []) if a.get('status') == 'DISCARDED_GUARD')
    frac_cur = 0.0; where = ''
    if att and att.get('status') == 'RUNNING':
        rnd = (att.get('progress') or {}).get('round', 0)
        frac_cur = (rnd + 0.5) / (R + 1)   # warm-up + R rounds, coarse
        if per_win and att.get('started_utc'):   # finer: elapsed time of the running attempt / mean valid window
            el = (datetime.now(timezone.utc) - datetime.fromisoformat(att['started_utc'])).total_seconds()
            frac_cur = min(0.99, max(0.0, el / (sum(per_win) / len(per_win))))
        where = f'rep {cur}/{reps} tentativa {att["attempt"]}, ' + ('aquecimento/rodada 1' if rnd == 0 else f'rodada {rnd + 1}/{R}' if rnd < R else 'checagem D8')
    prog = (len(valid) + frac_cur) / reps
    eta = None; proj = None
    if per_win:
        avg = sum(per_win) / len(per_win)
        eta = iso(datetime.now(timezone.utc) + timedelta(seconds=avg * (reps - len(valid) - frac_cur)))
        proj = avg * reps / 3600
    msg = f'medindo TSBS S3 (26 variantes, 2 coortes): {len(valid)}/{reps} janelas válidas; {where}'
    if discarded:
        msg += f'; {discarded} descartada(s) pelo guard (repetidas pela regra)'
    if proj is not None:
        msg += f'; projeção total {proj:.0f} h (teto P3 {P3_H:.0f} h)'
    setp('running', 'C2 TSBS S3 completo', msg, prog, eta, f'{R} rodadas + 1 aquecimento, {reps} reps, deadline 60 s, coortes natural+aligned; MEASURING ativo nas janelas')
    if proj is not None and proj > P3_H and len(valid) >= 1:
        (HERE / 'manifests/ABORT.flag').write_text(f'P3: projected {proj:.1f} h > {P3_H} h after repetition 1 ({datetime.now(timezone.utc).isoformat()})\n')
        setp('stopped_P3', 'C2 TSBS S3 completo', f'P3: projeção {proj:.0f} h > {P3_H:.0f} h após a rep 1; medição interrompida', prog)
        return True
    return False


def main():
    while not (HERE / 'STOP_PANEL').exists():
        man = jl(RUN)
        try:
            if man:
                # frozen run10 keeps the previous FAILED/INTERRUPTED status after a resume (only COMPLETE overwrites it):
                # stop only when no attempt is RUNNING (S12C-SYSTEMD-SWAPMAX relaunch)
                live = any(a.get('status') == 'RUNNING' for r in man.get('repetitions', {}).values() for a in r.get('attempts', []))
                if man.get('status') == 'COMPLETE' or (man.get('status') in ('FAILED', 'INTERRUPTED') and not live):
                    return 0
                if c2(man):
                    return 3
            else:
                c1()
        except Exception as e:  # noqa: BLE001
            print('panel error', e, flush=True)
        time.sleep(240)


if __name__ == '__main__':
    sys.exit(main())
