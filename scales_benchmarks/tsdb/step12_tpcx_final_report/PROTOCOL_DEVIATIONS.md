# PROTOCOL_DEVIATIONS — step12_tpcx_final_report (TPCX-DL-1.1, relatório final do TPCx, montado em B)

`protocol_version=TPCX-DL-1.1` · `machine_id`: B (S2), D (S3) · `cohort_scope=NA` ·
`deviation_ids=D1;D2*;D4;D5;D6;D7;D11;D12;D13` · freeze `2c1b35885eb7b9e1fef90104aa1d86eab16bc32edd1c7077e360dd5b28c01b5d`

Esta pasta só contém análise offline. Nenhuma medição foi feita aqui. Os desvios das medições estão descritos em:
- `../step12_tpcx_S2_full_hostB/PROTOCOL_DEVIATIONS.md` (S2, máquina B);
- `inputs/hostD/step12_tpcx_S3_full_hostD/PROTOCOL_DEVIATIONS.md` (S3, máquina D).

| ID | Resumo | S2 (B) | S3 (D) |
|---|---|---|---|
| D1 | Deadline lógico de 10 s, CML com censura | 0 timeouts | 0 timeouts |
| D2* | Universo completo (9 viáveis + referência + 2 réplicas A/A), no lugar do subconjunto do D2 | sim | sim |
| D4 | Compactação e flush registrados, sem descartar janelas | 25/40 janelas com compactação | 40/40 |
| D5 | Outbox em lotes | sim | sim |
| D6 | Semente restaurada de snapshot, com hash | idêntica em 40/40 | idêntica em 40/40 |
| D7 | DROP das keyspaces novas depois da auditoria | sim | sim |
| D11 | Máquina réplica | B | D |
| D12 | Inferência no nível da repetição | sim | sim |
| D13 | Reuso do Step 10 com âncoras (R7) | passou (−1,23%, +0,32%) | passou (+0,24%, +0,44%) |

## Decisões de análise desta pasta (sem mudar regras congeladas)

1. **Recomputação independente.** As duas células foram recalculadas com as mesmas funções (`harness/final_tpcx.py`).
   O S3 coincide com o relatório de D. A tolerância de escrita dá 3,07% aqui (regra do Step 8) contra 3,22% em D, sem
   efeito nos conjuntos de Pareto.
2. **Top-3.** O freeze 1.1 define top-3 como algum membro do HBench entre os 3 melhores pela R4, e essa é a definição
   primária. O critério histórico do Step 7/8D (`method_eval.top3`) também é relatado, para comparar com S0/S1.
3. **Indicadores descritivos extras** (não congelados): sensibilidade de Pareto com 2 objetivos, regret do rank 1
   analítico e DStR S0→Sk.
4. **Pacote de D.** A rota D→B falha por chave de host, então B buscou o pacote pela rota B→D (v7, Seção 7). O hash do
   pacote e o SHA256SUMS interno foram conferidos.
5. **Dados brutos do Step 10 S3.** Foram copiados de D, só para leitura, para a recomputação. O sha256 é igual ao dos
   arquivos em D.
6. **Trechos atuais do `ARTICLE_UPDATES_TPCX.md`.** Vêm da seção revisada do Step 8D (máquina A), copiada para
   `inputs/article_sources/`. Os manuscritos não estão em B nem em A.
