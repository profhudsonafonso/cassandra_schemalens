# Step 13 — Consolidação final: universo completo em todas as escalas

Montado na máquina D (Step 12-E, fase E4). A máquina A, instável por quedas de energia, deixou de consolidar (D19).
Não há medição nova nem alteração de artefatos dos Steps 1–12. Entradas, todas com hash conferido:

- `step12_tpcx_final_report/` (máquina B, via A, `step12_tpcx_FINAL_REPORT.tar`);
- `step12_tsbs_final_report/` (máquina D);
- `step12_tsbs_S2_full_hostD/` (D);
- `step12_tsbs_S3_full_hostC/` (C, v2, `f4d97f9d…0621`; substitui a v1 `13b649dd…565a`);
- `step11_unified_analysis/` e `step08_final_analysis/statistical_analysis/PRESERVATION_AUDIT.csv` (Step 7/8, máquina A).

> **Atualização (2026-12-14, UPDATE_01):** a pendência única desta consolidação, o Pareto do TSBS S3 com 3 objetivos (R10/D17), foi encerrada. A
> máquina B voltou, os tempos de carga das suas 7 variantes (N02, N05, N07, N09, N11, N14, N16) foram copiados para C, e
> `analyze12_C.py` rodou de novo, sem medição nova (pacote v2 de C, `f4d97f9d…0621`). Única mudança: a retenção estrita
> da coorte alinhada em S3 passou de 0,60 para 0,67. Ver `UPDATE_01_PARETO3_TSBS_S3.md`.

## Protocolo e desvios

Os números vêm de **três protocolos**, rotulados em todas as tabelas. Valores absolutos não devem ser comparados entre
eles; a direção dos indicadores pode.

| Protocolo | Onde | Escalas | Essência | Desvios |
|---|---|---|---|---|
| Step 7, exaustivo | máquina A | IoT S0–S3; TPCx S0–S1; TSBS S0–S1 (natural e alinhada) | latência média sem deadline; empate pelo teste pareado contra o piso A/A do Step 7 | — |
| TPCX-DL-1.1 | B (S2), D (S3) | TPCx S2–S3 | deadline de 10 s, CML, empate por IC t de 95 % por repetição; Step 10 reusado com 2 âncoras | D1;D2*;D4;D5;D6;D7;D11;D12;D13 |
| TSBS-DL-1.2 | D | TSBS S2 | deadline de 60 s, CML, empate pelo veredito TIE (bootstrap pareado, 5 repetições); 26 variantes medidas em D | D1;D2*;D3;D8;D9;D11;D12;D14;D18;D19 |
| TSBS-DL-1.1 | C | TSBS S3 | idem, 3 rodadas, duas coortes, variantes pré-carregadas em B, C e D | D1;D2*;D3;D8;D9;D11;D12;D13;D15;D16;D17 |

**Desvios novos do Step 12:**
- D2*: universo completo;
- D13: reuso;
- D14: 12 rodadas em S2;
- D15: importação de snapshots;
- D16: duas coortes em S3;
- D17: carga calibrada;
- D18: guarda de isolamento 1.1a;
- D19: TSBS S2 transferido de A para D.

As justificativas estão nos `PROTOCOL_DEVIATIONS.md` de cada pasta.

---

## Parte 1 — Universo completo em todas as escalas

Definições comuns:
- **regret:** CML (ou latência) do melhor membro do HBench / melhor do universo − 1;
- **Ibest:** o melhor pontual pertence ao HBench;
- **Ibest (A/A):** algum membro do HBench está no empate com o melhor;
- **Inear:** algum membro do HBench a ≤ 5 % do melhor;
- **rank 1 no empate:** o rank 1 analítico do HBench está no empate;
- **top-3:** critério histórico do Step 7/8D;
- **Pareto:** fração da frente que pertence ao HBench, estrita / com tolerância.

| Benchmark | Escala | Protocolo | \|U\| | \|H\| | DSR | Regret | Ibest | Ibest (A/A) | Inear | Rank 1 no empate | Top-3 | Pareto estr. / tol. | Piso A/A |
|---|---|---|---:|---:|---:|---:|:-:|:-:|:-:|:-:|:-:|---|---:|
| IoT | S0 | Step 7 | 3 | 1 | 66,7 % | 0,00 % | sim | sim | sim | sim | sim | 0,50 / 1,00 | 1,5 % |
| IoT | S1 | Step 7 | 3 | 1 | 66,7 % | 0,00 % | sim | sim | sim | sim | sim | 1,00 / 1,00 | 1,0 % |
| IoT | S2 | Step 7 | 3 | 1 | 66,7 % | 0,00 % | sim | sim | sim | sim | sim | 1,00 / 1,00 | 1,4 % |
| IoT | S3 | Step 7 | 3 | 1 | 66,7 % | 0,00 % | sim | sim | sim | sim | sim | 1,00 / 1,00 | 0,8 % |
| TPCx | S0 | Step 7 | 9 | 2 | 77,8 % | 0,00 % | sim | sim | sim | não | sim | 0,50 / 0,33 | 11,5 % |
| TPCx | S1 | Step 7 | 9 | 2 | 77,8 % | 1,30 % | não | sim | sim | não | sim | 0,40 / 0,33 | 5,5 % |
| TPCx | S2 | TPCX-DL-1.1 (B) | 9 | 2 | 77,8 % | 1,61 % | não | sim | sim | não | sim | 0,29 / 0,29 | 2,4 % |
| TPCx | S3 | TPCX-DL-1.1 (D) | 9 | 2 | 77,8 % | 0,16 % | não | sim | sim | não | sim | 0,67 / 0,33 | 1,85 % |
| TSBS natural | S0 | Step 7 | 24 | 5 | 79,2 % | 1,37 % | não | sim | sim | sim | sim | 0,00 / 0,00 | 4,6 % |
| TSBS natural | S1 | Step 7 | 24 | 5 | 79,2 % | 1,23 % | não | sim | sim | sim | sim | 0,00 / 0,00 | 2,6 % |
| TSBS natural | S2 | TSBS-DL-1.2 (D) | 24 | 5 | 79,2 % | 0,74 % | não | sim | sim | sim | sim | 0,33 / 0,00 | 1,95 % |
| TSBS natural | S3 | TSBS-DL-1.1 (C) | 24 | 5 | 79,2 % | 1,16 % | não | **não** | sim | **não** | **não** | 0,00 / 0,00 ² | 0,34 % |
| TSBS alinhada | S0 | Step 7 | 24 | 5 | 79,2 % | 0,00 % | sim | sim | sim | sim | sim | 0,57 / 0,67 | 3,6 % |
| TSBS alinhada | S1 | Step 7 | 24 | 5 | 79,2 % | 0,00 % | sim | sim | sim | sim | sim | 0,60 / 0,50 | 3,6 % |
| TSBS alinhada | S2 | TSBS-DL-1.2 (D) | 24 | 5 | 79,2 % | 0,00 % | sim | sim | sim | sim | sim | 0,67 / 0,50 | 4,59 % |
| TSBS alinhada | S3 | TSBS-DL-1.1 (C) | 24 | 5 | 79,2 % | 0,00 % | sim | sim | sim | sim | sim | 0,67 / 0,50 ² | 0,16 % |

² Pareto com 3 objetivos (carga calibrada pelo Raw da máquina carregadora B, C ou D); com 2 objetivos: 0,60 / 0,50 na alinhada.

**Fontes:**
- S0/S1: `PRESERVATION_AUDIT.csv` (top-3) e a Tabela 1 do Step 11;
- tolerância de Pareto de S0/S1: tabela `tab:8d-par` (Step 8D);
- TPCx S2/S3: `step12_tpcx_final_report/`;
- TSBS S2/S3: `step12_tsbs_final_report/`.

**Leitura:**
1. **Cobertura completa.** As 16 células (benchmark × escala × coorte) têm agora um universo medido. No Step 7 eram 10;
   TPCx S2/S3 e TSBS S2/S3 estavam como falha de infraestrutura ou bloqueio por tempo.
2. **Ibest (A/A) e Inear** valem em 15 das 16 células: o HBench congelado contém uma variante empatada com o melhor, ou a
   ≤ 5 % dele, em todas as escalas de IoT e TPCx e na coorte alinhada do TSBS.
3. **A exceção é o TSBS natural em S3.**
   - H3 fica 1,16 % atrás do melhor (N06): fora do empate, porque o piso A/A é muito estreito (0,34 %), mas dentro do
     Inear.
   - A coorte natural é plana em todas as escalas: as 24 viáveis cabem em 3,3 % (S2) e 1,7 % (S3).
   - O piso cai em S3 porque 25 % das consultas de cada variante são censuradas em exatamente 60 s, o que reduz a
     variância entre repetições.
   - O regret secundário, só nas classes sem censura, é 5,68 %.
4. **Regret máximo.** O maior regret primário em qualquer escala é 1,61 % (TPCx S2), sempre abaixo de 2 %. Seguir só o
   rank 1 analítico custaria 643–670 % no TPCx S2/S3.
5. **Ibest estrito** depende da ordem dentro do empate e não é estável:
   - TPCx S1–S3 e TSBS natural: "não" em todas as escalas;
   - IoT e TSBS alinhada: "sim" em todas as escalas.
6. **Pareto.** O HBench mantém presença na frente onde a leitura separa as variantes: IoT, TPCx e TSBS alinhada, com
   retenção estrita de 0,29 a 1,00. Na coorte natural do TSBS, a frente é decidida por armazenamento e carga (Raw e N04),
   e o HBench fica fora dela em S0, S1 e S3; em S2 há 2 membros na frente estrita.

### Cobertura final

| Benchmark | S0 | S1 | S2 | S3 |
|---|---|---|---|---|
| IoT | completo (Step 7) | completo (Step 7) | completo (Step 7) | completo (Step 7) |
| TPCx | completo (Step 7) | completo (Step 7) | **completo (DL-1.1, B)**; Step 7 FAILED_INFRASTRUCTURE | **completo (DL-1.1, D)**; Step 7 BLOCKED_RUNTIME |
| TSBS natural | completo (Step 7) | completo (Step 7) | **completo (DL-1.2, D)**; Step 7 BLOCKED_RUNTIME | **completo (DL-1.1, C)**; Step 7 BLOCKED_RUNTIME |
| TSBS alinhada | completo (Step 7) | completo (Step 7) | **completo (DL-1.2, D)** | **completo (DL-1.1, C)** |

Nenhuma célula tem valor imputado. Todas as respostas concluídas foram conferidas contra o oráculo: 0 incorretas em TPCx
S2/S3, em TSBS S2 (5 janelas) e em TSBS S3 (5 janelas válidas, mais 3 descartadas).

---

## Parte 2 — Comparação com o subconjunto do Step 10/11

| Benchmark | Escala | Conclusão do subconjunto (Step 11) | Universo completo (Step 12) | Mudou? |
|---|---|---|---|---|
| TPCx | S2 | H2, h_bdd6 e baseline juntos; ordem baseline > h_bdd6 > H2 > H1 | empate de 6 variantes TS3 (inclui H2); melhor h_bdd6; regret 1,61 % | ampliado: 3 variantes TS3 novas no empate |
| TPCx | S3 | empate só se desfaz em S3; baseline > H2 > h_bdd6 > H1 | melhor h_9772 (novo), empatado com H2; h_bdd6 sai do empate | ampliado: melhor novo, porém empatado com o HBench |
| TSBS natural | S2 | sem vencedor claro; empate com 6 das 7 ranqueadas (A) | as 24 viáveis empatadas; em D o empate dos 8 do Step 10 é {H1–H4, Raw} | confirmado |
| TSBS natural | S3 | sem vencedor claro; empate com as 6 ranqueadas (C) | N06, N08 e N12 (fora do HBench) ~1 % à frente, com significância; H3 a 1,16 % | **novo**: diferenças pequenas, porém detectáveis, a favor de variantes fora do HBench |
| TSBS alinhada | S2 | H5 > H3 > H4 > H1 > H2; empate {H5, H3, H4, H1} | o mesmo empate; H1–H5 nas posições 1–5 do universo | confirmado |
| TSBS alinhada | S3 | não medida no Step 10 (D10) | H5 melhor; empate {H1, H3, H4, H5}; H1–H5 nas posições 1–5 | novo, coerente com S2 |

O subconjunto do Step 10 não podia dar métricas globais (D2). O universo completo **confirma** as conclusões do
subconjunto em 4 das 5 células comparáveis. A exceção é o TSBS natural em S3, onde surgem 3 variantes fora do HBench
ligeiramente melhores, com diferença de ordem de 1 %.

---

## 3. Verificações

### 3.1 Âncoras e reuso (R7)

| Benchmark | Escala | Âncoras | Resultado |
|---|---|---|---|
| TPCx | S2 (B) | H2 −1,23 %, baseline +0,32 % (limite 3 %) | passa; Step 10 reusado |
| TPCx | S3 (D) | H2 +0,24 %, baseline +0,44 % | passa; Step 10 reusado |
| TSBS | S2 (D) | não houve reuso (D19): as 26 variantes foram medidas em D | R7 substituída pela replicação A × D (§3.3) |
| TSBS | S3 (C) | 8 keyspaces do Step 10 revalidadas pelo conteúdo (D13); natural Step 10 × Step 12 (D16) | deslocamento uniforme de nível (−9 a −10 % de CML, QCR de 71,25 % para 75 %), sem mudança de ordem fora do piso |

### 3.2 Validação das rodadas (R8, TSBS; 8 variantes do Step 10 com 12 rodadas em D)

| Coorte | 3 rodadas vs 12 | 6 rodadas vs 12 |
|---|---|---|
| alinhada | **validado** (τ-b 0,905; mesmo empate; desvio máx. 1,75 % < 3,56 %) | **validado** (τ-b 1,0) |
| natural | limitação declarada (τ-b 0,43; empate muda na borda; desvio máx. 2,41 %) | limitação declarada (τ-b 0,43; desvio máx. 1,13 %, dentro do piso) |

As 3 rodadas de C em S3 ficam validadas na coorte alinhada. Na natural, a ordem dentro do empate não é interpretável.
Isso vale para S2 e S3.

### 3.3 Calibração entre máquinas

| Benchmark | Par | Base | Resultado |
|---|---|---|---|
| TPCx | B vs A, D vs A, D vs B | S0/S1 (Step 10, R5) | razão CML mediana de 0,77 a 1,05 (Step 11, Tabela 7) |
| TSBS | C vs A | piloto S1 (Step 10) | 0,983 (natural), 0,952 (alinhada) |
| TSBS | D vs C | piloto S1 (Step 12-E) | D/C = 1,008 (natural), 1,043 (alinhada); geral 1,025 → r_C/D = 0,975 |
| TSBS | D vs A | piloto S1 (Step 12-E) | D/A = 0,998 (natural), 0,997 (alinhada) |
| TSBS | D vs A | S2, 8 variantes (Step 10 em A × Step 12 em D) | D/A = 0,982 (natural), 0,968 (alinhada); alinhada: mesmo melhor e mesmo empate (τ-b 0,905); natural: τ-b 0,43 |

**Crescimento S2→S3 do TSBS calibrado por r_C/D**, como limite inferior por causa da censura em S3:
- natural: ≥ 2,39×;
- alinhada: ≥ 2,61×.

**Armazenamento S2→S3:** 10,1–10,3×, quase linear.

---

## 4. Ameaças à validade

1. **Protocolos diferentes entre S0/S1 e S2/S3.** O Step 7 é exaustivo, sem deadline; o Step 12 usa CML com deadline e
   empate por repetição. Os indicadores são comparáveis em direção, não em magnitude.
2. **Máquinas diferentes por escala (D11, D19).** TPCx S2 foi medido em B e S3 em D; TSBS S2 em D e S3 em C. As máquinas
   são réplicas com paridade verificada e calibração descritiva (pilotos e replicação A × D); nenhuma métrica mistura
   máquinas, exceto o crescimento calibrado.
3. **Censura no TSBS S3.** O deadline de 60 s trunca 12,5–25 % das consultas. A CML e o crescimento são limites
   inferiores. O regret secundário, só nas classes sem censura, é relatado.
4. **Coorte natural do TSBS plana.** Pisos A/A pequenos tornam significativas diferenças de ~1 %; a ordem dentro do
   empate não se replica entre rodadas (R8) nem entre máquinas (A × D).
5. **Reuso entre campanhas (TPCx, D13).** Os testes de Welch têm menos poder que os pareados, e a deriva das âncoras é
   da ordem do piso: ela muda o regret pontual, mas não o empate.
6. **Efeito de posição na ordem (TPCx S2).** Há uma queda de cerca de 8 % entre a 1ª e a 8ª posição da repetição. O
   contrabalanceamento a distribui, mas não a anula.
7. **Ambiente compartilhado.** Os 3 nós compartilham um host e um SSD. Em D, contêineres de outros usuários sem cpuset
   tiveram picos de CPU durante o TSBS S2; a guarda D18 passou em todas as janelas, e uma sensibilidade post hoc não muda
   nenhum indicador R9.
8. **Swap do cgroup.** Voltou a `max` por ação do systemd em C e em D. Em D, foi corrigido em ≤ 60 s, sem uso de swap.
   Em C, uma janela foi descartada e repetida.
9. **Instabilidade da máquina A.** As quedas de energia interromperam o TSBS S2 em A; a campanha foi refeita inteira em
   D (D19), e os dados parciais de A não entram em nenhuma métrica.
10. **Máquinas carregadoras diferentes no TSBS S3.** As variantes foram carregadas em B, C e D; o tempo de carga é
    calibrado pelo Raw de cada máquina, e os três Raw diferem em menos de 4 %.
11. **Partições acima de 100 MiB.** Foram medidas no TPCx S3 (até 322 MB), sem efeito de latência acima do piso A/A. No
    TSBS, a maior partição cresce de 6× a 11× nas variantes do HBench (até 7,0 MB), sem incorretas.

---

## 5. Arquivos deste Step

| Arquivo | Conteúdo |
|---|---|
| `TABLES_FOR_ARTICLE.md` | tabelas finais com notas em PT e EN |
| `ARTICLE_UPDATES_IS.md` | alterações numeradas para o artigo IS (inglês) |
| `ARTICLE_UPDATES_PT.md` | o mesmo para o artigo em português |
| `manifests/INPUTS.sha256` | hashes das entradas usadas |
| `manifests/HASHES_AFTER_*.sha256`, `manifests/HASHES_COMPARE.txt` | guarda de hashes (Steps 1–11 inalterados) |
