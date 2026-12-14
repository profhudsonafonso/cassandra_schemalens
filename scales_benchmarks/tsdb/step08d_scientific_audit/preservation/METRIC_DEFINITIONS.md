# Definições das métricas de preservação (Step 8D)

Fonte do código: `methodology/protocolo_v1/method_eval.py` (`evaluate`), `step07_performance/analysis/analyze7.py` (DStR, `CRIT`) e
`step08_final_analysis/statistical_analysis/preservation8.py`. As definições históricas **não foram alteradas**.

## Métricas históricas (mantidas)

| métrica | definição exata no código | observação |
|---|---|---|
| DSR (Design-Space Reduction) | `1 - |HBench| / |H|` (`reduction`) | estrutural; constante entre escalas; **não** mede desempenho |
| acurácia do rank 1 analítico | `hb[0] == best` (`top1_strict`) | o Step 7 a chamou de "Top-1 estrito" (correção de nome feita no Step 8) |
| rank 1 dentro do ruído | `hb[0] in tied_with_best` (`top1_within_noise`) | `tied_with_best` vem do bootstrap pareado + piso A/A |
| top-3 | `best in hb[:3] or set(hb[:3]) & tied` (`top3`) | usa os **três primeiros membros do HBench na ordem congelada** (desempate crescente dentro do conjunto selecionado); com \|HBench\| < 3 usa todos (IoT 1, TPCx 2) |
| perto do melhor 5% | algum membro do HBench com leitura ≤ 1,05 × melhor | |
| regret (histórico) | `min(read[h] for h in HBench) / read[best] - 1` | **regret empírico do HBench**: escolhe o melhor membro **depois** de medir todos |
| retenção de Pareto | `|front ∩ HBench| / |front|` | front estrito com leitura, armazenamento e escrita minimizados |
| tau de Kendall | tau-b entre o escore de desempate e a leitura medida, em todo o espaço viável | ver `SELECTOR_RANKING_PROVENANCE.md` |
| DStR S0→Sk | fração dos 4 critérios `top1_strict`, `top1_within_noise`, `top3`, `near_best_5pct` com o **mesmo valor booleano** em S0 e Sk | |

**DStR mede indicadores booleanos inalterados, inclusive resultados negativos persistentes.** Exemplo: no TPCx, a acurácia do
rank 1 e o rank 1 dentro do ruído são falsos em S0 **e** em S1, e contam como estáveis. Assim, o DStR = 1,00 do TPCx e do
TSBS natural significa "nenhum critério mudou", não "todos os critérios foram satisfeitos". A **inclusão estrita do melhor** não é
um dos quatro critérios históricos. A coluna `DStR_criteria_stable_because_persistently_false` de
`PRESERVATION_COMPLEMENTARY.csv` lista, para cada par, os critérios que são estáveis apenas por serem falsos nas duas escalas.

## Indicadores complementares (novos, descritivos, só nas escalas medidas)

| indicador | definição | escalas |
|---|---|---|
| preservação estrita do melhor entre escalas | fração das escalas medidas em que o melhor medido ∈ HBench | IoT S0–S3; TPCx e TSBS S0–S1 |
| preservação do perto do melhor entre escalas | fração das escalas medidas com `near_best_5pct` verdadeiro | idem |
| inclusão do melhor baseada no A/A | fração das escalas medidas em que HBench ∩ conjunto de empate ≠ ∅ | idem |
| pior regret observado | máximo do regret empírico do HBench nas escalas medidas | idem |
| regret do rank 1 analítico | `read[hb[0]] / read[best] - 1` | todas as escalas medidas (`ANALYTICAL_RANK1_REGRET.csv`) |

Escalas não medidas (TPCx S2/S3, TSBS S2/S3) **não** entram em nenhum indicador e não são imputadas.

## Verificações de proveniência (`PROVENANCE_CHECKS.json`, todas verdadeiras)

- universo H = `complete_ids` de `06_complete_deployments.json` (3, 9 e 24 implantações);
- nenhum baseline externo nem réplica A/A no espaço;
- HBench = `hbench_v3_ranked` pré-registrado, na ordem de desempate crescente dentro do conjunto selecionado;
- empates exatos na métrica de decisão: 0 em todos os cenários;
- empates exatos no escore de desempate: 2 pares no TPCx (`h_6745757bf865` = `h_bdd6bbdce69f` = 1,40338; `h_6276d5b68197` =
  `h_a9983e2318a9` = 1,41838). Nenhum deles está no HBench, então os empates não afetam a ordem do HBench. Afetam apenas o tau
  (tratado pelo tau-b).
