# STEP 9 — Plano de execução experimental (proposta; nada foi executado)

> Plano baseado em evidência para os cenários incompletos: TPCx S2 (FAILED_INFRASTRUCTURE), TPCx S3, TSBS S2-N e S3-N
> (BLOCKED_RUNTIME).
> **Fontes:** `STEP09_RUNTIME_DECOMPOSITION.csv` (medido e derivado), `STEP09_OPTIMIZATION_OPTIONS.csv` e
> `STEP09_V20_V60_REASSESSMENT.md`.
> **Rótulos:** tempos marcados com ~ são **ESTIMATIVAS**. As do TSBS foram calibradas por 1,36, porque o modelo do Step 8 previu
> 14,6 h para o S1-N e o medido foi 19,8 h.
> **Restrições:** nenhuma campanha começa sem autorização explícita, fase a fase. O universo congelado completo é mantido em todas
> as fases, e a seleção do SchemaLens não muda.

## 1. Onde o tempo foi gasto (medido)

| cenário | parede | maior componente | segundo | observação |
|---|---|---|---|---|
| TPCx S0 benchmark | 0,65 h | resíduo não cronometrado 0,30 h (auditoria, flushes, gates) | ingestão 0,17 h | |
| TPCx S1 benchmark | 4,0 h | **ingestão síncrona 2,83 h (71%)** | carga semente 0,69 h | 120 leituras concorrentes: 0,04 h |
| TPCx S2 correctness (run2) | 3,2 h | **carga semente 2,34 h** | ingestão 0,75 h | run1 perdida (queda de energia) |
| TPCx S2 benchmark (falha) | 4,0 h | **tentativas descartadas 1,92 h** + ingestão aceita 1,27 h | resíduo 0,52 h | 1 compactação STCS por nó na janela do baseline, 3 vezes |
| TSBS S0 benchmark | 2,5 h | consultas medidas 1,57 h (63%) | pré-checagem do oráculo ~0,39 h (est.) | |
| TSBS S1 benchmark | 19,8 h | **consultas medidas 11,4 h (58%)** | pré-checagem ~2,85 h (est.) + overhead do cliente 2,65 h (derivado) + aquecimento ~1,90 h (est.) | carga 0,20 h; reinícios 0,17 h |

**Gargalos medidos:**
- TPCx: ingestão síncrona por evento com commit no outbox SQLite (~130 ev/s em S2, contra ~280 em S1).
- TPCx S2: carga semente de 288–601 s por janela.
- TPCx S2: falha do guard de compactação.
- TSBS: o tempo de consulta cresce com a população (templates de roster completo ×8–11 por 10× hosts).

**Hipóteses ainda não medidas isoladamente:**
- a queda de ingestão S1 → S2 vem do acúmulo de keyspaces (60 por execução, sem DROP) e da compactação;
- a comparação com o oráculo em Python domina o overhead do cliente (está dentro do resíduo; nunca foi cronometrada separadamente).

## 2. Fases propostas

| fase | conteúdo | Cassandra? | muda protocolo? | duração | disco | portão para seguir |
|---|---|---|---|---|---|---|
| **0** | implementação offline: O2 (pós-processamento do outbox com hash), O3 (oráculo TSBS limitado em memória), telemetria de compactação para o V2 e cronômetros por fase (oráculo, auditoria, flush) | não | não | ~3–5 dias de desenvolvimento | — | respostas byte a byte idênticas ao oráculo congelado em S0–S2; testes |
| **1a** | validação prospectiva TPCx V2 em S0 (1 execução completa, 60 janelas) | sim | sim (admissão) | ~1 h | <1 GB | ranking, tau e conjunto de empate iguais ao V1 S0 dentro do piso A/A |
| **1b** | validação prospectiva TSBS k = 6 em S1-N | sim | sim (rodadas) | ~12 h | ~35 GB | tau ≥ 0,8 frente ao S1-N completo; conjunto de empate contém o melhor; regret ≤ piso |
| **2** | **TPCx S2 com V2** (universo completo, 5 repetições) | sim | sim (V2) | **~50–60 h** | ~35 GB de outbox (≈1 GB com O2) + keyspaces ~4 GB/nó | janelas com covariável de compactação registrada; ≥ 95% válidas |
| **3** | **TSBS S2-N**: k = 6 (~116 h) ou completo k = 12 (~191 h) | sim | k = 6: sim | **~116 h / ~191 h** | universo ~3,5 GB/nó + carga | fase 1b aprovada (para k = 6) |
| **4** | TPCx S3 com V2 | sim | sim | ~180–280 h | outbox ~88 GB (≈1–2 GB com O2) | fase 2 completa; preferível em host independente |
| **5** | TSBS S3-N | — | — | k = 3: ~790 h; k = 6: ~1170 h | universo ~35 GB/nó; carga ~15 h | **não recomendado neste host**; manter STORAGE_ONLY ou executar em hosts independentes (O7) com O3 + O5a |
| — | V20/V60 | não | — | — | — | inviável com crescimento real (contrato e universo co-residente); a alternativa "ocupação do universo" com quotas exige autorização separada |

**Sequência recomendada neste host:** 0 → 1a → 2 → 1b → 3. Total de máquina estimado: ~1 + 55 + 12 + 116 ≈ **~185 h (~8 dias)**,
mais ~10% de margem para retomadas.

**Com dois hosts independentes (O7):** fase 2 e fase 3 em paralelo, cerca de **5 dias** de relógio. Exige repetir o controle S0
em cada host novo.

## 3. Decisões que dependem de você

1. **Protocolo do TPCx S2:** autorizar a mudança para o V2 (compactação como covariável)? Sem isso, o TPCx S2/S3 é inexecutável pelo
   protocolo congelado.
2. **TSBS S2-N:** completo (~191 h) ou k = 6 (~116 h, mais ~12 h de validação prospectiva)?
3. **Outboxes (O2):** autorizar compressão ou remoção dos outboxes após hash e auditoria? Recomendado para o TPCx S3.
4. **Desenvolvimento da fase 0** (sem Cassandra): O3, O2 e cronômetros por fase.
5. **TSBS S3 e TPCx S3:** manter STORAGE_ONLY (recomendado neste host) ou providenciar hosts independentes?
6. **Opcional O5a:** tirar a comparação com o oráculo do laço cronometrado. Muda a composição da janela, mas não a medição de cada
   execução; exige revalidar o S0.

## 4. Riscos

- **Quedas de energia:** a retomada por execução já existe, mas uma janela interrompida é descartada.
- **TPCx S3:** partições de 269–322 MB podem estourar o timeout de 30 s, e `COUNT(*)` na auditoria pode estourá-lo também; isso
  seria registrado como `FAILED_INFRASTRUCTURE` da janela.
- **Deriva de ambiente entre dias:** o controle S0 já mostrou razões de 0,86–1,08 entre o Step 5 e o Step 7. Novas escalas devem
  incluir uma repetição de controle S0 no mesmo período.
- **Disco:** o filesystem já está ~64% ocupado. TSBS S3 junto com TPCx S3 sem O2 excederia o espaço utilizável acima da reserva
  (163 GB).
