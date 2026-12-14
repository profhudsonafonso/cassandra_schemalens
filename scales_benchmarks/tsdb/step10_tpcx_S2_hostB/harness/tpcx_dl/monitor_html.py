"""Static HTML monitor for a TPCX-DL run directory (regenerated every 60 s by a loop on CPU 23; no server).

    python -B monitor_html.py RUN_DIR OUT_HTML [--loop]
"""
import html
import json
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


def render(run, out):
    st = json.loads((run / 'CAMPAIGN_STATE.json').read_text()) if (run / 'CAMPAIGN_STATE.json').exists() else {}
    runs = st.get('runs', {}); done = [r for r in runs.values() if r.get('status') == 'DONE']
    total = st.get('reps', 0) * len(st.get('labels', []))
    passed = [r for r in done if r['window_guard']['passed']]
    durs = [sum(r['phases'].values()) for r in done]
    eta_h = (total - len(passed)) * (sum(durs) / len(durs)) / 3600 if durs and total else None
    free = shutil.disk_usage('/var/lib/docker').free / 1e9
    ev = [json.loads(l) for l in (run / 'events.jsonl').read_text().splitlines()[-15:]] if (run / 'events.jsonl').exists() else []
    rows = []
    for k, r in sorted(runs.items(), key=lambda kv: kv[1].get('started_utc', '')):
        if r.get('status') != 'DONE':
            rows.append(f"<tr><td>{k}</td><td colspan=11>{html.escape(r.get('status', ''))}</td></tr>"); continue
        g = r['window_guard']; m = r['metrics']; pn = g['per_node'].values()
        rows.append('<tr>' + ''.join(f'<td>{html.escape(str(x))}</td>' for x in (
            k, 'PASS' if g['passed'] else 'DISCARDED', f"{m['QCR_pct']:.1f}", f"{m['TR_pct']:.1f}", f"{m['CML_ms']:.2f}" if m['CML_ms'] is not None else '',
            f"{m['p99_capped_ms']:.1f}" if m['p99_capped_ms'] is not None else '', f"{r['events_per_second']:.1f}",
            g['maintenance']['compactions_measured_ks'], g['maintenance']['flushes_measured_ks'], max(p['swap_current'] for p in pn),
            max(p['gc_pause_max_ms'] for p in pn), round(sum(r['phases'].values()), 1))) + '</tr>')
    page = f"""<!doctype html><html lang="pt"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="60"><title>TPCx S2 monitor</title>
<style>:root{{--bg:#fff;--fg:#1d1d1f;--mut:#666;--line:#ddd;--ok:#1a7f37;--bad:#b42318}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151515;--fg:#eee;--mut:#aaa;--line:#333;--ok:#4ac26b;--bad:#ff6b5e}}}}
body{{background:var(--bg);color:var(--fg);font:14px/1.4 system-ui,sans-serif;margin:16px}}table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
td,th{{border-bottom:1px solid var(--line);padding:4px 6px;text-align:right}}td:first-child,th:first-child{{text-align:left}}.mut{{color:var(--mut)}}
.wrap{{overflow-x:auto}}</style></head><body>
<h1>TPCx {html.escape(st.get('scale', ''))} — máquina B ({html.escape(st.get('protocol_version', ''))})</h1>
<p class="mut">Atualizado {datetime.now(timezone.utc).isoformat(timespec='seconds')} · estado {html.escape(str(st.get('status', 'RUNNING')))} ·
desvios {html.escape(st.get('deviation_ids', ''))}</p>
<p><b>Progresso:</b> {len(passed)}/{total} execuções válidas; {len(done) - len(passed)} janelas descartadas;
ETA {f'{eta_h:.1f} h' if eta_h is not None else '—'} · <b>disco livre</b> {free:.0f} GB · interrupções {len(st.get('interruptions', []))}</p>
<div class="wrap"><table><tr><th>execução</th><th>janela</th><th>QCR %</th><th>TR %</th><th>CML ms</th><th>p99 lim. ms</th><th>ingestão ev/s</th>
<th>compactações</th><th>flushes</th><th>swap</th><th>pausa máx. ms</th><th>duração s</th></tr>{''.join(rows)}</table></div>
<h2>Últimos eventos</h2><pre class="mut">{html.escape(chr(10).join(json.dumps(e, default=str)[:300] for e in ev))}</pre></body></html>"""
    tmp = Path(str(out) + '.tmp'); tmp.write_text(page); tmp.replace(out)


if __name__ == '__main__':
    run, out = Path(sys.argv[1]), Path(sys.argv[2]); out.parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            render(run, out)
        except Exception as exc:                                  # noqa: BLE001
            print('monitor error', exc, flush=True)
        if '--loop' not in sys.argv or (run / 'CAMPAIGN_STATE.json').exists() and json.loads((run / 'CAMPAIGN_STATE.json').read_text()).get('status') in ('COMPLETE', 'FAILED_INFRASTRUCTURE', 'STOPPED_P2_INCORRECT'):
            break
        time.sleep(60)
