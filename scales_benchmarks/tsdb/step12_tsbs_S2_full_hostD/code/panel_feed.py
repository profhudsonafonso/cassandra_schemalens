#!/usr/bin/env python3
"""Atualiza o painel de D (sl_status.py) a cada 5 min a partir do RUN.json da execucao ativa (pilot_S1_D ou S2_full_D).
Somente leitura dos arquivos da campanha."""
import json, subprocess, time, datetime, sys
from pathlib import Path
S12 = Path(__file__).resolve().parents[1]
ST = '/home/hudson/schemalens/sl_painel/sl_status.py'
RUNS = {'pilot_S1_D': ('E1 piloto S1', 1390.0 * 1.0), 'S2_full_D': ('E2 TSBS S2', 56000.0)}   # janela esperada (s)


def feed(run, phase, wexp):
    man = json.loads((S12 / 'runs' / run / 'RUN.json').read_text())
    reps = man['reps']; valid = sum(1 for v in man['repetitions'].values() if v.get('status') == 'VALID')
    cur = None; disc = 0
    for r, v in man['repetitions'].items():
        for a in v['attempts']:
            if a['status'] in ('DISCARDED_GUARD', 'INTERRUPTED'):
                disc += 1
            if a['status'] == 'RUNNING':
                cur = (r, a)
    frac_cur = 0.0; detail = ''
    if cur:
        r, a = cur; p = a.get('progress') or {}
        if p:
            frac_cur = p['round'] / max(1, p['of']); detail = f"rep {r}/{reps} tentativa {a['attempt']}, rodada {p['round']}/{p['of']}"
        else:
            detail = f"rep {r}/{reps} tentativa {a['attempt']}, reinicio/aquecimento"
    prog = (valid + frac_cur) / reps
    done_w = [a['timers_s'].get('window') for v in man['repetitions'].values() for a in v['attempts'] if a.get('timers_s', {}).get('window')]
    w = sum(done_w) / len(done_w) if done_w else wexp
    eta = (datetime.datetime.now().astimezone() + datetime.timedelta(seconds=(reps - valid - frac_cur) * (w + 300))).strftime('%Y-%m-%dT%H:%M%z')
    st = man.get('status')
    msg = f"{run}: {valid}/{reps} janelas validas; {detail}; {disc} descartada(s)/interrompida(s); MEASURING ativo" if st == 'RUNNING' else f"{run}: {st}"
    subprocess.run(['python3', ST, 'set', '--state', 'running' if st in ('RUNNING', 'COMPLETE') else 'error', '--phase', phase,
                    '--progress', f'{prog:.3f}', '--eta', eta, '--msg', msg], capture_output=True)
    return st


if __name__ == '__main__':
    run = sys.argv[1]; phase, wexp = RUNS[run]
    while True:
        try:
            if feed(run, phase, wexp) != 'RUNNING':
                break
        except Exception:
            pass
        time.sleep(300)
