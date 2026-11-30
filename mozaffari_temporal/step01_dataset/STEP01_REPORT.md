# STEP 01 — Dataset Employees e escalas

> **Offline.** Sem MySQL, sem Cassandra, sem latência.
> **Fonte:** `datacharmer/test_db`, commit **`56a76a99ec409d70764319a97fa426f7ecaa1ffe`**, clonado em `source/test_db`
> (somente leitura, fora do git; SHA-256 de cada arquivo em `VALIDATION.json`).
> **Decisões aplicadas:** G7 (escalas) e G8 (determinismo) do GATE 00.

## 1. Validação oficial

Reproduzi em Python o procedimento do `test_employees_md5.sql`: contagem, mais o MD5 encadeado
`MD5(CONCAT_WS('#', crc, colunas…))` na ordem documentada.

| tabela | registros | MD5 encadeado = oficial |
|---|---|---|
| employees | 300.024 | sim |
| departments | 9 | sim |
| dept_manager | 24 | sim |
| dept_emp | 331.603 | sim |
| titles | 443.308 | sim |
| salaries | 2.844.047 | sim |
| **total** | **3.919.015** (~4 M, como no artigo) | **ALL_PASS** |

**SF1 canônico:** está em `scales_benchmarks_data/mozaffari_employees/SF1/*.csv.gz` (34 MB, fora do git; SHA-256 em
`CANONICAL_SF1_MANIFEST.json`).

## 2. Conversão para o TUML do contrato

| elemento TUML | origem no `test_db` |
|---|---|
| `Departments(dept_no, dept_name)` | `departments` |
| `Employees(emp_no, first_name, last_name, birth_date, gender, TimePoint)` | `employees`; o TimePoint é `hire_date` (INFERRED no contrato: é o único instante da classe `instantaneous/single`) |
| `salaries`, `titles` | conjuntos de `(valor, from, to)` |
| `Works` | `dept_emp` |
| `Manages` | `dept_manager` |

O sentinela `9999-01-01` ("vigente") é mantido, como no `test_db` e no código deles.

## 3. Escalas (regras declaradas a partir do §V-D; o código deles não as publica)

| escala | regra | registros |
|---|---|---|
| SF1 | original | 3.919.015 |
| SF2/4/6/8/10 horizontal | mesmos IDs; cada cópia c desloca **todas** as datas de validade em c·Δ, com Δ = 6.574 dias (1985-01-01 → 2003-01-01, cobre todas as datas não sentinela). O sentinela das cópias não finais é fechado no fim do bloco, para os blocos ficarem disjuntos. Atributos de classe (nomes, `birth_date`, `hire_date`) não mudam. | 7,84 M … 39,19 M |
| SF10 vertical | 10 empresas disjuntas: `emp_no + c·10⁶`, `dept_no` + `_v{c}`, timestamps iguais | 39,19 M |

**Armazenamento das escalas:** elas são **funções determinísticas do SF1** (`lib01.scaled`), sem aleatoriedade, e não são gravadas
em disco. `SCALE_MANIFEST.json` registra contagem e SHA-256 de cada fluxo de tabela, mais um SHA-256 por cópia. Quem carregar
(Step 06) regenera e confere.

**Verificações** (`NESTING_AND_DISJOINTNESS.json`, **ALL_PASS**):
- **Aninhamento:** SFa ⊂ SFb nos 15 pares horizontais. As cópias 0…a−2 são idênticas byte a byte; a cópia a−1 difere só pelo
  fechamento do sentinela, e isso é verificado.
- **Vertical:** a cópia 0 do SF10 vertical é igual ao SF1.
- **Disjunção:** todas as datas de cada cópia caem dentro do seu bloco; os IDs verticais não se sobrepõem.

## 4. Estatísticas pré-benchmark (Stage 2; `STAGE2_STATISTICS.json`/`.csv`)

### Conferência com a Tabela III (`TABLE_III_CHECK.csv`)

Os valores deles vêm do arquivo de entrada do código; o firewall não foi tocado.

| relação/direção | deles | calculado SF1 | observação |
|---|---|---|---|
| Works D→E | 36.845 | 36.844,8 (331.603/9) | igual |
| Works E→D | 1 | **1,105** | eles arredondam; ~10% dos empregados trocaram de departamento |
| Manages D→E | 3 | **2,667** (24/9) | arredondado |
| Manages E→D | 1 | 1,000 | igual |
| TI(Works), TI(Manages) | 1 | 1 | igual |

### Partições candidatas

Bytes lógicos LBP-1, sem overhead e sem compressão.

| escala | empregados / dept. | TI(Works) | maior partição de departamento com cópias de empregado | histórico de salários por empregado |
|---|---|---|---|---|
| SF1 | 300.024 / 9 | 1 | **85.707 linhas, 15,6 MB** (d005; média 6,7 MB) | 9,48 (máx. 18) |
| SF2_H | 300.024 / 9 | 2 | 171.414 linhas, 55,7 MB | 18,96 |
| SF4_H | 300.024 / 9 | 4 | 342.828 linhas, 209 MB | 37,9 |
| SF10_H | 300.024 / 9 | 10 | **857.070 linhas, 1,26 GB** | 94,8 (máx. 180) |
| SF10_V | 3.000.240 / 90 | 1 | 85.707 linhas, 16,0 MB | 9,48 |

- **Larguras médias (LBP-1, SF1):** `first_name` 6,2; `last_name` 7,2; `dept_name` 11,0; `title` 10,3; `emp_no` como texto 5,7;
  `dept_no` 4.
- **Payload de um empregado** com histórico completo: média de 169 B em SF1 e de 1.436 B em SF10_H.
- **Maior conjunto de referências** no lado do departamento (`works_emp_no` do d005): **1,17 MB numa única linha**. É um risco de
  célula/linha grande, que vai para o Step 03 (Eq. 18).

## 5. Achados que afetam passos seguintes

1. **Escala horizontal × DDL deles.** Na escala horizontal, o mesmo par (empregado, departamento) reaparece em cada bloco, com
   TI(Works) = SF. O DDL gerado por eles para `Works` (`Dur=durable, Freq=single`) usa `PRIMARY KEY (dept_no, emp_no)` em
   `Employees_Works_Departments`, então os intervalos repetidos **se sobrescreveriam**. O próprio artigo diz que o schema muda com
   o SF; para SF > 1, o TUML de `Works`/`Manages` precisa de `Freq=intermittent` (ST como clustering).
   **Proposta:** no Step 05, rodar o notebook deles com o TUML `intermittent` e TI medido por SF, e registrar isso.
2. **Crescimento super-linear das cópias.** Na escala horizontal, cada cópia de empregado dentro de um departamento carrega o
   histórico, que também cresce ×SF. A configuração tudo-desnormalizado vai de 0,12 GB lógicos em SF1 para 5,3 GB em SF10_H
   (×44).

## 6. Preflight de disco e projeção (`DISK_PREFLIGHT.json`, `CAPACITY_PROJECTION.csv`)

**Premissas** (rotuladas PROJEÇÃO):
- fator físico conservador de 3× o lógico por réplica;
- 16 configurações de Mozaffari residentes ao mesmo tempo por escala (32, com até 16 do SchemaLens);
- folga de compactação de 100% da maior configuração;
- commitlog de 8,59 GB por nó.

**Disponível:** 162,6 GB acima da reserva de 20%.

| escala | braço A (RF3), 16 configs | braço A, 32 configs | braço R (RF1), 32 configs |
|---|---|---|---|
| SF1 | 39,7 GB ✓ | 52,6 ✓ | 17,5 ✓ |
| SF2_H | 59,4 ✓ | 90,0 ✓ | 30,0 ✓ |
| SF4_H | 121,3 ✓ | 207,7 ✗ | 69,2 ✓ |
| SF6_H | 213,5 ✗ | 382,5 ✗ | 127,5 ✓ |
| SF8_H | 335,9 ✗ | 614,4 ✗ | 204,8 ✗ |
| SF10_H | 488,5 ✗ | 903,4 ✗ | 301,1 ✗ |
| SF10_V | 169,0 ✗ | 301,2 ✗ | 100,4 ✓ |

**A projeção estoura o disco** no braço A a partir do SF6_H e no SF10_V, com as configurações co-residentes. Pela regra do prompt
("se a projeção estourar o disco, pare"), **nenhuma dessas escalas será carregada**. A decisão fica no Step 06, com opções:
- medir as configurações em sequência, não co-residentes;
- substituir o fator 3× pelo fator medido no SF1;
- limitar o conjunto medido.

**O que segue sem uso de disco:** os Steps 02–05 são offline e continuam. SF1, que é a escala obrigatória, cabe em todos os
braços.

## 7. Testes e integridade

| item | resultado |
|---|---|
| `tests/test_step01.py` | **10/10** (contagens oficiais e MD5; negativo: MD5 detecta uma mudança; regras horizontal e vertical; contagens exatas; aninhamento e disjunção; negativo: sem a regra do sentinela, o aninhamento falha; Tabela III; TI horizontal = SF; preflight; firewall) |
| `manifests/STEP01_IO_SHA256.json` | entradas, saídas e dados fora do git |
| verificação dos freezes e hashes protegidos | no fechamento do step |
