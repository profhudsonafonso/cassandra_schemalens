# UPDATE 01: Pareto do TSBS S3 com 3 objetivos (pendência encerrada)

**Data:** 2026-12-14. **Origem:** pacote reenviado pela máquina C para D,
`step12_tsbs_S3_full_hostC_results.tar` (v2, sha256 `f4d97f9df78535ec87f180bd59bfab05ada99c29e4b04ad52f64de4cb5cd0621`,
`SHA256SUMS` interno conferido em D). Ele substitui a v1 (`13b649dd…565a`), que saiu com o Pareto de 3 objetivos
PENDENTE.

**Status em D:** já aplicado em 2026-12-14 nos relatórios de D (`step12_tsbs_final_report/`, `step13_final_full_universe/`,
`ARTICLE_UPDATES_IS/PT.md`), com a pasta `step12_tsbs_S3_full_hostC/` trocada pela v2 e `final12_tsbs.py` passando a ler
`three_objectives`. Os textos "Troque … por …" abaixo valem para o manuscrito e para cópias antigas dos relatórios.

**Instrução para quem for aplicar:** este arquivo lista **todas** as alterações que os relatórios e os textos do artigo
precisam por causa da pendência encerrada. Fora o que está listado aqui, nada muda.

---

## 1. O que aconteceu

- **A pendência.** O Pareto do TSBS S3 com 3 objetivos (leitura/CML, armazenamento, tempo de carga calibrado; R10/D17)
  dependia dos tempos de carga de 7 variantes carregadas na máquina B (N02, N05, N07, N09, N11, N14, N16), e B estava
  desligada.
- **A resolução.** B voltou. O `LOAD_TIMES.json` de B foi copiado para `inputs/LOAD_TIMES_B.json` (sha256
  `a74091ee2e4b13e8a9c1adb669a73a8438ccc4007f1f2ab1577f1ebc75a9a751`, igual ao da origem). Depois, `analyze12_C.py` rodou
  de novo.
- **Nada foi medido de novo.** Só mudaram o R10 com 3 objetivos, `analysis/PARETO_OBJECTIVES.csv` e a seção R10 de
  `ANALYSIS.json`.
- **O que ficou idêntico:** R9 (regret, Ibest, Ibest A/A, Inear, rank 1, top-3), censura, D16, crescimento, armazenamento,
  partições e todas as outras tabelas.
- **Registro em C:** `PROTOCOL_DEVIATIONS.md` de C, item S12C-PARETO3-RESOLVED.

### Calibração do tempo de carga (D17)

| Máquina carregadora | Raw de referência | Variantes |
|---|---|---|
| C | 1356,78 s | H1–H5, Raw, B (Step 10); N01, N13, N17 |
| D | 1382,94 s | N03, N04, N06, N08, N10, N12, N15, N18 |
| B | 1332,60 s | N02, N05, N07, N09, N11, N14, N16 |

Os três Raw diferem em menos de 4 %. A carga calibrada vai de 1,00 (Raw, N04) a 1,53 (N13, N16).

Tempos de carga das 7 variantes de B:

| Variante | Carga (s) | Calibrada |
|---|---|---|
| N02 | 1814,5 | 1,362 |
| N05 | 1647,1 | 1,236 |
| N07 | 1601,4 | 1,202 |
| N09 | 1595,5 | 1,197 |
| N11 | 1878,1 | 1,409 |
| N14 | 1787,8 | 1,342 |
| N16 | 2034,6 | 1,527 |

### Resultado R10 no TSBS S3 (3 objetivos: análise principal)

| Coorte | Fronteira estrita | H na estrita | Retenção estrita | Fronteira ε | H na ε | Retenção ε |
|---|---|---|---|---|---|---|
| natural | N04, N06, N09, N10, N17, Raw | nenhum | **0,00** | N04, N06, N09, Raw | nenhum | **0,00** |
| alinhada | H1, H2, H3, H5, N04, Raw | H1, H2, H3, H5 | **0,67** | H1, N04 | H1 | **0,50** |

Para comparação, o Pareto com 2 objetivos (leitura e armazenamento), usado como provisório e que passa a ser só
sensibilidade, dava:
- natural: 0,00 / 0,00;
- alinhada: 0,60 / 0,50 (fronteira estrita {H1, H3, H5, N04, Raw}).

Os valores de ε são: leitura = piso A/A (0,34 % na natural, 0,16 % na alinhada), armazenamento = 0,02, carga = 0,0496.

### Efeito líquido nos números do artigo

| Célula | Antes (2 objetivos, provisório) | Agora (3 objetivos, final) |
|---|---|---|
| TSBS natural S3 | 0,00 / 0,00 | 0,00 / 0,00 (**sem mudança**) |
| TSBS alinhada S3 | 0,60 / 0,50 | **0,67** / 0,50 |

**Leitura:**
- **Natural:** nenhum membro do HBench está em nenhuma fronteira, com 2 ou 3 objetivos. O terceiro objetivo acrescenta
  N04 e N10 à fronteira estrita.
- **Alinhada:** o HBench ocupa 4 das 6 posições da fronteira estrita. H2 entra pela carga rápida (1,02).
- **Nas duas coortes,** as fronteiras ε são iguais com 2 e 3 objetivos.
- **Todas as conclusões continuam válidas:**
  - a faixa de retenção estrita da alinhada (0,57–0,67 em S0–S3) se mantém;
  - a faixa geral (0,29–1,00) se mantém;
  - a frase "o HBench fica fora da frente natural em S0, S1 e S3" se mantém.

---

## 2. Alterações nos textos do artigo

### 2.1 Artigo IS, em inglês (`ARTICLE_UPDATES_IS.md`)

**IS-1 (Tabela 6), linha TSBS-A S3.** Troque
```
TSBS-A   & S3$^\S$ & 24 & 5 & 79.2\% & 0.00\% & yes & yes & yes & yes & 0.60$^\P$ \\
```
por
```
TSBS-A   & S3$^\S$ & 24 & 5 & 79.2\% & 0.00\% & yes & yes & yes & yes & 0.67 \\
```
Na linha TSBS-N S3, troque `0.00$^\P$` por `0.00`.

**IS-1, nota $^\P$.** Remova a nota
> $^\P$Two-objective Pareto (read, storage); the three-objective version awaits the load times of seven variants loaded
> on machine B.

Se quiser registrar a calibração, acrescente à nota $^\S$:
> Load time in the three-objective Pareto front is calibrated by the Raw deployment of the same loading machine (B, C or
> D; Raw times within 4\% of each other).

**IS-4 (`tab:8d-par`).** Troque
```
tsbs\_natural & S3$^\S$ & 0.00$^\P$ & 0.00$^\P$ & n/c \\
tsbs\_aligned & S3$^\S$ & 0.60$^\P$ & 0.50$^\P$ & n/c \\
```
por
```
tsbs\_natural & S3$^\S$ & 0.00 & 0.00 & n/c \\
tsbs\_aligned & S3$^\S$ & 0.67 & 0.50 & n/c \\
```

**IS-6 (subseção de larga escala), opcional.** A frase
> The strict Pareto front of the natural cohort is decided by storage and load time (Raw and N04), as already at S0/S1.

continua correta. Para mais precisão, pode ser trocada por:
> The strict Pareto front of the natural cohort is decided by storage and load time (Raw and N04), as already at S0/S1;
> at S3 it also contains the fastest non-HBench readers (N06, N09, N10, N17), and no HBench member is on it. In the
> aligned cohort four of the six strict-front deployments are HBench members (retention 0.67).

**IS-8 (limitações).** Remova a frase
> The three-objective Pareto front at TSBS S3 is pending; the two-objective front is reported.

Ela não é substituída: não há mais pendência.

### 2.2 Artigo em português (`ARTICLE_UPDATES_PT.md`)

**PT-1 (Tabela 6).**
- Na linha `TSBS-A & S3$^\S$ …`, troque `0,60$^\P$` por `0,67`.
- Na linha `TSBS-N & S3$^\S$ …`, troque `0,00$^\P$` por `0,00`.
- Remova a nota
  > $^\P$Pareto com dois objetivos (leitura e armazenamento); a versão com três objetivos aguarda os tempos de carga de
  > sete variantes carregadas na máquina B.
- Opcional, na nota $^\S$:
  > O tempo de carga na frente de Pareto com três objetivos é calibrado pelo Raw da mesma máquina carregadora (B, C ou
  > D; os tempos do Raw diferem em menos de 4\%).

**PT-4 (`tab:8d-par`).**
- Troque "TSBS alinhada S2 0,67/0,50 e S3 0,60/0,50$^\P$" por "TSBS alinhada S2 0,67/0,50 e S3 0,67/0,50".
- Troque "S3 0,00/0,00$^\P$" por "S3 0,00/0,00".

**PT-6, opcional.** Equivalente ao IS-6. Depois de "A frente de Pareto estrita da coorte natural é decidida por
armazenamento e tempo de carga (Raw e N04), como já em S0/S1", acrescente:
> ; em S3 ela inclui também as implantações fora do HBench com leitura mais rápida (N06, N09, N10, N17), e nenhum membro
> do HBench está nela. Na coorte alinhada, quatro das seis implantações da frente estrita são membros do HBench
> (retenção de 0,67).

**PT-8 (limitações).** Remova a frase
> A frente de Pareto com três objetivos no TSBS S3 está pendente; a frente com dois objetivos é relatada.

---

## 3. Alterações nos relatórios (Markdown)

Caminhos relativos a `cassandra_schemalens/scales_benchmarks/tsdb/`.

### 3.1 `step13_final_full_universe/TABLES_FOR_ARTICLE.md` (Tabelas F1 PT e EN)

- **Linha TSBS alinhada / aligned S3ᶜ:**
  - PT: troque `0,60 / 0,50ᵈ` por `0,67 / 0,50ᵈ`;
  - EN: troque `0.60 / 0.50ᵈ` por `0.67 / 0.50ᵈ`.
- **Linha TSBS natural S3ᶜ:** mantenha `0,00 / 0,00ᵈ`.
- **Nota ᵈ, PT:** troque por
  > ᵈ Pareto com 3 objetivos (leitura, armazenamento e carga calibrada pelo Raw da máquina carregadora: B, C ou D). Com
  > 2 objetivos (sensibilidade): 0,00 / 0,00 (natural) e 0,60 / 0,50 (alinhada).
- **Nota ᵈ, EN:** troque por
  > ᵈ Three-objective Pareto (read, storage, load time calibrated by the Raw deployment of the loading machine: B, C or D).
  > Two-objective sensitivity: 0.00 / 0.00 (natural), 0.60 / 0.50 (aligned).

### 3.2 `step13_final_full_universe/STEP13_FINAL_REPORT.md`

- **Lista de entradas:** troque `step12_tsbs_S3_full_hostC/` (C, `13b649dd…565a`) por (C, v2, `f4d97f9d…0621`).
- **Bloco "Pendência única":** troque por
  > **Atualização (2026-12-14):** a pendência única desta consolidação, o Pareto do TSBS S3 com 3 objetivos, foi
  > encerrada. A máquina B voltou, os tempos de carga de suas 7 variantes foram copiados para C, e `analyze12_C.py` rodou de
  > novo, sem medição nova. Única mudança: retenção estrita da coorte alinhada em S3, de 0,60 para 0,67. Ver
  > `UPDATE_01_PARETO3_TSBS_S3.md`.
- **Tabela da Seção 2, linha "TSBS alinhada | S3":** troque `0,60 / 0,50 ²` por `0,67 / 0,50 ²`.
- **Nota ²:** troque por
  > ² Pareto com 3 objetivos (carga calibrada pelo Raw da máquina carregadora B, C ou D); com 2 objetivos: 0,60 / 0,50 na
  > alinhada.
- **Limitações, item 10:** troque "**Pareto do TSBS S3 com 3 objetivos pendente** (máquina B desligada)." por
  > **Máquinas carregadoras diferentes no TSBS S3.** As variantes foram carregadas em B, C e D. O tempo de carga é
  > calibrado pelo Raw de cada máquina; os três Raw diferem em menos de 4 %.
- **Item 6 (Pareto):** sem mudança. A faixa 0,29–1,00 e a frase "fora dela em S0, S1 e S3" continuam corretas.

### 3.3 `step12_tsbs_final_report/STEP12_TSBS_FINAL_REPORT.md`

- **Bloco inicial "Pendência declarada":** troque pelo mesmo texto de atualização da Seção 3.2.
- **Tabela da Seção 1 e Tabela 6 do final:** na linha "alinhada | S3", troque `0,60 / 0,50 ²` por `0,67 / 0,50 ²`.
- **Nota ²** (as duas ocorrências, perto das linhas 49 e 161): troque por
  > ² Pareto com 3 objetivos (leitura, armazenamento e carga calibrada pelo Raw da máquina carregadora).
- **Seção 2.1:** sem mudança. "Retenção estrita entre 0,57 e 0,67" e "0 em S0, S1 e S3" continuam corretas.
- **Limitações, item 8:** troque "**Pareto de S3 com 3 objetivos pendente** (B desligada)…" por
  > **Pareto de S3 com 3 objetivos** calculado com carga calibrada por máquina carregadora (B, C, D); a pendência foi
  > encerrada em 2026-12-14.

### 3.4 `step12_tsbs_final_report/TABLES_FOR_ARTICLE_TSBS.md` (Tabela S1 PT e EN)

- **Linha alinhada / aligned S3‡:**
  - PT: troque `0,60 / 0,50§` por `0,67 / 0,50§`;
  - EN: troque `0.60 / 0.50§` por `0.67 / 0.50§`.
- **Nota §, PT:** troque por
  > § Pareto com 3 objetivos (leitura, armazenamento e carga calibrada pelo Raw da máquina carregadora: B, C ou D).
- **Nota §, EN:** troque por
  > § Three-objective Pareto (read, storage, load time calibrated by the Raw deployment of the loading machine).

### 3.5 `step12_tsbs_final_report/PROTOCOL_DEVIATIONS.md`

- **Item F3:** troque por
  > F3 | Pareto de S3 na Tabela 6 | entrou primeiro com 2 objetivos, porque os tempos de carga de B faltavam. Em
  > 2026-12-14, B voltou e C recalculou o R10 sem medição nova (S12C-PARETO3-RESOLVED). A Tabela 6 passou a usar 3
  > objetivos. Única mudança: retenção estrita da alinhada em S3, de 0,60 para 0,67. A regra não foi alterada.

### 3.6 Arquivos de dados (se forem regenerados)

- **`step12_tsbs_final_report/analysis/TABLE6_TSBS.csv` e `FINAL_TSBS.json`:**
  - na linha aligned S3, `pareto_strict` muda de 0.6 para 0.6667;
  - `pareto_note` passa a ser "3 objetivos".
- **Pasta `step12_tsbs_S3_full_hostC/` em D:** ainda é a v1. Para atualizar, troque-a pelo conteúdo da v2, que está em
  `/home/hudson/schemalens/inbox/step12_tsbs_S3_full_hostC_results.tar`.

---

## 4. Verificação (valores lidos de `analysis/ANALYSIS.json` da v2 de C)

```
R10.aligned.three_objectives.strict_front    = [H1, H2, H3, H5, N04, Raw]  strict_retention = 0.6667
R10.aligned.three_objectives.eps_front       = [H1, N04]                   eps_retention    = 0.5
R10.natural.three_objectives.strict_front    = [N04, N06, N09, N10, N17, Raw]  strict_retention = 0.0
R10.natural.three_objectives.eps_front       = [N04, N06, N09, Raw]            eps_retention    = 0.0
```
