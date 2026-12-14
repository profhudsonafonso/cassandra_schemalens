# PROTOCOL_DEVIATIONS — step12_tpcx_S2_full_hostB (TPCX-DL-1.1, máquina B)

`protocol_version=TPCX-DL-1.1` · `machine_id=B` · `cohort_scope=NA` · `deviation_ids=D1;D2*;D4;D5;D6;D7;D11;D12;D13` ·
freeze `PROTOCOL_TPCX_DL_1_1_FREEZE.json` (hash canônico `2c1b35885eb7b9e1fef90104aa1d86eab16bc32edd1c7077e360dd5b28c01b5d`)

Os desvios são em relação ao protocolo exaustivo do Step 7. O TPCX-DL-1.1 é o TPCX-DL-1.0 do Step 10 mais as mudanças
D2* e D13 (v7, Seção 3). Os textos completos de D1, D4–D7, D11 e D12 estão em
`../step10_tpcx_S2_hostB/PROTOCOL_DEVIATIONS.md`; aqui ficam só a situação deles no Step 12 e os desvios novos. Toda
linha bruta (`runs/*/RAW_RECORDS_tpcx_dl.csv`) e toda tabela de `analysis/` trazem `protocol_version`, `machine_id`,
`cohort_scope`, `deviation_ids` e `source_campaign`.

## Desvios herdados do TPCX-DL-1.0 (inalterados)

| ID | Resumo | Efeito observado no Step 12 |
|---|---|---|
| D1 | Deadline lógico de 10 s por leitura, sobre todo o plano de consulta; CML = média de min(t, T) | nenhum timeout em 4 800 leituras (maior p99 = 327 ms) |
| D4 | Compactação e flush da keyspace medida permitidos e registrados | 25 das 40 janelas tiveram compactação, todas do grupo TS3 e todas válidas; nenhuma descartada |
| D5 | Outbox do cliente gravado em lotes (mutações idênticas) | a ingestão em ev/s não é comparável com o Step 7 |
| D6 | Semente restaurada de snapshot, com hash conferido | hash idêntico em 40/40 restaurações |
| D7 | DROP das keyspaces das execuções novas depois da auditoria e do hash | 0 arquivos restantes; no fim, nenhuma keyspace `tpcxdl_*` e nenhum snapshot |
| D11 | S2 na máquina réplica B | paridade com o Step 10; só o EPP diferia, e foi realinhado antes da campanha |
| D12 | Inferência no nível da repetição | razões por repetição com IC t |

## Desvios novos do TPCX-DL-1.1

**D2\* — Universo completo.**
- O universo tem as 12 variantes do Step 7: 9 viáveis, a referência `b_tpcx_logical_raw` e as réplicas A/A
  `h_119222012d4e_aa` e `b_tpcx_logical_raw_aa`.
- O D2 (subconjunto, sem métricas globais) deixa de valer. Regret, Ibest, Inear e Pareto são globais sobre as 9
  viáveis.
- **Justificativa:** v7, Seção 1; ter as mesmas métricas de S0/S1 em S2/S3.

**D13 — Reuso das variantes do Step 10, com âncoras.**
- O Step 12 mediu de novo 6 variantes novas e as âncoras H2 e baseline.
- H1, h_bdd6, H1-AA e baseline-AA vêm do Step 10: mesma máquina (B), mesma escala (S2), protocolo TPCX-DL-1.0 com o
  mesmo workload (`schedule_sha256 0d0ab940…`) e o mesmo deadline.
- **Regra R7:** cada âncora passa se |CML Step 12 / CML Step 10 − 1| ≤ max(piso A/A da célula, 3%) = 3%.
- **Resultado:** H2 −1,23% e baseline +0,32%; as duas passaram, então as variantes foram reusadas.
- **Justificativa:** economizar a remedição das variantes já medidas, com uma verificação de deriva declarada antes de
  medir.
- **Consequências:**
  - comparações entre campanhas usam Welch sobre o ln da CML de cada execução, porque as repetições não estão
    pareadas;
  - o regret depende do valor usado para as âncoras: o primário usa o Step 12 e a sensibilidade usa o Step 10
    (1,61% contra 2,87%).

## Não aplicáveis ao TPCx

D3, D8, D9, D10, D14, D15, D16 e D17 são do TSBS.

## Regras e decisões

- **R3:** 5 repetições.
- **R4:** QCR decrescente, depois CML crescente.
- **R6:** nenhuma latência estimada ou imputada, e o deadline não mudou.
- **R7, R9 e R10:** como congeladas no freeze 1.1.
- **Decisões do Step 12:** registradas em `../../../../DECISIONS.json`, de S12-pre-1 a B0-6.
  - A B0-5 trata da remedição com o executor 1.0 caso a R7 falhasse. Não foi usada.
- **Análise:** o script `harness/analysis_s2_full.py` é offline e não faz parte do código congelado. Nenhuma regra foi
  alterada depois de ver os dados.
- **Indicador descritivo extra:** a "ponte" pelas âncoras é sensibilidade e não altera o resultado primário.
