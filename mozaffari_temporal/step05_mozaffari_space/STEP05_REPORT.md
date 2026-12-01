# STEP 05 — Espaço de Mozaffari, equivalência estrutural e conjunto medido (offline)

## 1. As 16 configurações, geradas pelo código deles

`space05.py` executa as células do notebook **sem modificação**. Só as duas funções de custo são substituídas por funções que impõem
a decisão de cada configuração, de modo que `map_relationship_to_edge`, o SDG e o Algoritmo 2 são o código deles.

**Rótulo:** D/R por direção Q1 Q2 Q3 Q4.

| papel | configuração | direções desnormalizadas | confere com o artigo |
|---|---|---|---|
| MZF(W1) = DEN | DDDD | 4 | sim |
| MZF(W2) | DDDR | 3 | "três de quatro" ✓ |
| MZF(W3) | DDRR | 2 | — |
| MZF(W4) | DRRR | 1 | "uma de quatro" ✓ |
| MZF(W5) = REF | RRRR | 0 | sim |

**Conferência com o Step 00:** o DDL de MZF(Wi) é **estruturalmente idêntico** ao das execuções de custo do Step 00. Os bytes
diferem só na ordem das colunas.

**Achado F-MZF-SET-ORDER:** o gerador deles itera `set`s do Python, cuja ordem muda entre processos. O DDL **medido** é o arquivo
`configs/<id>/generated.cql` registrado no pré-registro, com hash.

**Escolha por escala (`MZF_BY_SCALE.csv`):** o custo deles muda W4 para DDRR a partir do SF6_H (TI ≥ 6). Para W3 **não** muda no SF4.
O artigo afirma "3 de 4 em SF4" para W3; isso **não foi reproduzido** com TI(relação) = SF, medido no Step 01.

## 2. Equivalência estrutural (`EQUIVALENCE.csv`, `LAMBDA.json`)

**Layout canônico λ:** (semântica da linha, âncora da partição, clustering, conjunto de colunas semânticas no TUML).

**Resultado: nenhum λ do SchemaLens é igual a uma configuração de Mozaffari.** O SchemaLens copia só os atributos projetados, sem os
históricos de salário e cargo nas cópias. Mozaffari aninha esses históricos e as referências como conjuntos.

**Equivalência de padrão de acesso** (leitura única ↔ desnormalizado; leitura + leituras pontuais por linha ↔ referenciação):
- `h1(W1)` ~ DDDD;
- **`h1(W2–W4)` = `h1(SL-única)` ~ DDRR = MZF(W3)**;
- as implantações C6-R ~ DDDR, DDRD e DDDD.

## 3. Conjunto medido (`MEASURED_SET.json`)

| grupo | membros | escalas |
|---|---|---|
| SchemaLens | `35986e6040` (h1 W1), `5deb421c87` (h1 W2–W4 e SL-única), `d0792827c3` (h1 W5) | todas |
| C6-R | `40c81f7198`, `0042ba907d`, `9da8d09b4b` | só SF1, braço A |
| Mozaffari | as 16 configurações | todas |
| A/A | cópias dos 3 h1 e dos 5 MZF(Wi) | todas |

**Deduplicação por λ:** nenhuma fusão foi feita.

## 4. Pré-registro

`PREREGISTRATION_MZF.json` foi gravado em modo exclusivo **antes de qualquer medição**, com SHA-256 `4b8dbae4…`. Ele contém:
- o conjunto medido concreto e os hashes de `MEASURED_SET`, `EQUIVALENCE`, `LAMBDA` e `MZF_SPACE`;
- H, H_bench e h1;
- braços, cliente simétrico, reposição de estado, protocolos, orçamento e métrica de decisão;
- critério H1, regras de invalidação, tempo-limite e rodadas reduzidas.

**Cliente original deles:** não roda contra o DDL gerado (placeholder de keyspace, nomes de tabela editados à mão, conjuntos em
texto JSON). Isso está documentado, e o comportamento dele é emulado pela sensibilidade `AS_PUBLISHED_FIRST_PAGE` do braço R.

## 5. Testes

`tests/test_step05.py`: 3/3.
