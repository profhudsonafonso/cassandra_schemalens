# PROTOCOL_DEVIATIONS — step12_tpcx_S3_full_hostD (máquina D)

`protocol_version = TPCX-DL-1.1` · `machine_id = D` · `cohort_scope = NA` · `deviation_ids = D1;D2*;D4;D5;D6;D7;D11;D12;D13`

Freeze canônico: `2c1b35885eb7b9e1fef90104aa1d86eab16bc32edd1c7077e360dd5b28c01b5d`. Congelado em B em 2026-12-05T15:52Z e conferido com `freeze_bundle.py verify` antes de cada etapa.

## 1. Desvios em relação ao protocolo do Step 7 (Seção 3 do v7 e do v6)

| ID | Mudança | Aplica-se? | Nesta pasta |
|---|---|---|---|
| D1 | Deadline lógico de 10 s por consulta, com censura; métricas QCR, TR, CML e quantis limitados | **Sim** | TR = 0 % nas 4800 leituras: a censura não foi acionada. |
| D2* | Universo completo (9 implantações viáveis + baseline externo); D2 deixa de valer | **Sim** | Métricas globais R9/R10 calculadas (`T10`, `T11`, `T13`). |
| D3 | Rodadas TSBS | Não | — |
| D4 | Compactação e flush da keyspace medida permitidos e registrados | **Sim** | 40/40 janelas com compactação ativa (`T2`, `T4`). |
| D5 | Outbox em lotes, com mutações idênticas | **Sim** | Outboxes `.sqlite.gz` mantidos na máquina D, nunca apagados (fora do pacote por tamanho: 5,1 GB). |
| D6 | Semente restaurada de snapshot por variante, com hash | **Sim** | `restore_identical_all = True` em todas as 40 execuções. |
| D7 | DROP das keyspaces das execuções novas, depois do hash e da auditoria | **Sim** | Só as keyspaces `tpcxdl_06c7_*` desta campanha. |
| D8–D10, D14–D17 | Regras do TSBS | Não | — |
| D11 | S3 medido na máquina D (réplica) | **Sim** | Paridade crítica OK contra A e contra o Step 10 de D (`ENV_PARITY_REPORT.md`, `ENV_FINGERPRINT_STEP12_VS_STEP10.md`). |
| D12 | Inferência principal no nível da repetição | **Sim** | IC bootstrap das reps; empate R9 por IC t da razão (pareado por rep, ou Welch entre campanhas). |
| D13 | Reuso das variantes do Step 10 (mesma máquina, escala e protocolo), com 2 âncoras medidas de novo (R7) | **Sim** | R7 passou (H2 0,24 %, baseline 0,44 %, limite 3 %). Reusadas: h_119222012d4e, h_bdd6bbdce69f, h_119222012d4e_aa e b_tpcx_logical_raw_aa (`source_campaign = step10`, `protocol_version = TPCX-DL-1.0` nas linhas dessas variantes). |

## 2. Adaptações de ambiente da máquina D (não alteram o protocolo congelado; ver `DECISIONS.json`)

| Decisão | Adaptação | Efeito |
|---|---|---|
| S12-pre-2 | Host reiniciado em 2026-12-04; nós reiniciados com `docker start`, configuração idêntica à cápsula | Nenhum |
| S12-pre-5 | Docker snap mantido em 29.8.0 (hold), igual ao Step 10 | Mantém a paridade com o Step 10 |
| S12-D0-2 | Plugin pytest para o caminho da cápsula; `run_tpcx_dl_D.py` e `monitor_html_D.py` redirecionam só `shutil.disk_usage('/var/lib/docker')` para o diretório do Docker snap | Nenhum: código congelado intacto, portão de disco ativo |
| S12-D1-1 | `--freeze` recebe o hash canônico (o executor só grava o valor no campo `freeze_sha256`) | Nenhum |
| S12-D2-1 | Quantil t por função beta incompleta própria (sem scipy), conferido com valores tabelados | Nenhum |

## 3. Paradas P1–P4

Nenhuma ocorreu:
- **P1:** sem diferença crítica de ambiente.
- **P2:** testes 28/28, integração PASS e corretude 8/8.
- **P3:** projeção de 6,88 h, contra 60 h.
- **P4:** rotas D→A e D→C OK.

A rota D→B não está na lista do v7 (B busca o pacote de D pela rota B↔D).
