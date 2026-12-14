# Auditoria estatística na implementação original (Step 8D)

**Cadeia auditada:** `step07_performance/analysis/analyze7.py` → `step04_single_node/analysis/analyze.py` (`iot`, `tpcx`, `tsbs`,
`tied`, `cube_from`) → `methodology/protocolo_v1/slstats.py` (`index`, `bootstrap_mix`, `paired_ratio`, `noise_floor`, `verdict`,
`mix_metric`) → `methodology/protocolo_v1/method_eval.py` (`evaluate`).

**Script:** `stat8d.py`. Ele reexecuta o pipeline original sobre os arquivos brutos do Step 7, com B = 2000 e semente 20261124.
As views de symlinks ficam em `step08d_scientific_audit/statistics/_views`, sem tocar o Step 7.

## 1. Reprodução

**566 de 566 grandezas históricas reproduzidas exatamente** (`BOOTSTRAP_REPRODUCTION.csv`):
- os pontos e ICs da métrica de decisão de todas as variantes;
- os pisos A/A, conjuntos de empate, melhores medidos, regret, top-1, top-3, perto do melhor, retenção de Pareto, tau e DSR, nos
  10 cenários completos.

O Step 8 reutilizava o conjunto de empate do Step 7; agora ele foi recalculado a partir dos dados brutos.

## 2. Unidades estatísticas (`STATISTICAL_UNIT_INVENTORY.csv`)

| item | IoT | TPCx | TSBS |
|---|---|---|---|
| repetições | 5 | 5 | 5 |
| classes/templates | 12 | 1 (Q_READ) | 32 (16 naturais + 16 alinhados) |
| unidade pareada | (rodada, instância) | `query_index` (0–119) | rodada (0–11) |
| observações por estrato | 540–1200 | 120 | 12 |
| células duplicadas / ausentes | 0 / 0 | 0 / 0 | 0 / 0 |

`S.index` (TSBS) ordena por (rodada, latência). Isso só seria um problema com mais de uma observação por rodada. A auditoria
confirmou exatamente uma por (variante, template, repetição, rodada), então o pareamento é correto.

## 3. O que o bootstrap faz

- **Unidade de reamostragem:** observação dentro do estrato (classe/template × repetição), com reposição.
- **Pareamento:** a mesma matriz de índices é usada para todas as variantes, de modo que a variante a e a variante b recebem as
  mesmas posições (rodada, instância).
- **Estratificação:** classe × repetição. As repetições são **estratos fixos e nunca são reamostradas**: a identidade da repetição
  é mantida, mas a variância entre repetições (sessão, keyspace, estado do JVM) não entra no IC.
- **Peso das classes:** uniforme (média das médias por classe; IoT 1/12, TSBS 1/16 por coorte).
- **Peso das instâncias:** implícito, proporcional às execuções de cada instância dentro da classe.
- **IC da razão pareada:** quantis 2,5% e 97,5% de mix_a / mix_b nas 2000 réplicas.

## 4. Piso A/A (`AA_NOISE_FLOOR_AUDIT.csv`)

Piso = máximo, entre os pares A/A usados, do quantil de 95% de |ln(mix_A / mix_A')| no bootstrap.

| cenário | pares usados | observação |
|---|---|---|
| IoT | 1 de 2 | o segundo "par" do manifesto é `R3H_38939db96444` / `BASELINE_Q8_OPTIMIZED`, que **não** é A/A; `analyze.py` usa `aa_pairs[:1]`, o que é correto |
| TPCx | 2 de 2 | o piso vem do par A/A do **baseline** (`b_tpcx_logical_raw`): 11,5% em S0 e 5,5% em S1, contra 5,6% e 3,8% do par do HBench rank 1 |
| TSBS | 1 de 1 | par do HBench rank 1 (`H_b232019d3428`): 4,6% / 2,6% (natural) e 3,6% / 3,6% (alinhada) |

O piso inclui o desvio sistemático do A/A (a razão pontual A/A vai de 0,955 a 1,025), não apenas o ruído de amostragem.

## 5. Interpretação do veredito de empate

`verdict = EMPATE` se o IC da razão contém 1 **ou** se |ln(razão pontual)| < piso A/A.

- Isso estabelece **indistinguibilidade prática em relação a uma diferença A/A**, não **equivalência estatística formal**: não há
  margem de equivalência pré-declarada nem TOST. O ramo "OU" torna o critério permissivo, pois basta um dos dois.
- **Comparações múltiplas:** cada variante é comparada com o melhor (até 23 comparações no TSBS), sem correção de multiplicidade.
- **Efeito de seleção do vencedor:** o "melhor" é a menor estimativa pontual, o que o favorece (maldição do vencedor). O regret
  contra ele tende a ser superestimado, e o conjunto de empate a ser subestimado.

## 6. Sensibilidade retrospectiva (`HIERARCHICAL_SENSITIVITY.csv`; não substitui o resultado histórico)

**Método:** bootstrap pareado em dois estágios. Primeiro, as 5 repetições são reamostradas com reposição, num sorteio comum a
todas as variantes e classes; depois, as observações dentro de cada repetição sorteada. O piso A/A é recalculado sob o mesmo
esquema, com semente 20261125.

| cenário | piso hist. → hier. | empate hist. → hier. | largura do IC (×) |
|---|---|---|---|
| IoT S0–S3 | 0,8–1,5% → 1,3–2,1% | 1 → 1 | 3–7 |
| TPCx S0 | 11,5% → 28,6% | 4 → 6 (+h_6276, +h_a998) | 2,5 |
| TPCx S1 | 5,5% → 8,5% | 4 → 5 (+h_a998) | 2,2 |
| TSBS natural S0 / S1 | 4,6 / 2,6% → 5,5 / 3,5% | 24 → 24 / 22 → 23 | 1,7 / 2,6 |
| TSBS alinhada S0 / S1 | 3,6% → 6,1% | 4 → 4 | 1,6 / 2,0 |

Os ICs históricos são 1,6 a 7 vezes mais estreitos do que quando a variância entre repetições entra. Os conjuntos de empate mudam
em 3 de 10 cenários, sempre por acréscimo. A **inclusão do HBench no ruído não muda em nenhum cenário**, e o melhor medido continua
o mesmo.

## 7. Conclusão

- O resultado histórico é **reprodutível** e o pareamento está **correto**.
- Os ICs refletem variância **dentro** das repetições; a variância **entre** repetições foi omitida.
- O empate é **prático**, não formal.
- As conclusões qualitativas (IoT rank 1 = melhor; HBench equivalente ao melhor dentro do ruído em todos os cenários) sobrevivem à
  sensibilidade hierárquica. Os percentuais de piso e os ICs relatados devem ser lidos como limites inferiores da incerteza.
