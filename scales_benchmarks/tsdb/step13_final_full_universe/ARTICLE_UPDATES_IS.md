# ARTICLE_UPDATES_IS — alterações numeradas para o artigo IS (inglês)

**Origem do "trecho atual".** Os trechos citados vêm literalmente da seção de resultados revisada do Step 8D,
`step08d_scientific_audit/publication/schemalens_tsdb_revised_EN.tex`, o texto usado no artigo. A Tabela 6 e as respostas
a RQ3/RQ4 não estão nesse arquivo; para elas, o trecho atual indica onde inserir. **Confira contra o manuscrito antes de
aplicar.** As alterações do TPCx-IoT vêm de `step12_tpcx_final_report/ARTICLE_UPDATES_TPCX.md` (máquina B) e foram
mantidas. Só os trechos que diziam "TSBS pending" foram atualizados.

---

### IS-1. Tabela 6: linhas do TPCx-IoT e do TSBS (S2/S3)

**Trecho atual (estrutura das linhas S0/S1):**
```
TPCx-IoT & S0 & 9 & 2 & 77.8\% & 0.00\% & yes & yes & yes & no & 0.50 \\
TPCx-IoT & S1 & 9 & 2 & 77.8\% & 1.30\% & no  & yes & yes & no & 0.40 \\
TSBS-N   & S0 & 24 & 5 & 79.2\% & 1.37\% & no  & yes & yes & yes & 0.00 \\
TSBS-N   & S1 & 24 & 5 & 79.2\% & 1.23\% & no  & yes & yes & yes & 0.00 \\
TSBS-A   & S0 & 24 & 5 & 79.2\% & 0.00\% & yes & yes & yes & yes & 0.57 \\
TSBS-A   & S1 & 24 & 5 & 79.2\% & 0.00\% & yes & yes & yes & yes & 0.60 \\
```
(Colunas: universo, |HBench|, DSR, regret, Ibest, Ibest (A/A), Inear, rank 1 no empate, retenção de Pareto estrita.)

**Texto novo:**
```
TPCx-IoT & S0 & 9 & 2 & 77.8\% & 0.00\% & yes & yes & yes & no & 0.50 \\
TPCx-IoT & S1 & 9 & 2 & 77.8\% & 1.30\% & no  & yes & yes & no & 0.40 \\
TPCx-IoT & S2$^\dagger$ & 9 & 2 & 77.8\% & 1.61\% & no  & yes & yes & no & 0.29 \\
TPCx-IoT & S3$^\dagger$ & 9 & 2 & 77.8\% & 0.16\% & no  & yes & yes & no & 0.67 \\
TSBS-N   & S0 & 24 & 5 & 79.2\% & 1.37\% & no  & yes & yes & yes & 0.00 \\
TSBS-N   & S1 & 24 & 5 & 79.2\% & 1.23\% & no  & yes & yes & yes & 0.00 \\
TSBS-N   & S2$^\ddagger$ & 24 & 5 & 79.2\% & 0.74\% & no  & yes & yes & yes & 0.33 \\
TSBS-N   & S3$^\S$ & 24 & 5 & 79.2\% & 1.16\% & no  & no  & yes & no  & 0.00 \\
TSBS-A   & S0 & 24 & 5 & 79.2\% & 0.00\% & yes & yes & yes & yes & 0.57 \\
TSBS-A   & S1 & 24 & 5 & 79.2\% & 0.00\% & yes & yes & yes & yes & 0.60 \\
TSBS-A   & S2$^\ddagger$ & 24 & 5 & 79.2\% & 0.00\% & yes & yes & yes & yes & 0.67 \\
TSBS-A   & S3$^\S$ & 24 & 5 & 79.2\% & 0.00\% & yes & yes & yes & yes & 0.67 \\
```

**Notas da tabela:**
> $^\dagger$TPCX-DL-1.1: 10 s logical deadline, CML = mean of $\min(t,T)$, repetition-level tie test (95\% t interval of
> the CML ratio to the best); S2 on machine B, S3 on machine D (replicas of A); Step 10 variants reused after a two-anchor
> drift check (all anchors within 1.3\%); QCR = 100\%; A/A floors 2.4\% (S2), 1.85\% (S3).
>
> $^\ddagger$TSBS-DL-1.2: 60 s logical deadline, CML, tie by the frozen paired bootstrap over five cold-restart
> repetitions against the H1/H1-AA floor; all 26 variants measured in one campaign on machine D (rounds 1--6); QCR =
> 100\% for the 24 viable variants; A/A floors 1.95\% (N), 4.59\% (A).
>
> $^\S$TSBS-DL-1.1: same rules, machine C, three rounds; 25\% (N) and 12.5--25\% (A) of the queries reach the deadline;
> A/A floors 0.34\% (N), 0.16\% (A); secondary regret over uncensored classes 5.68\% (N), 0.00\% (A).
>
> Load time in the three-objective Pareto front is calibrated by the Raw deployment of the same loading machine (B, C or
> D; Raw times within 4\% of each other).

### IS-2. Cobertura ("Experimental configuration and coverage" e tabela `tab:8d-cov`)

**Trecho atual:**
> Eight scenarios are complete measured universes. TPCx S2 failed (infrastructure) and TPCx S3, TSBS S2-N and S3-N were
> blocked by runtime; for these four only Step 6 storage exists. The original performance campaign is therefore partial.

**Texto novo:**
> Eight scenarios are complete measured universes under the exhaustive Step 7 protocol. TPCx S2 failed (infrastructure)
> and TPCx S3, TSBS S2-N and S3-N were blocked by runtime in that campaign. All four were later measured as complete
> universes under bounded-deadline protocols:
> - TPCx S2 and S3 under TPCX-DL-1.1 (machines B and D; 4\,800 reads each, all correct, none censored);
> - TSBS S2 under TSBS-DL-1.2 (machine D; 26 variants, both cohorts, 32\,640 timed queries, all completed answers correct);
> - TSBS S3 under TSBS-DL-1.1 (machine C; 26 variants, both cohorts, 12\,480 timed queries, all completed answers
>   correct).
>
> No value is imputed in any scenario.

Na tabela `tab:8d-cov`, trocar as quatro linhas STORAGE_ONLY por:
```
TPCx & S2 & COMPLETE\_MEASURED\_UNIVERSE (TPCX-DL-1.1, B) & 4\,800 & deadline protocol \\
TPCx & S3 & COMPLETE\_MEASURED\_UNIVERSE (TPCX-DL-1.1, D) & 4\,800 & deadline protocol \\
TSBS & S2-N & COMPLETE\_MEASURED\_UNIVERSE (TSBS-DL-1.2, D) & 32\,640 & deadline protocol \\
TSBS & S3-N & COMPLETE\_MEASURED\_UNIVERSE (TSBS-DL-1.1, C) & 12\,480 & deadline protocol \\
```

### IS-3. Métricas internas (tabelas `tab:8d-pres` e `tab:8d-presc`)

**Trecho atual (`tab:8d-pres`, linhas do TSBS):**
```
tsbs\_natural & S0 & no & no & yes & yes & 1.37\% & n/a \\
tsbs\_natural & S1 & no & no & yes & yes & 1.23\% & 1.00 \\
tsbs\_aligned & S0 & yes & no & yes & yes & 0.00\% & n/a \\
tsbs\_aligned & S1 & yes & no & yes & yes & 0.00\% & 1.00 \\
```

**Texto novo** (acrescentar também as linhas TPCx S2/S3 de `ARTICLE_UPDATES_TPCX.md`, A3):
```
tsbs\_natural & S0 & no & no & yes & yes & 1.37\% & n/a \\
tsbs\_natural & S1 & no & no & yes & yes & 1.23\% & 1.00 \\
tsbs\_natural & S2$^\ddagger$ & no & no & yes & yes & 0.74\% & 1.00 \\
tsbs\_natural & S3$^\S$ & no & no & no & yes & 1.16\% & 0.50 \\
tsbs\_aligned & S0 & yes & no & yes & yes & 0.00\% & n/a \\
tsbs\_aligned & S1 & yes & no & yes & yes & 0.00\% & 1.00 \\
tsbs\_aligned & S2$^\ddagger$ & yes & no & yes & yes & 0.00\% & 1.00 \\
tsbs\_aligned & S3$^\S$ & yes & no & yes & yes & 0.00\% & 1.00 \\
```
DStR S0→Sk usa os 4 critérios históricos: rank 1 estrito, rank 1 no empate, top-3 e Inear. Na natural em S3, o rank 1 no
empate e o top-3 passam a "não" (2/4 = 0,50).

**`tab:8d-presc`: trocar as linhas por:**
```
tpcx & S0, S1, S2$^\dagger$, S3$^\dagger$ & 0.25 & 1.00 & 1.00 & 1.61\% \\
tsbs\_aligned & S0, S1, S2$^\ddagger$, S3$^\S$ & 1.00 & 1.00 & 1.00 & 0.00\% \\
tsbs\_natural & S0, S1, S2$^\ddagger$, S3$^\S$ & 0.00 & 1.00 & 0.75 & 1.37\% \\
```

### IS-4. Pareto (tabela `tab:8d-par`)

**Acrescentar** (TPCx de `ARTICLE_UPDATES_TPCX.md`, A4; a faixa k = 0,5–2 não foi calculada para S2/S3):
```
tpcx & S2$^\dagger$ & 0.29 & 0.29 & n/c \\
tpcx & S3$^\dagger$ & 0.67 & 0.33 & n/c \\
tsbs\_natural & S2$^\ddagger$ & 0.33 & 0.00 & n/c \\
tsbs\_natural & S3$^\S$ & 0.00 & 0.00 & n/c \\
tsbs\_aligned & S2$^\ddagger$ & 0.67 & 0.50 & n/c \\
tsbs\_aligned & S3$^\S$ & 0.67 & 0.50 & n/c \\
```

### IS-5. Rank 1 analítico × seleção empírica (`tab:8d-r1` e parágrafo)

**Acrescentar a `tab:8d-r1`:**
```
tpcx & S2$^\dagger$ & h\_119222012d4e & h\_bdd6bbdce69f & 643\% & 1.61\% & no & yes \\
tpcx & S3$^\dagger$ & h\_119222012d4e & h\_977291c72920 & 670\% & 0.16\% & no & yes \\
tsbs\_natural & S2$^\ddagger$ & H\_b232019d3428 & H\_4853a3699d99 & 0.7\% & 0.74\% & yes & yes \\
tsbs\_natural & S3$^\S$ & H\_b232019d3428 & H\_36e89f0d48f7 & 1.5\% & 1.16\% & no & no \\
tsbs\_aligned & S2$^\ddagger$ & H\_b232019d3428 & H\_4829284e27af & 2.2\% & 0.00\% & yes & yes \\
tsbs\_aligned & S3$^\S$ & H\_b232019d3428 & H\_4829284e27af & 0.1\% & 0.00\% & yes & yes \\
```

**Trecho atual:**
> A user who follows the pre-benchmark order alone obtains the analytical rank-1 regret: zero in IoT, 71.4\% and 377.1\%
> in TPCx, 2.9\% in TSBS natural at S0. The empirical HBench regret stays at or below 1.4\%, which requires measuring
> every HBench member.

**Texto novo:**
> A user who follows the pre-benchmark order alone obtains the analytical rank-1 regret: zero in IoT; 71.4\%, 377.1\%,
> 643\% and 670\% in TPCx at S0--S3; and at most 2.9\% in TSBS. The empirical HBench regret stays at or below 1.6\% at
> every scale of every benchmark, which requires measuring every HBench member.

### IS-6. Subseção de larga escala ("Large-scale evaluation", reescrita com o universo completo)

**Trecho atual:** a subseção de larga escala do manuscrito, que relata o subconjunto do Step 10/11 (TPCx 6 variantes,
TSBS 8, sem métricas globais), e o parágrafo do TPCx S2/S3 de `ARTICLE_UPDATES_TPCX.md`, A5.

**Texto novo** (substitui a descrição do subconjunto; mantém o parágrafo do TPCx de A5):
> *Complete universes at S2 and S3.* All viable deployments of TPCx-IoT (9) and TSBS (24, plus the external baseline and
> an A/A replica) were measured at S2 and S3 under bounded-deadline protocols with repetition-level inference.
> Together with Step 7 this gives a complete measured universe for every benchmark, scale and TSBS cohort (16 cells).
>
> In TSBS, the outcome depends on the cohort.
> - **Aligned cohort**, whose queries match the workload the HBench was selected for: the measured best is an HBench member
>   (H\_4829284e27af) at S0, S1, S2 and S3. The tie set with the best is the same four HBench members at S2 and S3, and the
>   five HBench members occupy ranks 1--5 of the 24-variant universe at both scales. The best non-HBench deployment is 7\%
>   (S2) and 22\% (S3) slower.
> - **Natural cohort**, with generic TSBS queries: the space is flat. The 24 viable deployments lie within 3.3\% (S2) and
>   1.7\% (S3) of each other, and all 24 are tied with the best at S2 (regret 0.74\%, A/A floor 1.95\%). At S3 a
>   quarter of the queries of every deployment reach the 60 s deadline. This compresses the variance between repetitions,
>   and the A/A floor falls to 0.34\%. Three non-HBench deployments are then about 1\% faster than the best HBench member
>   (regret 1.16\%, within Inear but outside the tie set).
>
> The strict Pareto front of the natural cohort is decided by storage and load time (Raw and N04), as already at S0/S1;
> at S3 it also contains the fastest non-HBench readers (N06, N09, N10, N17), and no HBench member is on it. In the
> aligned cohort four of the six strict-front deployments are HBench members (retention 0.67).
>
> Across all 16 cells, the frozen HBench contains a member tied with, or within 5\% of, the measured best. Regret never
> exceeds 1.61\%. Ibest (A/A) fails only in TSBS natural at S3.

### IS-7. RQ3 e RQ4

**Trecho atual:** as respostas de RQ3 (robustez da seleção congelada entre escalas) e RQ4 (custo e qualidade em larga
escala) no manuscrito. Elas não estão nas fontes disponíveis; inserir no lugar das respostas atuais.

**Texto novo (RQ3):**
> *RQ3 (robustness across scales).* With complete universes at S0--S3, the frozen HBench keeps a member tied with the
> measured best at every scale in IoT, TPCx-IoT and the TSBS aligned cohort:
> - Ibest (A/A) and Inear hold in all twelve of these cells;
> - regret is 0--1.61\%, always below the cell A/A floor.
>
> In the flat TSBS natural cohort, regret stays at 0.74--1.37\% and Inear holds at every scale. Ibest (A/A), rank-1-tied
> and top-3 fail at S3, where censoring makes 1\% differences detectable.
>
> Strict best inclusion is scale-stable only where one design clearly dominates reads (IoT and TSBS aligned). Elsewhere the
> point-best moves inside a tie group: the TS3 group in TPCx and the whole natural cohort in TSBS.

**Texto novo (RQ4):**
> *RQ4 (cost and quality at scale).* Measuring the HBench instead of the full universe reduces the measured deployments by
> 66.7--79.2\% (DSR) and loses at most 1.61\% of read latency at any scale. At S2/S3, the full TSBS universe needed about
> 74 h (S2, 26 variants, machine D) and 146 calendar hours (S3, machine C). Measuring only the five HBench members would have
> needed about 5/26 of the per-variant timed work.
>
> Following the analytical rank alone is cheap but unreliable: it costs 6.4--6.7$\times$ in TPCx-IoT at S2/S3, and at most
> 2.2\% in TSBS at S2/S3 (2.9\% at S0).

### IS-8. Ameaças à validade ("Threats to validity and incomplete scenarios")

**Trecho atual:**
> Four mandatory performance scenarios are unmeasured and the latency effect of partitions above 100 MiB is unmeasured.
> All nodes share one host and one SSD. [...]

**Texto novo** (substitui a primeira frase; o restante do parágrafo continua):
> All sixteen benchmark × scale (× cohort) scenarios are now measured.
>
> The four scenarios added at S2/S3 use bounded-deadline protocols (TPCX-DL-1.1, TSBS-DL-1.1/1.2). They differ from the
> exhaustive Step 7 protocol in censoring, CML and repetition-level ties, and they ran on replica machines (B, C, D), with
> cross-machine calibration from common S1 pilots and an S2 replication between machines A and D. Their indicators are
> comparable with S0/S1 in direction, not in magnitude.
>
> At TSBS S3 the 60 s deadline censors 12.5--25\% of the queries, so CML values and growth factors are lower bounds.
>
> The three-round schedule of S3 was validated against twelve rounds in the aligned cohort. In the natural cohort the
> order within the tie set is not reproducible, and this is a declared limitation.
>
> Partitions above 100 MiB were measured (TPCx S3, up to 322 MB) without a read-latency effect beyond the A/A floor.

