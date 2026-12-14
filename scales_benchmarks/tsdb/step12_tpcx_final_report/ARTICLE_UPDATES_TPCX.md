# ARTICLE_UPDATES_TPCX — alterações numeradas para o artigo IS (EN) e para o artigo em português

`protocol_version=TPCX-DL-1.1` (S2/S3) · `machine_id`: B (S2), D (S3) · `deviation_ids=D1;D2*;D4;D5;D6;D7;D11;D12;D13`

> Relatório final do TPCx. Pendente: TSBS (S2 em A, S3 em C); a consolidação final será feita pela máquina A.
> As alterações abaixo cobrem só o TPCx-IoT. As do TSBS e a revisão conjunta de RQ3/RQ4 entram na consolidação de A
> (`ARTICLE_UPDATES_IS.md` e `ARTICLE_UPDATES_PT.md`, Step 13).

**De onde vem o "trecho atual".**
- Os manuscritos (o artigo IS e o `schemalens_cassandra_artigo (2).pdf`) não estão nas máquinas B nem A.
- Os trechos atuais citados abaixo vêm, literalmente, da seção de resultados revisada do Step 8D. Ela foi gerada na
  máquina A como texto para os artigos: `step08d_scientific_audit/publication/schemalens_tsdb_revised_EN.tex` (artigo
  IS) e `..._PT.tex` (artigo em português). As cópias, conferidas por sha256, estão em `inputs/article_sources/`.
- Para a linha da Tabela 6 e para RQ3/RQ4, cujo texto não está nesses arquivos, o "trecho atual" indica onde inserir.
  A máquina A deve conferir contra o manuscrito na consolidação.

---

## Parte A — Artigo IS (inglês)

### A1. Tabela 6: linhas do TPCx-IoT

**Trecho atual (estrutura das linhas S0/S1, Step 7):**
```
TPCx-IoT & S0 & 9 & 2 & 77.8\% & 0.00\% & yes & yes & yes & no & 0.50 \\
TPCx-IoT & S1 & 9 & 2 & 77.8\% & 1.30\% & no  & yes & yes & no & 0.40 \\
```
(Colunas: universo, |HBench|, DSR, regret, Ibest, Ibest (A/A), Inear, rank 1 no empate, retenção de Pareto. As
linhas de S2/S3 do TPCx-IoT não existem: o cenário estava como FAILED_INFRASTRUCTURE / BLOCKED_RUNTIME.)

**Texto novo:**
```
TPCx-IoT & S0  & 9 & 2 & 77.8\% & 0.00\% & yes & yes & yes & no & 0.50 \\
TPCx-IoT & S1  & 9 & 2 & 77.8\% & 1.30\% & no  & yes & yes & no & 0.40 \\
TPCx-IoT & S2$^\dagger$ & 9 & 2 & 77.8\% & 1.61\% & no  & yes & yes & no & 0.29 \\
TPCx-IoT & S3$^\dagger$ & 9 & 2 & 77.8\% & 0.16\% & no  & yes & yes & no & 0.67 \\
```
Nota da tabela a acrescentar:
> $^\dagger$TPCX-DL-1.1: 10 s logical deadline, CML = mean of $\min(t,T)$, repetition-level tie test (95\% t interval of
> the CML ratio to the best); S2 measured on machine B and S3 on machine D (replicas of A); Step 10 variants reused after
> a two-anchor drift check (R7, all anchors within 1.3\%). No read reached the deadline (QCR = 100\%). A/A floors:
> 2.4\% (S2), 1.85\% (S3).

### A2. Cobertura (Section "Experimental configuration and coverage")

**Trecho atual:**
> Eight scenarios are complete measured universes. TPCx S2 failed (infrastructure) and TPCx S3, TSBS S2-N and S3-N were
> blocked by runtime; for these four only Step 6 storage exists. The original performance campaign is therefore partial.

**Texto novo:**
> Eight scenarios are complete measured universes under the exhaustive Step 7 protocol. TPCx S2 failed (infrastructure)
> and TPCx S3 was blocked by runtime in that campaign. Both were later measured as complete universes under the deadline
> protocol TPCX-DL-1.1 (S2 on machine B, S3 on machine D; 40 windows each, 4\,800 reads, all correct, none censored).
> TSBS S2-N and S3-N are reported separately (pending).

Na tabela `tab:8d-cov`, trocar as linhas:
```
TPCx & S2 & FAILED\_INFRASTRUCTURE & 0 & STORAGE\_ONLY \\
TPCx & S3 & BLOCKED\_RUNTIME & 0 & STORAGE\_ONLY \\
```
por:
```
TPCx & S2 & COMPLETE\_MEASURED\_UNIVERSE (TPCX-DL-1.1, B) & 4\,800 & deadline protocol \\
TPCx & S3 & COMPLETE\_MEASURED\_UNIVERSE (TPCX-DL-1.1, D) & 4\,800 & deadline protocol \\
```

### A3. Métricas internas (tabelas `tab:8d-pres` e `tab:8d-presc`)

**Trecho atual (linhas TPCx):**
```
tpcx & S0 & yes & no & yes & yes & 0.00\% & n/a \\
tpcx & S1 & no & no & yes & yes & 1.30\% & 1.00 \\
...
tpcx & S0, S1 & 0.50 & 1.00 & 1.00 & 1.30\% \\
```

**Texto novo:**
```
tpcx & S0 & yes & no & yes & yes & 0.00\% & n/a \\
tpcx & S1 & no & no & yes & yes & 1.30\% & 1.00 \\
tpcx & S2$^\dagger$ & no & no & yes & yes & 1.61\% & 1.00 \\
tpcx & S3$^\dagger$ & no & no & yes & yes & 0.16\% & 1.00 \\
...
tpcx & S0, S1, S2$^\dagger$, S3$^\dagger$ & 0.25 & 1.00 & 1.00 & 1.61\% \\
```
O DStR usa os critérios históricos (o top-3 histórico é "sim" em S2/S3). "strict best pres." = 1/4: só S0 tem o melhor
no HBench.

### A4. Pareto (tabela `tab:8d-par`)

**Trecho atual:**
```
tpcx & S0 & 0.50 & 0.33 & 0.22--0.50 \\
tpcx & S1 & 0.40 & 0.33 & 0.25--0.40 \\
```

**Texto novo** (acrescentar; a faixa k = 0,5–2 não foi calculada para S2/S3):
```
tpcx & S2$^\dagger$ & 0.29 & 0.29 & n/c \\
tpcx & S3$^\dagger$ & 0.67 & 0.33 & n/c \\
```

### A5. Subseção de larga escala (Section "Analytical rank 1 versus empirical HBench selection" + novo parágrafo)

**Trecho atual:**
> A user who follows the pre-benchmark order alone obtains the analytical rank-1 regret: zero in IoT, 71.4\% and 377.1\%
> in TPCx, 2.9\% in TSBS natural at S0. The empirical HBench regret stays at or below 1.4\%, which requires measuring
> every HBench member.

**Texto novo:**
> A user who follows the pre-benchmark order alone obtains the analytical rank-1 regret: zero in IoT, 71.4\%, 377.1\%,
> 643\% and 670\% in TPCx at S0–S3, and 2.9\% in TSBS natural at S0. The empirical HBench regret stays at or below 1.6\%
> at every TPCx scale, which requires measuring both HBench members.

**Parágrafo novo** (depois do anterior, ou na subseção de larga escala do artigo):
> *TPCx-IoT at S2 and S3 (complete universe, deadline protocol).* With the nine viable deployments measured at S2
> (machine B) and S3 (machine D) under TPCX-DL-1.1, the second HBench member (h\_3f1449e05468) is statistically tied with
> the measured best at both scales (Ibest (A/A) = yes) and within 5\% of it (Inear = yes). The regret is 1.61\% at S2 and
> 0.16\% at S3, below the cell A/A floors (2.4\% and 1.85\%).
> The measured best changes between scales: h\_bdd6bbdce69f at S2 and h\_977291c72920 at S3. Both belong to a group of
> five to six per-sensor (TS3) designs that lie within 3.1\% (S2) and 1.5\% (S3) of each other. The strict best and the
> top-3 position inside this group are therefore not identifiable with five repetitions; with the Step 10 anchor values
> instead of the Step 12 ones, H2 becomes the strict best at S3 (regret 0).
> The analytical rank 1 (h\_119222012d4e) reads per-station series and is 7.4$\times$ (S2) and 7.7$\times$ (S3) slower
> than the best, but it remains on the Pareto front because it needs half the storage and half the ingestion time of the
> TS3 group. Strict Pareto retention is 0.29 (S2) and 0.67 (S3); tolerance-aware retention is 0.29 and 0.33.
> TS3 partitions up to 322 MB at S3 did not degrade read latency measurably in this workload.

### A6. RQ3 / RQ4 (parágrafos de resposta)

**Trecho atual:** não está nas fontes disponíveis em B/A. Inserir na resposta de RQ3 (robustez da seleção congelada
entre escalas) e de RQ4 (custo e qualidade em larga escala) do manuscrito. A revisão conjunta com o TSBS fica para a
consolidação de A.

**Texto novo (RQ3, parte TPCx-IoT):**
> For TPCx-IoT the frozen HBench keeps a tied-best member at all four scales (S0–S3): regret 0.00\%, 1.30\%, 1.61\% and
> 0.16\%, always below the cell A/A floor, with Ibest (A/A) and Inear true at every scale (DStR S0$\to$Sk = 1.00 under
> the historical criteria). Strict best inclusion holds only at S0. At S1–S3 the best is a different member of the same
> tied TS3 design group.

**Texto novo (RQ4, parte TPCx-IoT):**
> Measuring the two HBench members instead of the nine viable deployments (DSR 77.8\%) loses at most 1.6\% of read
> latency at S2/S3. Following the analytical rank alone would cost 6.4–6.7$\times$. The HBench covers both ends of the
> measured read/storage/ingestion trade-off (H1: storage and ingestion; H2: read latency).

### A7. Ameaças à validade (Section "Threats to validity and incomplete scenarios")

**Trecho atual:**
> Four mandatory performance scenarios are unmeasured and the latency effect of partitions above 100 MiB is unmeasured.

**Texto novo:**
> TPCx S2 and S3 were measured under a deadline protocol (TPCX-DL-1.1) that differs from the exhaustive Step 7 protocol
> (CML with censoring, repetition-level ties, batched client outbox, snapshot-restored seed state, Step 10 variants reused
> after an anchor drift check), on replica machines B and D. Their indicators are comparable in direction, not in
> magnitude, with S0/S1. Cross-campaign comparisons use Welch tests and are less powerful than paired ones.
> A monotone order-position effect of about 8\% between the first and last window of a repetition was observed at S2
> and is only partly balanced by counterbalancing with five repetitions.
> TSBS S2-N and S3-N remain pending in this report.
> Partitions above 100 MiB (TS3 up to 322 MB at TPCx S3) were measured and showed no read-latency effect beyond the A/A
> floor.

---

## Parte B — Artigo em português

### B1. Tabela 6: linhas do TPCx-IoT

**Trecho atual:** as linhas TPCx-IoT S0 e S1, como em A1. Faltam S2 e S3.

**Texto novo:**
```
TPCx-IoT & S0  & 9 & 2 & 77,8\% & 0,00\% & sim & sim & sim & não & 0,50 \\
TPCx-IoT & S1  & 9 & 2 & 77,8\% & 1,30\% & não & sim & sim & não & 0,40 \\
TPCx-IoT & S2$^\dagger$ & 9 & 2 & 77,8\% & 1,61\% & não & sim & sim & não & 0,29 \\
TPCx-IoT & S3$^\dagger$ & 9 & 2 & 77,8\% & 0,16\% & não & sim & sim & não & 0,67 \\
```
Nota:
> $^\dagger$TPCX-DL-1.1: deadline lógico de 10 s, CML = média de $\min(t,T)$, empate no nível da repetição (IC t de 95\%
> da razão de CML contra o melhor); S2 medido na máquina B e S3 na máquina D (réplicas de A). As variantes do Step 10
> foram reusadas depois da verificação de deriva por duas âncoras (R7; todas dentro de 1,3\%). Nenhuma leitura atingiu
> o deadline (QCR = 100\%). Pisos A/A: 2,4\% (S2) e 1,85\% (S3).

### B2. Cobertura (Seção "Configuração experimental e cobertura")

**Trecho atual:**
> Oito cenários são universos medidos completos. TPCx S2 falhou (infraestrutura) e TPCx S3, TSBS S2-N e S3-N foram
> bloqueados por tempo de execução; para esses quatro existe apenas o armazenamento do Step 6. A campanha original de
> desempenho é, portanto, parcial.

**Texto novo:**
> Oito cenários são universos medidos completos no protocolo exaustivo do Step 7. Nessa campanha, TPCx S2 falhou
> (infraestrutura) e TPCx S3 foi bloqueado por tempo de execução. Depois, os dois foram medidos como universos completos
> no protocolo com deadline TPCX-DL-1.1 (S2 na máquina B e S3 na máquina D; 40 janelas cada, 4\,800 leituras, todas
> corretas e nenhuma censurada). TSBS S2-N e S3-N são relatados à parte (pendentes).

Na tabela `tab:8d-cov`, as mesmas trocas de A2, com "UNIVERSO\_MEDIDO\_COMPLETO (TPCX-DL-1.1, B/D)" e "protocolo com
deadline".

### B3. Métricas internas e Pareto (tabelas `tab:8d-pres`, `tab:8d-presc` e `tab:8d-par`)

As mesmas linhas de A3 e A4, com vírgula decimal e "sim/não":
```
tpcx & S2$^\dagger$ & não & não & sim & sim & 1,61\% & 1,00 \\
tpcx & S3$^\dagger$ & não & não & sim & sim & 0,16\% & 1,00 \\
tpcx & S0, S1, S2$^\dagger$, S3$^\dagger$ & 0,25 & 1,00 & 1,00 & 1,61\% \\
tpcx & S2$^\dagger$ & 0,29 & 0,29 & n/c \\
tpcx & S3$^\dagger$ & 0,67 & 0,33 & n/c \\
```

### B4. Subseção de larga escala (Seção "Rank 1 analítico versus seleção empírica do HBench" + parágrafo novo)

**Trecho atual:**
> Quem segue apenas a ordem pré-benchmark obtém o regret do rank 1 analítico: zero no IoT, 71.4\% e 377.1\% no TPCx,
> 2.9\% no TSBS natural em S0. O regret empírico do HBench fica em no máximo 1.4\%, o que exige medir todos os membros
> do HBench.

**Texto novo:**
> Quem segue apenas a ordem pré-benchmark obtém o regret do rank 1 analítico: zero no IoT; 71,4\%, 377,1\%, 643\% e 670\%
> no TPCx em S0–S3; e 2,9\% no TSBS natural em S0. O regret empírico do HBench fica em até 1,6\% em todas as escalas do
> TPCx, o que exige medir os dois membros do HBench.

**Parágrafo novo:**
> *TPCx-IoT em S2 e S3 (universo completo, protocolo com deadline).* Com as nove implantações viáveis medidas em S2
> (máquina B) e S3 (máquina D) no TPCX-DL-1.1, o segundo membro do HBench (h\_3f1449e05468) fica estatisticamente
> empatado com o melhor medido nas duas escalas (Ibest (A/A) = sim) e a até 5\% dele (Inear = sim). O regret é de
> 1,61\% em S2 e 0,16\% em S3, abaixo dos pisos A/A das células (2,4\% e 1,85\%).
> O melhor medido muda entre as escalas: h\_bdd6bbdce69f em S2 e h\_977291c72920 em S3. Os dois pertencem a um grupo de
> cinco a seis projetos com tabela por sensor (TS3) que ficam a até 3,1\% (S2) e 1,5\% (S3) uns dos outros. Por isso, o
> melhor estrito e a posição de top-3 dentro desse grupo não são identificáveis com cinco repetições; com os valores
> das âncoras do Step 10 no lugar dos do Step 12, H2 passa a ser o melhor estrito em S3 (regret 0).
> O rank 1 analítico (h\_119222012d4e) lê séries por estação e é 7,4$\times$ (S2) e 7,7$\times$ (S3) mais lento que o
> melhor, mas continua na fronteira de Pareto porque precisa de metade do armazenamento e da metade do tempo de ingestão
> do grupo TS3. A retenção de Pareto estrita é de 0,29 (S2) e 0,67 (S3); com tolerância, 0,29 e 0,33.
> Partições TS3 de até 322 MB em S3 não pioraram a latência de leitura de forma mensurável neste workload.

### B5. RQ3 / RQ4

**Trecho atual:** não está nas fontes disponíveis; inserir nas respostas de RQ3 e RQ4 do manuscrito.

**Texto novo (RQ3, parte TPCx-IoT):**
> No TPCx-IoT, o HBench congelado mantém um membro empatado com o melhor nas quatro escalas (S0–S3): regret de 0,00\%,
> 1,30\%, 1,61\% e 0,16\%, sempre abaixo do piso A/A da célula, com Ibest (A/A) e Inear verdadeiros em todas as escalas
> (DStR S0$\to$Sk = 1,00 pelos critérios históricos). A inclusão estrita do melhor vale só em S0. Em S1–S3, o melhor é
> outro membro do mesmo grupo empatado de projetos TS3.

**Texto novo (RQ4, parte TPCx-IoT):**
> Medir os dois membros do HBench em vez das nove implantações viáveis (DSR de 77,8\%) perde no máximo 1,6\% de latência
> de leitura em S2/S3. Seguir só o rank analítico custaria de 6,4 a 6,7$\times$. O HBench cobre as duas extremidades da
> troca medida entre leitura, armazenamento e ingestão (H1: armazenamento e ingestão; H2: latência de leitura).

### B6. Ameaças à validade (Seção "Ameaças à validade e cenários incompletos")

**Trecho atual:**
> Quatro cenários obrigatórios de desempenho não foram medidos, e o efeito em latência de partições acima de 100 MiB não
> foi medido.

**Texto novo:**
> TPCx S2 e S3 foram medidos num protocolo com deadline (TPCX-DL-1.1) diferente do protocolo exaustivo do Step 7:
> - CML com censura;
> - empate no nível da repetição;
> - outbox do cliente em lotes;
> - estado semente restaurado de snapshot;
> - reuso das variantes do Step 10 depois da verificação de deriva por âncoras.
>
> As medidas foram feitas nas máquinas réplicas B e D. Os indicadores são comparáveis com S0/S1 em sentido, não em
> magnitude. As comparações entre campanhas usam testes de Welch, menos potentes que os pareados.
> Em S2 houve um efeito monotônico da posição na ordem, de cerca de 8\% entre a primeira e a última janela de uma
> repetição, compensado só em parte pelo contrabalanceamento com cinco repetições.
> TSBS S2-N e S3-N continuam pendentes neste relatório.
> Partições acima de 100 MiB (TS3 de até 322 MB no TPCx S3) foram medidas e não mostraram efeito na latência de leitura
> além do piso A/A.
