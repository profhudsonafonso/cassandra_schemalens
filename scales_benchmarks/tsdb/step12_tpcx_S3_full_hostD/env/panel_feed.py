#!/usr/bin/env python3
"""Alimenta o painel (Seção 6b do v6) a cada 5 min com progresso/ETA da cadeia TPCx S3 do Step 12 (só leitura dos estados)."""
import json, subprocess, time, datetime as dt
from pathlib import Path
STEP = Path(__file__).resolve().parents[1]; P = '/home/hudson/schemalens/sl_painel/sl_status.py'
def st(**k):
    subprocess.run(['python3', P, 'set'] + sum([[f'--{a}', str(b)] for a, b in k.items()], []), check=False)
while True:
    L = STEP / 'logs'
    if (L / 'chain_D1.done').exists() or (L / 'chain_D1.failed').exists(): break
    cs, cc = STEP / 'runs/S3_campaign/CAMPAIGN_STATE.json', STEP / 'runs/S3_correctness/CAMPAIGN_STATE.json'
    try:
        if cs.exists():
            s = json.loads(cs.read_text()); runs = s.get('runs', {}); done = sum(1 for r in runs.values() if r.get('status') == 'DONE')
            t0 = dt.datetime.fromisoformat(s['created_utc']); el = (dt.datetime.now(dt.timezone.utc) - t0).total_seconds()
            tot = 8 * s.get('reps', 5); seeds = sum(1 for x in s.get('seeds', {}).values() if x.get('status') == 'DONE')
            prog = 0.1 + 0.9 * done / tot
            eta = (t0 + dt.timedelta(seconds=el / done * tot)).astimezone().strftime('%Y-%m-%dT%H:%M') if done >= 2 else ''
            k = dict(state='running', phase='Step 12 D1 TPCx S3 campanha', progress=round(prog, 3),
                     msg=f'campanha S3: sementes {seeds}/8, execuções {done}/{tot} (5 reps x 8 variantes); MEASURING ativo nas janelas')
            if eta: k['eta'] = eta
            st(**k)
        elif cc.exists():
            s = json.loads(cc.read_text()); done = sum(1 for r in s.get('runs', {}).values() if r.get('status') == 'DONE')
            st(state='running', phase='Step 12 D1 TPCx S3 corretude', progress=round(0.1 * done / 8, 3), msg=f'corretude S3: {done}/8 variantes')
    except Exception as e:
        st(msg=f'panel_feed: leitura falhou ({type(e).__name__}); campanha segue')
    time.sleep(300)
