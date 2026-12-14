# STEP12 — TSBS S3 preload, máquina D

`protocol_version = TSBS-DL-1.1` · `machine_id = D` · `cohort_scope = natural+aligned` · `deviation_ids = D1;D2*;D3;D8;D9;D11;D12;D13;D15;D16;D17` · `source_campaign = step12`

## Resumo
- **Fila de C:** 18 variantes, 18 reservadas. D reservou, carregou, enviou e teve importadas **8**: IMPORTED_OK em C e snapshot temporário apagado em D.
- **Período do laço:** de 2026-12-06T13:16:11Z a 17:38:27Z; a fila esgotou ("queue exhausted; all our variants imported").
- **Calibração D17:** Raw (H_4c07db3d50ba), 86 400 000 escritas, `load_seconds` = 1382.94 s. Não foi enviado.

## Cargas (LOAD_TIMES.json)

| Variante | Escritas | load_seconds | Digest = Step 6 | Contagem/digest por tabela | Tar (3 nós) | Estado |
|---|---|---|---|---|---|---|
| H_16b788b7a733 | 96 480 000 | 1605.11 | PASS | OK | 4.23 GB | IMPORTED_OK, snapshot apagado |
| H_182ac0f128a8 | 86 400 216 | 1382.62 | PASS | OK | 2.97 GB | IMPORTED_OK, snapshot apagado |
| H_36e89f0d48f7 | 95 040 216 | 1568.17 | PASS | OK | 4.00 GB | IMPORTED_OK, snapshot apagado |
| H_476d7d568dda | 109 440 216 | 1841.32 | PASS | OK | 4.63 GB | IMPORTED_OK, snapshot apagado |
| H_4bca45239282 | 100 800 000 | 1642.34 | PASS | OK | 3.74 GB | IMPORTED_OK, snapshot apagado |
| H_640a8a048068 | 109 440 000 | 1829.78 | PASS | OK | 4.63 GB | IMPORTED_OK, snapshot apagado |
| H_a0e61f42ad5b | 100 800 216 | 1656.82 | PASS | OK | 3.74 GB | IMPORTED_OK, snapshot apagado |
| H_d87bf4b15cf9 | 115 200 000 | 1922.66 | PASS | OK | 4.37 GB | IMPORTED_OK, snapshot apagado |
| H_4c07db3d50ba (Raw) | 86 400 000 | 1382.94 | PASS | OK | — | só calibração (D17) |

## Arquivos
- `LOAD_TIMES.json`: carga, validação e portão de disco por variante.
- `PRELOAD_STATE.json`: reserva, envio, importação e limpeza.
- `logs/`, `load_logs/`, `monitor_load_*.csv`: monitoração das cargas.
- `staging/<v>/MANIFEST.json`, `SHA256SUMS`: registro do que foi enviado. Os tars foram apagados depois do IMPORTED_OK.
- `preload_loop_D.py`, `chain_calib.sh`, `TSBS_SHARDS.json`, `DECISIONS.json`, `PROTOCOL_DEVIATIONS.md`.

Os keyspaces `v1tsbs_e12b3a_*` carregados permanecem em D.
