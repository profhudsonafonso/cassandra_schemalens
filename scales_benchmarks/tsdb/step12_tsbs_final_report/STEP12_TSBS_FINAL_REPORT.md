# Step 12 — Relatório final do TSBS (universo completo em S2 e S3)

> **Relatório final do TSBS.** O relatório final do TPCx (máquina B, `step12_tpcx_final_report/`) já foi recebido, e a
> consolidação dos dois está em `step13_final_full_universe/`.
>
> **Atualização (2026-12-14, UPDATE_01):** a pendência do Pareto de S3 com 3 objetivos (R10/D17) foi encerrada. A
> máquina B voltou, os tempos de carga das suas 7 variantes (N02, N05, N07, N09, N11, N14, N16) foram copiados para C, e
> `analyze12_C.py` rodou de novo, sem medição nova (pacote v2 de C, `f4d97f9d…0621`). Única mudança: a retenção estrita
> da coorte alinhada em S3 passou de 0,60 para 0,67. Ver `../step13_final_full_universe/UPDATE_01_PARETO3_TSBS_S3.md`.

Montado pela máquina D (Step 12-E; a máquina A, instável, não consolida). Código: `code/final12_tsbs.py` (sha256 em
`analysis/FINAL_TSBS.json`, com os hashes de todas as entradas). Nenhuma medição nova; nenhum artefato dos Steps 1–11
alterado.

## Protocolo e desvios

| Escala | Máquina | Protocolo | Freeze (sha256) | Desvios | Rodadas |
|---|---|---|---|---|---|
| S0, S1 | A | Step 7, exaustivo (sem deadline) | — | — | completo |
| S2 | **D** | **TSBS-DL-1.2** = 1.1 + D18 (guarda) + D19 (S2 transferido de A para D) | `ddccb40a…bc53` | D1;D2*;D3;D8;D9;D11;D12;D14;D18;D19 | 6 (análise principal); 12 nas 8 variantes do Step 10 (R8) |
| S3 | C | TSBS-DL-1.1 | `303541…0575` | D1;D2*;D3;D8;D9;D11;D12;D13;D15;D16;D17 | 3 |

Em S2 e S3 valem: deadline lógico de 60 s por consulta, timeouts censurados (nunca imputados, R6), métricas QCR/TR/CML com
pesos uniformes por classe, 5 repetições a frio, oráculo D8 conferido depois de cada janela, ordem R4 (QCR, depois CML)
e empate pelo veredito TIE do analisador congelado contra o piso A/A da própria campanha (H1 × H1-AA). Esses resultados
**não são diretamente comparáveis** com o protocolo exaustivo do Step 7 (S0/S1). Detalhes:
`PROTOCOL_DEVIATIONS.md` (este diretório), `step12_tsbs_S2_full_hostD/PROTOCOL_DEVIATIONS.md` e
`step12_tsbs_S3_full_hostC/PROTOCOL_DEVIATIONS.md`.

| Campanha | Janelas válidas | Descartadas / interrompidas | Respostas incorretas | Duração |
|---|---:|---:|---:|---|
| S2, D | 5 | 0 / 0 | 0 | ~74 h |
| S3, C | 5 | 3 (guarda) / 2 (energia, ABORT) | 0 | ~146 h de calendário |

## 1. Universo completo por escala (R9, R10)

Universo: 26 variantes; espaço viável de 24 (B e H1-AA fora); $\mathcal{H}_{bench}$ = H1–H5 (DSR 79,2 %).

| Coorte | Escala | Protocolo | Regret | Ibest | Ibest (A/A) | Inear (≤ 5 %) | Rank 1 no empate | Top-3 | Pareto estrita / tolerância | Piso A/A |
|---|---|---|---:|:-:|:-:|:-:|:-:|:-:|---|---:|
| natural | S0 | Step 7 | 1,37 % | não | sim | sim | sim | sim | 0,00 / 0,00 | 4,6 % |
| natural | S1 | Step 7 | 1,23 % | não | sim | sim | sim | sim | 0,00 / 0,00 | 2,6 % |
| natural | S2 | DL-1.2 (D) | 0,74 % | não | sim | sim | sim | sim | 0,33 / 0,00 | 1,95 % |
| natural | S3 | DL-1.1 (C) | 1,16 % | não | **não** | sim | **não** | **não** | 0,00 / 0,00 ² | 0,34 % |
| alinhada | S0 | Step 7 | 0,00 % | sim | sim | sim | sim | sim | 0,57 / 0,67 | 3,6 % |
| alinhada | S1 | Step 7 | 0,00 % | sim | sim | sim | sim | sim | 0,60 / 0,50 | 3,6 % |
| alinhada | S2 | DL-1.2 (D) | 0,00 % | sim | sim | sim | sim | sim | 0,67 / 0,50 | 4,59 % |
| alinhada | S3 | DL-1.1 (C) | 0,00 % | sim | sim | sim | sim | sim | 0,67 / 0,50 ² | 0,16 % |

² Pareto com 3 objetivos (leitura, armazenamento e carga calibrada pelo Raw da máquina carregadora: B, C ou D); com 2
objetivos (sensibilidade), a alinhada S3 daria 0,60 / 0,50. Em S2 há 3 objetivos (leitura, armazenamento e carga em D). Fontes: S0/S1 em `step08_final_analysis/statistical_analysis/PRESERVATION_AUDIT.csv` (via Step 11);
S2 em `step12_tsbs_S2_full_hostD/analysis/ANALYSIS.json`; S3 em `step12_tsbs_S3_full_hostC/analysis/ANALYSIS.json`.

**Coorte alinhada (as consultas do workload do HBench): resultado estável em todas as escalas.**
- O melhor do universo é membro do HBench em S0, S1, S2 e S3: H5 em S0, S1, S2 e S3. O regret é 0 em todas.
- O conjunto de empate com o melhor é {H1, H3, H4, H5} em S2 e em S3. Os 5 membros do HBench ocupam as posições 1–5 do
  universo nas duas escalas.
- A melhor variante fora do HBench fica 7 % (S2, N05) e 22 % (S3, N02) atrás do melhor. Em S3, a censura de AQ11 e AQ12
  separa dois grupos: QCR 87,5 % (H1–H5, N02, N03, N05) e 75 % (as demais).

**Coorte natural (consultas genéricas do TSBS): plana em todas as escalas.**
- **S2:** as 24 viáveis cabem em 3,3 % de CML e todas ficam no empate do melhor (piso de 1,95 %). O regret de 0,74 % é
  ruído.
- **S3:** as 24 ficam dentro de 1,7 %, com o mesmo QCR (75 %). Como o piso A/A é muito estreito (0,34 %), o empate do
  melhor fica com N06, N08 e N12. H3, o melhor membro do HBench, fica 1,16 % atrás: fora do empate, mas dentro do Inear.
  O regret secundário, só nas 12 classes sem censura, é 5,68 %.
- O piso estreito de S3 tem uma razão mecânica: 25 % das consultas de cada variante batem no deadline e contam 60 s
  exatos, o que reduz a variância entre repetições. Com isso, diferenças de ~1 % passam a ser detectáveis. Essas
  diferenças continuam pequenas em termos práticos. Ibest(A/A), rank 1 e top-3 passam a "não" na natural em S3, o que é
  coerente com S0/S1 (Ibest = não) e com a retenção de Pareto 0 da coorte natural desde o Step 7.

## 2. Comparações

### 2.1 Com o Step 7 (S0/S1, protocolo exaustivo, máquina A)

- **Alinhada:** S0–S3 concordam. Ibest, Ibest(A/A), Inear, rank 1 e top-3 valem em todas as escalas, com regret 0. A
  retenção de Pareto estrita fica entre 0,57 e 0,67.
- **Natural:** o regret fica sempre entre 0,7 e 1,4 % e Inear vale em todas as escalas. A retenção de Pareto estrita é
  0 em S0, S1 e S3, e 0,33 em S2 (com 3 objetivos).
- Os protocolos diferem: sem deadline e com outra inferência no Step 7, com deadline de 60 s e inferência por repetição no
  Step 12. As tendências podem ser comparadas, os valores absolutos não.

### 2.2 Com o Step 10/11 (subconjunto de 8 variantes, TSBS-DL-1.0)

| Comparação | Resultado |
|---|---|
| S2: Step 10 (A) × Step 12 (D), 8 variantes, rodadas 1–6 | alinhada: mesma ordem a menos de uma troca (τ-b 0,905), mesmo melhor (H5), mesmo empate {H1, H3, H4, H5}; natural: τ-b 0,43, empate D {H1–H4, Raw} × A {H1–H5, Raw}; D/A = 0,982 (natural) e 0,968 (alinhada) |
| S3: Step 10 (C) × Step 12 (C), natural, 8 variantes (D16) | as 8 variantes ficaram 9–10 % mais rápidas e o QCR subiu de 71,25 % para 75 % (mudança de nível da sessão); τ 0,43; diferenças menores que os pisos A/A das duas campanhas |
| Conclusão do subconjunto (Step 11) | o universo completo **confirma** as conclusões do subconjunto na alinhada (HBench = melhor) e na natural (sem vencedor claro, efeito pequeno). O que o universo acrescenta: na natural de S3, 3 coberturas fora do HBench (N06, N08, N12) ficam ~1 % à frente, com significância estatística |

### 2.3 Crescimento entre escalas (calibrado entre máquinas)

- **Calibração:** o S2 foi medido em D e o S3 em C. O piloto S1, com o mesmo protocolo nas duas máquinas, dá
  r_C/D = 0,992 (natural) e 0,959 (alinhada); no geral, 0,975.
- **Crescimento calibrado** = (CML_S3 / CML_S2) / r_C/D (`analysis/GROWTH_S2_S3.csv`):

| Coorte | S2/S1 (D; H1–H5, Raw) | S3/S2 calibrado (média geométrica, 25 variantes sem B) | Natureza |
|---|---|---|---|
| natural | 9,2–9,7× | ≥ 2,39× (entre 2,34 e 2,43) | limite inferior: em S3, 25 % das consultas são censuradas em 60 s |
| alinhada | 8,5–9,7× | ≥ 2,61× (entre 2,24 e 3,03) | limite inferior: em S3, 12,5–25 % das consultas são censuradas |

- B tem censura nas duas escalas, então a razão dela (1,6–1,7×) não é limite em nenhum sentido e não deve ser lida como
  crescimento.

## 3. Verificações

- **Âncoras (R7):** em S2 não houve reuso (D19). A R7 foi substituída pela replicação A × D (§2.2), que é descritiva.
  Em S3, C revalidou as 8 keyspaces do Step 10 pelo conteúdo (D13). A comparação natural Step 10 × Step 12 (D16) mostra
  um deslocamento uniforme de nível, sem mudança de ordem fora do piso.
- **Rodadas (R8, 8 variantes, 12 rodadas em D):**
  - **alinhada:** **validado** com 3 rodadas (τ-b 0,905, mesmo empate, desvio máximo 1,75 % < 3,56 %) e com 6 rodadas
    (τ-b 1,0). Isso sustenta as 3 rodadas de C em S3 nessa coorte;
  - **natural:** **limitação declarada** com 3 e com 6 rodadas. Os CML ficam dentro de 2,4 % (3 rodadas) e de 1,1 %
    (6 rodadas) dos valores com 12, mas a ordem e a borda do empate mudam (τ-b 0,43), porque a coorte é plana. A ordem
    dentro do empate da natural não deve ser interpretada, em S2 nem em S3.

## 4. Medidas físicas

- **Armazenamento vivo** (soma das 3 réplicas): cresce de S2 para S3 de forma quase linear, de 10,14× a 10,29×
  (`analysis/STORAGE_PARTITIONS_S2_S3.csv`). A ordem de tamanho fica a mesma: Raw e N04 são os menores (~292 MB em S2,
  ~2,97 GB em S3); N13 e N16 são os maiores (~529 MB em S2).
- **Maior partição:** igual em S2 e S3 nas variantes com bucket por tempo (Raw, N04, N07, N09–N11, N15, N18: 5.722 B;
  N01, N06, N08, N12–N14, N16, N17: 17.084 B; B: 3.973 B). Cresce de 6,2× a 10,7× nas variantes do HBench e em N02, N03 e
  N05 (por exemplo H1: 943 kB em S2 e 7,0 MB em S3), cujas partições acumulam por host. Isso não afetou a correção
  (0 incorretas) e é coerente com o tempo de consulta.
- **Censura por classe:**
  - **S2:** só em B (Q12, Q14, Q15, nas duas coortes). As 24 viáveis têm QCR 100 %.
  - **S3 natural:** NQ11, NQ12, NQ14 e NQ15 totalmente censuradas nas 26 variantes; QCR 75 % em todas.
  - **S3 alinhada:** AQ14 e AQ15 totalmente censuradas; AQ11 e AQ12 censuradas em 17 das 26 variantes.
- **Carga (D, S2):** de 131,9 s (B) a 219,8 s (N13), com validação exaustiva 26/26 PASS.

## 5. Ameaças à validade

1. **Duas máquinas e dois protocolos:** S2 em D (DL-1.2) e S3 em C (DL-1.1). Mitigação: réplicas com paridade verificada,
   piloto S1 comum (D/C 1,025; D/A 0,997) e nenhuma métrica que misture escalas, exceto o crescimento calibrado.
2. **Censura em S3:** o deadline de 60 s trunca 12,5–25 % das consultas. CML e crescimento são limites inferiores, e o
   regret principal compara médias truncadas. O regret secundário (classes sem censura) é relatado.
3. **Coorte natural plana:** pisos A/A pequenos tornam significativas diferenças de ~1 %. A ordem dentro do empate não se
   replica entre rodadas nem entre máquinas (R8, A × D).
4. **3 rodadas em S3:** validadas pela R8 só na coorte alinhada; na natural é limitação declarada.
5. **Interferência em D:** contêineres de outros usuários (main-server-\*, sem cpuset) tiveram picos de CPU durante o S2.
   A guarda D18 passou nas 5 janelas, e a sensibilidade post hoc não muda nenhum indicador R9.
6. **Swap do cgroup:** voltou a `max` por ação do systemd em C e em D. Foi corrigido em ≤ 60 s em D (sem uso de swap,
   0 byte) e gerou um descarte em C (janela repetida).
7. **Descartes em C:** 2 descartes de guarda sem causa identificada (rep 3 e rep 4, tentativa 1). As janelas válidas não
   são afetadas.
8. **Pareto de S3 com 3 objetivos** calculado com carga calibrada por máquina carregadora (B, C e D; os três Raw diferem
   em menos de 4 %). A pendência foi encerrada em 2026-12-14 (UPDATE_01).

## 6. Tabela 6 do artigo IS: linhas do TSBS

| benchmark | escala | \|universo\| | \|HBench\| | DSR | regret | Ibest | Ibest (A/A) | Inear | rank 1 no empate | top-3 | Pareto estr. / tol. | piso A/A |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TSBS natural | S0 | 24 | 5 | 79,2 % | 1,37 % | não | sim | sim | sim | sim | 0,00 / 0,00 | 4,6 % |
| TSBS natural | S1 | 24 | 5 | 79,2 % | 1,23 % | não | sim | sim | sim | sim | 0,00 / 0,00 | 2,6 % |
| TSBS natural | S2† | 24 | 5 | 79,2 % | 0,74 % | não | sim | sim | sim | sim | 0,33 / 0,00 | 1,95 % |
| TSBS natural | S3‡ | 24 | 5 | 79,2 % | 1,16 % | não | não | sim | não | não | 0,00 / 0,00 ² | 0,34 % |
| TSBS alinhada | S0 | 24 | 5 | 79,2 % | 0,00 % | sim | sim | sim | sim | sim | 0,57 / 0,67 | 3,6 % |
| TSBS alinhada | S1 | 24 | 5 | 79,2 % | 0,00 % | sim | sim | sim | sim | sim | 0,60 / 0,50 | 3,6 % |
| TSBS alinhada | S2† | 24 | 5 | 79,2 % | 0,00 % | sim | sim | sim | sim | sim | 0,67 / 0,50 | 4,59 % |
| TSBS alinhada | S3‡ | 24 | 5 | 79,2 % | 0,00 % | sim | sim | sim | sim | sim | 0,67 / 0,50 ² | 0,16 % |

† TSBS-DL-1.2, máquina D, rodadas 1–6. ‡ TSBS-DL-1.1, máquina C, 3 rodadas. ² Pareto com 3 objetivos (carga calibrada
pela máquina carregadora). Versões em PT e EN, com nota: `TABLES_FOR_ARTICLE_TSBS.md`.

## 7. Arquivos

| Arquivo | Conteúdo |
|---|---|
| `analysis/TABLE6_TSBS.csv` | linhas da Tabela 6 |
| `analysis/GROWTH_S2_S3.csv` | CML S1 (piloto D), S2 (D) e S3 (C); crescimento bruto e calibrado; natureza (limite) |
| `analysis/STORAGE_PARTITIONS_S2_S3.csv` | armazenamento vivo e maior partição em S2 e S3 |
| `analysis/FINAL_TSBS.json` | r_C/D, Tabela 6, hashes das entradas e do código |
| `../step12_tsbs_S2_full_hostD/` | relatório, análise e dados de S2 |
| `../step12_tsbs_S3_full_hostC/` | pacote de C (S3), conferido pelo SHA-256 do tar (v2, `f4d97f9d…0621`; substitui a v1 `13b649dd…565a`) e pelo SHA256SUMS interno |
