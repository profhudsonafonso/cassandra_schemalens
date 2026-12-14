# Auditoria das propriedades de Pareto (Step 8D)

**Código auditado:**
- `methodology/protocolo_v1/method_eval.measured_pareto` (estrito);
- `step08_final_analysis/pareto_analysis/pareto8.eps_dom` e o cálculo da fronteira com tolerância.

Os resultados históricos não foram alterados. `pareto8d.py` reutiliza `scenario_data()` e `eps_dom()` sem modificação.

## Regra

- **Estrita:** a domina b ⇔ ∀o a_o ≤ b_o e ∃o a_o < b_o. Objetivos: leitura (ms), armazenamento (bytes vivos nas 3 réplicas) e
  escrita (segundos de carga; ingestão no TPCx), todos minimizados.
- **Com tolerância:** a ε-domina b ⇔ ∀o a_o ≤ b_o(1+ε_o) e ∃o a_o(1+ε_o) < b_o. A forma é multiplicativa, sem divisões.

## Propriedades verificadas (testes `test_f01`, `test_f02`)

| propriedade | resultado |
|---|---|
| igualdade em todos os objetivos | nenhuma dominância, estrita ou com ε; os dois pontos ficam na fronteira |
| valores ausentes (`None`) | `TypeError` tanto em `measured_pareto` quanto em `eps_dom`: **falha explícita**, sem tratamento silencioso. Os dados históricos não têm ausentes (`PARETO_AUDIT.json`: `missing_values = 0`) |
| denominador zero | a regra não divide; valores 0 funcionam. Só as **diferenças relativas** de `HBENCH_DOMINATORS.csv` dividem por b_o, e nenhum b_o é zero |
| dominância recíproca com ε | impossível: o objetivo com a_o(1+ε) < b_o contradiz b_o ≤ a_o(1+ε) |
| transitividade | **não vale**: a=(1,0; 1,19), b=(1,2; 1,09), c=(1,4; 1,0) com ε = 10%: a ≻ b e b ≻ c, mas a não ≻ c (a folga acumula) |
| ciclos | **possíveis** com 3 objetivos: x=(1,00; 1,05; 1,11), y=(1,11; 1,00; 1,05), z=(1,06; 1,11; 1,00), ε = 10%: x ≻ y ≻ z ≻ x |
| fronteira com tolerância vazia | possível (o ciclo acima produz fronteira vazia) |

## Defeito latente (não disparado)

Em `pareto8.main`, uma fronteira com tolerância vazia (`nfront == []`) seria registrada como `UNAVAILABLE`, e
`len(set(nfront) & set(hb)) / len(nfront)` lançaria `ZeroDivisionError`.

- **Dados reais:** nenhum cenário produziu fronteira vazia, ciclo de 3 ou par recíproco (`EPS_DOMINANCE_CYCLES.csv`,
  `PARETO_SENSITIVITY_REVISED.csv`), então os resultados históricos não são afetados.
- **Correção no 8D:** `pareto8d.py` registra `EMPTY_FRONTIER` em vez de uma retenção.

## Natureza retrospectiva do diagnóstico com tolerância

`NOISE_AWARE_DEFINITION.json` foi gravado em 2026-11-29 às 18:58:54 UTC, antes de `NOISE_AWARE_FRONTIER.csv` (18:59:56). Mas foi
gravado **depois** de `PERFORMANCE_BY_SCALE.csv` do Step 7 (18:43:01) e de toda a campanha.

A formulação correta é: "a definição foi registrada antes do cálculo do diagnóstico com tolerância, não antes da campanha de
desempenho". O diagnóstico é retrospectivo; o resultado primário continua sendo o Pareto estrito.

## Sensibilidade (`PARETO_SENSITIVITY_REVISED.csv`)

**Varredura:** multiplicadores k ∈ {0; 0,5; 1; 1,5; 2} sobre o vetor ε histórico, em três variantes (todos os objetivos; só
leitura; leitura e armazenamento).
- k = 0 reproduz o Pareto estrito em todos os cenários;
- k = 1 reproduz o diagnóstico do Step 8.

**O tamanho da fronteira não é monotônico em k:** um ε maior facilita a condição "∀o", mas dificulta a condição estrita "∃o". No
TPCx S0 a fronteira tem 4, 2, 6, 8 e 9 pontos para k = 0…2.

**TSBS natural:** a retenção é **0 em todo k e em toda variante**. Esse resultado não depende do limiar.

## Estudo de caso TSBS (`PARETO_CASE_STUDY.csv`)

| coorte | escala | implantação | tabelas | HBench | leitura ms | armaz. MB | carga s |
|---|---|---|---|---|---|---|---|
| natural | S1 | H_4c07db3d50ba | ts0 | — | 883,25 | 28,5 | 21,48 |
| natural | S1 | H_b232019d3428 | ts0 + ts5_global + ts6 | #1 | 894,11 | 30,8 | 24,68 |
| natural | S1 | H_4829284e27af | ts0 + ts2 + ts5_global + ts5_max + ts6 | #5 | 899,47 | 46,9 | 33,12 |
| alinhada | S1 | H_4c07db3d50ba | ts0 | — | 895,64 | 28,5 | 21,48 |
| alinhada | S1 | H_b232019d3428 | ts0 + ts5_global + ts6 | #1 | 433,82 | 30,8 | 24,68 |
| alinhada | S1 | H_4829284e27af | ts0 + ts2 + ts5_global + ts5_max + ts6 | #5 | 431,70 | 46,9 | 33,12 |

**Coorte natural (S1):** H_4c07 domina estritamente H_b232 e H_4829.
- **Leitura:** H_b232 é só 1,2% mais lento que H_4c07, dentro do piso de 2,6%.
- **Armazenamento:** H_b232 ocupa 8,1% a mais, porque carrega as tabelas TS5/TS6.
- **Carga:** H_b232 demora 14,9% a mais, pelas mesmas tabelas.

**Coorte alinhada (S1):** as tabelas auxiliares servem as rotas, e H_b232 lê **51,6% mais rápido**. Nenhuma das três implantações
domina outra.

**Conclusão:** a dominância na coorte natural é um **compromisso real** de armazenamento e duração da carga, pago para servir a
coorte alinhada; não é ruído. Atribuir a retenção zero apenas ao ruído de leitura estaria errado. O objetivo de escrita (tempo
operacional do carregador) tem ruído alto (ε_write de 39–44% no IoT), então a diferença de carga isolada é fraca. A diferença de
armazenamento (medida, determinística) basta para a dominância.
