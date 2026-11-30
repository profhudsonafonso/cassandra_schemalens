# STEP 7 de 8 — Avaliação de desempenho Cassandra RF3 entre escalas

> Branch `experiment/scales-tsdb-stepwise`; checkpoints locais `3ab8a50` (Steps 1–5) e `042a418` (Step 6), sem push.
> Campanha **FROZEN_SELECTION_ROBUSTNESS**: nenhuma medição retroalimenta ativação, candidatos, desenho físico, Stage 7/8 ou HBench.
> Ambiente: **SINGLE_HOST_MULTI_CONTAINER** (3 nós Cassandra 4.1.12 no mesmo host; não são hosts físicos independentes).
> S0–S3 são experimentos de **cardinalidade**, não de ocupação V20/V60 (inviáveis no contrato atual, Step 6).

## 1. Objetivo científico

Verificar se a seleção V3 congelada continua contendo implantações competitivas quando a cardinalidade dos dados cresce, com 3
nós, RF3 e LOCAL_QUORUM. Os resultados favoráveis e desfavoráveis estão todos preservados.

**Cobertura obtida** (`analysis/CAMPAIGN_COMPLETENESS.csv`):

| | S0 (controle novo) | S1 | S2 | S3 |
|---|---|---|---|---|
| IoT (6 variantes) | COMPLETE | COMPLETE | COMPLETE | COMPLETE |
| TPCx (12 variantes) | COMPLETE | COMPLETE | **FAILED_INFRASTRUCTURE** (§21) | BLOCKED_RUNTIME (decisão sua) |
| TSBS (26 variantes) | COMPLETE | COMPLETE | BLOCKED_RUNTIME (decisão sua) | BLOCKED_RUNTIME |

Todos os cenários completos têm o universo viável inteiro medido: **COMPLETE_MEASURED_UNIVERSE**. As contagens cronometradas são
as esperadas: IoT 412 200 por escala; TPCx 7 200 leituras (60 execuções × 120); TSBS 49 920 (5 × 12 × 32 × 26).

## 2. Remediação operacional

- **Git:** checkpoint do Step 6 (`042a418`, 5 368 arquivos de evidência, 39 MB, sem segredos).
- **Hashes protegidos** antes e depois (Steps 1–6 + metodologia congelada): idênticos ao final (§23).
- **Congelamento** (`manifests/PROTOCOL_FREEZE.json`), feito antes de qualquer latência do Step 7. Herda byte a byte o protocolo
  do Step 4/5: 5 repetições; IoT 10 + 60 rodadas por instância; TSBS 2 + 12; TPCx com ingestão concorrente e 2 leitores; mesmas
  sementes e agendas contrabalanceadas.
- **Diferenças declaradas:**
  - **Swap:** desligado nos contêineres.
  - **Carga:** IoT e TSBS carregados pelo carregador de memória limitada do Step 6 (equivalência 78/78), com **10 processos de
    carga**, e validação **exaustiva** de conteúdo de cada keyspace antes de medir. A política de carga é congelada
    separadamente da concorrência medida, que continua a do Step 5 (um cliente nas CPUs 8–11).
  - **Isolamento:** todas as variantes de um (benchmark, escala) carregadas juntas, depois medidas nos blocos intercalados do
    Step 5. A mesma política vale para o controle S0 novo.
- **Regras de invalidação pré-declaradas:** guarda de compactação; swap > 0; OOM; pausa de JVM > 5 s; nó fora de UN.
- **Emendas recongeladas** (`manifests/superseded/`, nenhuma muda medição):
  1. patch do driver idempotente (recursão);
  2. carregador TSBS ligado à `load_variant` congelada (recursão);
  3. monitor tolerante a reinícios.

## 3. Configuração e verificação de swap

`preflight/SWAP_PLAN.json`, `SWAP_VERIFICATION.json`, `SWAP_VERIFICATION_POST_REBOOT.json`.
- **Antes:** `MemorySwap = 12 GiB` por nó (6 GiB de RAM + 6 GiB de swap). Foi a causa das pausas de 60–90 s do Step 6.
- **Mudança autorizada:** `docker update --memory 6g --memory-swap 6g` nos 3 nós parados, depois partida sequencial. O host não foi
  alterado (`vm.swappiness = 60`; swap do host mantido).
- **Verificado no cgroup v2:** `memory.swap.max = 0` e `memory.swap.current = 0` nos 3 nós; repetido após a queda de energia
  (kernel 7.0.0-43).
- **Durante as medições:** swap de pico 0 e 0 eventos OOM onde há telemetria. Cada janela também verificou swap = 0, OOM e pausas
  > 5 s: todas aprovadas.
- **Pausa de JVM máxima registrada:** 3,2 s (IoT S3), contra 83–90 s no Step 6.

## 4. Limpeza de disco e capacidade

- **Limpeza autorizada:** o plano do Step 6 (SHA-256 `b698b1fe…`, 159 keyspaces) mais 7 keyspaces de smoke, todos verificados
  (posse, presença nos 3 nós, hashes dos `RUN.json` arquivados, 0 snapshots).
  - 166 keyspaces removidas.
  - Recuperação **medida: 126,36 GB** (`manifests/CLEANUP_LOG.json`).
  - Nenhum arquivo restou; ficaram só diretórios vazios (`manifests/CLEANUP_VERIFICATION_POST.json`).
- **Preservado:** as keyspaces dos Steps 1–5 e os datasets.
- **Capacidade:** o utilizável acima da reserva [max(20 GiB, 20%) = 201,2 GB] passou de 58,7 GB para ~185 GB. Nenhum gate de disco
  falhou; o livre mínimo ficou perto de 364 GB.

## 5. Novo controle S0 (RF3_S0_STEP07_CONTROL) × histórico (RF3_S0_STEP05_HISTORICAL)

`analysis/S0_CONTROL_COMPARISON.csv`. A comparação é só descritiva; as diferenças combinam swap desligado, outro carregador com
validação exaustiva e outra sessão/dia. Não se atribuem só ao swap.

| benchmark | razão controle/histórico (mín–máx) | melhor medido no controle | igual ao histórico? |
|---|---|---|---|
| IoT | 1,004–1,036 | TS2-U `R3H_38939db96444` 8,523 ms | sim |
| TPCx | 0,863–1,084 (piso A/A 11,5%) | `h_3f1449e05468` 3,381 ms | sim |
| TSBS natural | 0,906–0,983 (mediana 0,949) | `H_c323ce593137` 117,9 ms | não (empate amplo, §9) |

Os resultados históricos do Step 5 não foram tocados. A comparação entre escalas usa o controle novo.

## 6. Correção em grande escala

Em todo cenário houve uma porta de correção antes da medição, e todo resultado cronometrado foi conferido contra o oráculo pelo
harness. Sem nenhuma divergência:
- **IoT:** 229 instâncias × 6 variantes contra o oráculo de origem, em S0–S3. As consultas congeladas miram d_0–d_8 (população
  fixa, **limitação de carga declarada**). O IoT continua `BLOCKED_UPSTREAM_SEMANTIC_VALIDATION`.
- **TSBS:** as **96 chaves**, com as 36 de roster completo reatadas ao inventário real (400 hosts em S1), contra o `Oracle`
  independente em memória sobre a população inteira. Pré-checagem de todas as (instância, variante) em cada repetição.
  Agregações MAX/AVG, baldes, high-CPU, lastpoint, agrupamento global, ORDER BY/LIMIT e consultas de subconjunto ficam cobertos.
  Em S2/S3 o oráculo de memória limitada não foi preciso, porque esses cenários estão bloqueados.
- **TPCx:** modo smoke congelado em S0/S1/S2: sondas contra o oráculo fechado e auditoria material (≤ 50 mil eventos). A tentativa 1
  de S2 foi interrompida pela queda de energia e a tentativa 2 passou.
- **Conteúdo:** contagem e digest exaustivos de **todas** as keyspaces de IoT/TSBS antes de medir: todos PASS.

## 7. IoT por escala (média uniforme das 12 classes, ms, IC95%)

| variante | S0 | S1 | S2 | S3 |
|---|---|---|---|---|
| REF original | 10,29 [10,22–10,37] | 9,98 [9,93–10,04] | 10,42 [10,36–10,48] | 10,27 [10,20–10,33] |
| REF Q8 otimizada | 8,52 | 8,24 | 8,70 | 8,58 |
| **TS2-U `R3H_38939db96444` (HBench)** | **8,52** [8,46–8,59] | **8,26** | **8,70** | **8,52** [8,47–8,58] |
| TS2-U A/A | 8,57 | 8,28 | 8,64 | 8,52 |
| TS0 `R3H_934e5af2474c` | 11,52 | 11,57 | 11,94 | 11,81 |
| TS2-D `R3H_d2ea1974de53` | 14,12 | 14,06 | 14,75 | 14,69 |

- p99 do TS2-U: 35,8 / 37,0 / 43,7 / 43,6 ms.
- Piso A/A: 1,52 / 0,97 / 1,38 / 0,83%.
- Carga de **população fixa**: a latência fica praticamente constante com 9 → 9 000 dispositivos (razão mediana 1,00–1,04). O IoT
  testa o efeito do volume de dados no armazenamento e no cache, não consultas maiores.
- Classes (TS2-U): Q5 ≈ 23–24 ms, Q12 ≈ 18–19 ms, Q1/Q8 < 1 ms em todas as escalas (`analysis/QUERY_CLASS_RESULTS.csv`).
- Q1_I00 está na carga primária; o diagnóstico Q1 não vazio está em `IOT_CLASS_WEIGHTING` (via função do Step 4).

## 8. TPCx por escala (leitura sob ingestão, ms, IC95%)

| variante | S0 | S1 | req/leitura S0 → S1 | ingestão S0 → S1 (ev/s) |
|---|---|---|---|---|
| baseline lógico | 3,20 [3,07–3,36] | 8,67 [8,42–8,91] | 2 → 2 | 384 → 275 |
| **`h_119222012d4e` (HBench 1)** | 5,79 | **41,74** | 4 → 40 | 364 → 251 |
| **`h_3f1449e05468` (HBench 2)** | **3,38** | 8,86 | 2 → 2 | 237 → 171 |
| `h_6745757bf865` | 3,63 | 8,79 | 2 → 2 | 232 → 160 |
| `h_bdd6bbdce69f` | 3,63 | **8,75** | 2 → 2 | 234 → 176 |
| `h_977291c72920` | 3,61 | 9,21 | 2,15 | 238 → 124 |
| `h_6276d5b68197` | 3,92 | 9,77 | 2,15 | 234 → 139 |
| `h_a9983e2318a9` | 4,03 | 9,44 | 2,15 | 232 → 129 |
| `h_aba788b8e7b7` | 5,72 | 42,13 | 4 → 40 | 377 → 245 |
| `h_b4bea9150d2e` | 6,53 | 41,72 | 4,3 → 43 | 367 → 271 |
| A/A baseline / A/A `h_1192…` | 3,35 / 5,91 | 8,83 / 41,31 | | |

- **Melhor viável:** S0 `h_3f1449e05468` (regret 0); S1 `h_bdd6bbdce69f`, empatado com mais 3 no ruído. O HBench 2 (`h_3f…`)
  fica a +1,3% (**regret 1,3%**).
- Piso A/A: 11,55% (S0) e 5,54% (S1).
- **Achado:** as implantações que leem por estação (1 requisição por estação e janela: 4 → 40 requisições) ficam ~7× mais lentas
  de S0 para S1. As de 2 requisições ficam ~2,6× mais lentas. A ordem já existia em S0, mas a distância cresce com a população.
  O HBench 1 (`h_119222012d4e`) está nesse grupo lento; o HBench 2 continua entre os melhores.

## 9. TSBS natural por escala (coorte decisória, ms)

| | S0-N (40 hosts) | S1-N (400 hosts) |
|---|---|---|
| melhor viável | `H_c323ce593137` 117,9 | `H_4c07db3d50ba` 883,3 |
| faixa das 24 viáveis | 117,9–121,6 | 883,3–915,4 |
| HBench (5) | 119,5–121,4 | 894,1–903,7 |
| `series_bigint` original | 205,3 | 1 755,2 |
| empatados com o melhor (piso A/A) | 24/24 (4,61%) | 22/24 (2,64%) |
| regret do HBench | 1,37% | 1,23% |

A coorte natural é **plana**: as 24 implantações ficam dentro de ~3,5% entre si, e a escala multiplica todas por ~7,4.

## 10. TSBS alinhada por escala (ms)

| variante | S0-N | S1-N |
|---|---|---|
| **`H_4829284e27af` (HBench, melhor)** | **74,9** | **431,7** |
| `H_b232019d3428` (HBench 1) | 77,1 | 433,8 |
| `H_86ec1f5bf644` (HBench) | 75,3 | 435,4 |
| `H_b9a08f03123b` (HBench) | 76,3 | 443,4 |
| `H_a3de37f3ff0e` (HBench) | 81,1 | 473,3 |
| pior viável (`H_d0b3e35f8e02` / `H_4853a3699d99`) | 119,3 / 117,7 | 907,7 / 909,9 |
| `series_bigint` original | 200,4 | 1 657,0 |

O melhor medido está no HBench nas duas escalas (**regret 0**). Os 5 HBench ficam entre os 6 melhores em S1. Piso A/A 3,6%.

## 11. Desempenho por consulta

- **TSBS** (`analysis/TSBS_ROSTER_GROWTH.csv`, S1/S0 em todas as variantes):
  - as **12 classes de roster completo crescem ~10,2×** (7,9–10,7×), linear no número de hosts;
  - as **20 classes de subconjunto fixo** ficam em ~1,06× (0,93–1,12×).
  - Distinção explícita entre consultas de população fixa e de população inteira.
- **IoT:** todas as classes ficam constantes (população fixa).
- **TPCx:** o custo de leitura cresce com o número de estações no roster de cada sonda (requisições por estação).

## 12. Vazão

`analysis/THROUGHPUT_BY_SCALE.csv`.
- **TPCx** (ingestão síncrona congelada com outbox, eventos/s), de S0 para S1:
  - de uma tabela: 364–390 → 245–305;
  - de duas tabelas: 232–238 → 124–176.
  - No smoke de S2 (200 estações): 83–130 eventos/s.
- **Carga operacional** (não é resultado de benchmark; 10 processos):
  - IoT S3: 27 M escritas em 389 s (REF), 54 M em 806 s (TS0);
  - TSBS S1: 0,86–1,2 M escritas em 20–35 s por variante.

## 13. Armazenamento

`analysis/STORAGE_BY_SCALE.csv`: bytes vivos e físicos de cada keyspace medida após a carga e o flush. Coerentes com a calibração
do Step 6 (crescimento linear, REF/TS2-U IoT ≈ 1,11 GB agregados em S3). O armazenamento medido no Step 6 continua sendo a
referência de capacidade.

## 14. Impacto de partições grandes

`analysis/PARTITION_PRESSURE_RESULTS.csv`.
- **Até S1 nenhuma tabela TPCx passa de 10,1 MB por partição**, e o efeito de latência vem do número de requisições, não do tamanho
  da partição.
- As partições de 269–322 MB do Step 6 só aparecem em S2/S3, que não foram medidos: S2 falhou pela incompatibilidade do guarda (§21)
  e S3 está bloqueado. **O impacto em latência das partições grandes continua não medido.** Isso é registrado, não presumido.

## 15. Cruzamentos de desempenho

`analysis/RANK_CHANGES_BY_SCALE.csv`. Cruzamento material = inversão de ordem com diferença acima do piso A/A nas duas escalas.
- **Nenhum cruzamento material** em IoT (S0–S3), TPCx (S0–S1), TSBS natural ou alinhada (S0–S1).
- τ de Kendall frente ao S0: IoT 1,00 em todas as escalas; TPCx S1 0,556 (|Δrank| máx. 2); TSBS alinhada 0,899 (máx. 3).
- TSBS natural: −0,24 (máx. 22), por reordenação **dentro do empate** (22–24 no ruído), sem significado material.

## 16. DSR e regret

| benchmark | DSR | regret S0 | S1 | S2 | S3 |
|---|---|---|---|---|---|
| IoT | 0,667 | 0 | 0 | 0 | 0 |
| TPCx | 0,778 | 0 | 0,013 | — | — |
| TSBS natural | 0,792 | 0,014 | 0,012 | — | — |
| TSBS alinhada | 0,792 | 0 | 0 | — | — |

DSR (Design-Space Reduction) é estrutural e constante; **não** prova preservação. A preservação vem do regret e dos critérios abaixo.

| critério | IoT S0–S3 | TPCx S0 / S1 | TSBS nat. S0 / S1 | TSBS alin. S0 / S1 |
|---|---|---|---|---|
| Top-1 estrito | sim | não / não | não / não | não / não |
| Top-1 no ruído | sim | não / não | sim / sim | sim / sim |
| Top-3 | sim | sim / sim | sim / sim | sim / sim |
| near-best 5% | sim | sim / sim | sim / sim | sim / sim |

**DStR** (Decision Stability Rate, S0 → Sk) = **1,00** nos 6 pares comparáveis. A identidade do melhor medido é preservada no IoT e
no TSBS alinhado; muda no TPCx e no TSBS natural, entre empatados.

## 17. Retenção de Pareto

`analysis/PARETO_BY_SCALE.csv` (eixos: leitura, armazenamento, escrita).

| | S0 | S1 |
|---|---|---|
| IoT | 0,50 | 1,00 (S2 e S3 também 1,00) |
| TPCx | 0,50 | 0,40 |
| TSBS natural | 0,00 | 0,00 |
| TSBS alinhada | 0,57 | 0,60 |

## 18. Estabilidade de ranking

Veja o §15. A ordem é estável onde há separação real (IoT, TSBS alinhada, os grupos de requisições do TPCx). No TSBS natural a ordem
é instável porque a coorte é plana.

## 19. Comparações com baselines externos (separadas do oráculo interno)

- **IoT:** TS2-U contra a REF original fica em 0,83× em todas as escalas (mais rápido); contra a REF Q8 otimizada fica entre 0,994 e
  1,001 (**empate**).
- **TSBS:** o HBench rank 1 contra o `series_bigint` original fica em 0,591 (S0) e 0,509 (S1) na coorte natural, e em 0,385 / 0,262
  na alinhada. A vantagem **aumenta** com a escala.
- **TPCx:** o baseline lógico fica empatado com as melhores implantações de 2 requisições (3,20 / 8,67 ms) e tem a maior vazão de
  ingestão.

## 20. Incerteza A/A

`analysis/AA_NOISE_BY_SCALE.csv`.
- **Pisos:** IoT 0,83–1,52%; TPCx 11,55% (S0) e 5,54% (S1); TSBS natural 4,61 / 2,64%; alinhada 3,60 / 3,58%.
- **Bootstrap:** pareado e estratificado (B = 2000), respeitando as unidades experimentais.
- **Comparações entre escalas:** não são pareadas.

## 21. Cenários que falharam ou foram bloqueados

- **TPCx S2 — `FAILED_INFRASTRUCTURE`** (`manifests/TPCX_S2_FINDING.json`).
  - A ingestão medida do baseline lógico (300 mil eventos × ~1 KB numa tabela) gera **uma compactação STCS por nó dentro da
    própria keyspace medida** durante a janela.
  - O guarda congelado (sem compactação na keyspace medida) reprovou as 3 tentativas. Todas as checagens de infraestrutura passaram.
  - Em S0/S1 o volume não dispara compactação.
  - **Achado:** a partir de S2, o protocolo TPCx congelado não produz janelas válidas para desenhos de tabela única com ingestão
    grande; a compactação passa a fazer parte da carga medida.
  - Você decidiu registrar como achado sem mudar a regra depois de ver o resultado. As leituras parciais **não** são usadas.
- **TPCx S3 — `BLOCKED_RUNTIME`:** ~62 h estimadas e ~88 GB de outbox (decisão sua).
- **TSBS S2/S3 — `BLOCKED_RUNTIME`:** limite inferior de ~127 h e ~1 270 h; as consultas de roster completo crescem linearmente com
  os hosts (decisão sua; S1 sozinho levou 19,8 h).
- **Tentativas falhas preservadas:**
  - TSBS S0, correção tentativas 1–2 (recursão, antes de medir);
  - TPCx S2, correção tentativa 1 (queda de energia; `run1_INTERRUPTION.json`).

## 22. Limitações experimentais

- Host único; topologia e replicação estão confundidas (herdado do Step 5).
- IoT de população fixa; TPCx é adaptação de pesquisa (sem o kit oficial); IoT `BLOCKED_UPSTREAM_SEMANTIC_VALIDATION`.
- O carregador do controle S0 difere do Step 5 (declarado).
- Page cache do SO não é descartado entre repetições.
- **Lacunas de telemetria:** o monitor caiu no primeiro reinício a frio em IoT S0, TPCx S0 e na correção de TPCx S0, e numa
  leitura transitória do cgroup (`memory.max = max`) em TSBS S1 (6 985 amostras gravadas antes).
  - Nesses trechos faltam page cache, faltas maiores, compactações pendentes e rede.
  - As checagens pré-declaradas por janela (swap, OOM, pausas, UN) rodaram e passaram em todas as janelas; os resultados foram
    mantidos.
- Uma janela TSBS S1 (rep 1) foi descartada pelo guarda (amostra de compactação ativa em n3) e repetida, como no protocolo.
- O impacto das partições grandes do TPCx continua não medido (§14).

## 23. Integridade dos artefatos protegidos

- **Snapshot antes e depois** (`manifests/PROTECTED_HASHES_{BEFORE,AFTER}.json`; metodologia congelada + evidência dos Steps 1–6):
  **idêntico**.
- **Incidente registrado** (`manifests/STEP05_EVIDENCE_INCIDENT_STEP7.json`):
  - o adaptador do Step 5 reutilizado chamava `cluster_ctl.verify()`, que reescreveu 13 arquivos de evidência do Step 5 (snapshots
    `nodetool` e o histórico de validação);
  - os originais exatos foram **restaurados do git** (`3ab8a50`, proveniência estabelecida);
  - as 30 verificações (todas PASS) foram arquivadas como evidência do Step 7.
- **Testes:**
  - Step 7: **16/16** (9 unitários + 7 de **integração** sobre evidência real do cluster).
  - Steps 2–6: 72/72.
  - Step 1: 11/12 (o teste histórico ao vivo continua falhando pelos contêineres autorizados; revalidado no Step 6).

## 24. Prontidão para o Step 8

Medido e completo:
- IoT S0–S3;
- TPCx S0–S1;
- TSBS S0–S1, coortes natural e alinhada.

Não medido:
- TPCx S2 falhou por incompatibilidade do guarda congelado; S3 está bloqueado.
- TSBS S2/S3 estão bloqueados por tempo de execução.

Os resultados entre escalas mostram:
- **regret ≤ 1,4%** e **DStR = 1,00** em todos os cenários completos;
- **nenhum cruzamento material**;
- **crescimento linear das consultas de população inteira** (TSBS) e das leituras por estação (TPCx), com a ordem relativa
  preservada.

Pendências para o artigo:
- o TPCx S2+ só pode ser medido com uma decisão explícita sobre o guarda de compactação;
- as escalas maiores do TSBS exigem um protocolo comum revisado.

**Step 7: conclusão PARCIAL.** Os 87,5% exigem todos os portões obrigatórios aprovados; TPCx S2 falhou e TPCx S3 e TSBS S2/S3
foram bloqueados (por decisão sua). Aguardando autorização explícita para o Step 8.
