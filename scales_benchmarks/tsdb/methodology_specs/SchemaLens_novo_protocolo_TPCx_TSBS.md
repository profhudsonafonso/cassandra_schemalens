# SchemaLens Cassandra — novo protocolo experimental para TPCx e TSBS (S2/S3)

## 1. Contexto e objetivo

Este documento transfere para outro chat as decisões e propostas discutidas sobre a conclusão dos experimentos de séries temporais do SchemaLens Cassandra, descritos no manuscrito `schemalens_cassandra_artigo (2).pdf`, especialmente nas Seções 8.2, 8.6–8.11 e na Tabela 50.

O objetivo é concluir a avaliação nas escalas maiores dentro de um orçamento de tempo reduzido, preservando a semântica original das consultas, a seleção congelada em S0 e a validação de corretude. A estratégia escolhida na conversa é usar um **deadline por consulta lógica**, combinado com redução do conjunto de variantes e das rodadas, além de permitir a manutenção natural do Cassandra durante a ingestão TPCx.

**Status:** proposta de protocolo, ainda não implementada nem validada. Não apresentar projeções como resultados medidos.

## 2. Situação atual

| Benchmark | S0/S1 | S2/S3 | População S2 | População S3 |
|---|---|---|---:|---:|
| IoT | Completo | Completo | 900 dispositivos | 9.000 dispositivos |
| TPCx | Completo | Sem latência válida | 200 estações | 500 estações |
| TSBS | Completo, natural e alinhado | Sem latência válida | 4.000 hosts | 40.000 hosts |

Todas as escalas foram materializadas para armazenamento. TPCx S2 teve três tentativas rejeitadas por compactação induzida pela ingestão, incompatível com a guarda original. TPCx S3 e TSBS S2/S3 ficaram pendentes por duração estimada; TSBS S3 também exige um oráculo com memória limitada.

| Cenário | Armazenamento total das implantações, RF3 | Duração sequencial original estimada |
|---|---:|---:|
| TPCx S2 | 743,977 MB | 50–60 h |
| TPCx S3 | 1.854,349 MB | 180–280 h |
| TSBS S2 | 10.207,470 MB | 191 h (12 rodadas); 116 h (6 rodadas) |
| TSBS S3 | 103.434,215 MB | ≥790 h (3 rodadas) |

Os valores de armazenamento somam 10 implantações TPCx ou 25 TSBS, incluindo baseline e excluindo A/A; não são o espaço de um único banco nem o pico simultâneo. A campanha TSBS S1 levou efetivamente 19,8 h; as estimativas TSBS foram calibradas pelo fator 1,36, baseado nesse único ponto. Não há garantia de extrapolação.

## 3. Estratégia consolidada

| Parâmetro | TPCx S2/S3 | TSBS S2 | TSBS S3 |
|---|---|---|---|
| Deadline lógico proposto | 10 s | 30 s | 30 s |
| Variantes | 6 | 8 | 8 |
| Repetições | 5 preferencialmente; 3 se validado | 5 | 5 |
| Operações por repetição | 120 sondagens de leitura | 16 classes × 2 coortes × 6 rodadas | 16 classes × 2 coortes × 3 rodadas |
| População acessada | Original | Original | Original |
| Seleção Hbench | Congelada em S0 | Congelada em S0 | Congelada em S0 |
| Topologia | 3 nós, RF3, LOCAL_QUORUM | Igual | Igual |
| Corretude | Oráculo independente | Oráculo independente | Oráculo incremental/memória limitada |
| Flush/compactação natural | Permitidos e monitorados | Monitorados | Monitorados |

Os limites de 10 s e 30 s são propostas pragmáticas, não padrões oficiais dos benchmarks nem consenso da literatura. A escolha deve ser validada prospectivamente em S1 e congelada antes da campanha definitiva. Se 30 s inviabilizar a interpretação científica no piloto, avaliar 60 s antes de congelar o protocolo, considerando o prazo. Não ajustar limites por schema nem escolher o limite retrospectivamente para favorecer resultados.

## 4. TPCx: protocolo de ingestão concorrente

### Variantes propostas

1. H1 (`h_119222012d4e`): TS0, primeira recomendação analítica.
2. H2 (`h_3f1449e05468`): TS0 + TS3-3600, segunda recomendação analítica.
3. `h_bdd6bbdce69f`: TS1-60 + TS3-3600, vencedor interno em S1.
4. Baseline `b_tpcx_logical_raw`.
5. H1-AA.
6. Baseline-AA.

A avaliação original continha 9 variantes viáveis, 1 baseline e 2 A/A (12 no total). A redução para 6 foi recomendada para economizar tempo, não para recalcular regret global.

### Regras de execução

- Antes de cada repetição, garantir ambiente estável, sem atividades residuais de outras execuções.
- Manter ingestão e leitura concorrentes, mesmos parâmetros lógicos, mesmos eventos e janelas fechadas do workload original.
- Permitir flush de memtables para SSTables e compactação do keyspace medido provocados pela própria ingestão. Não rejeitar uma execução somente porque houve manutenção natural.
- Bloquear interferências externas, outras cargas e compactações de experimentos anteriores. Predefinir critérios de saúde, swap e pausas JVM; registrar todas as falhas. Não excluir seletivamente custos intrínsecos de um schema.
- Medir latência da consulta lógica completa, vazão de ingestão (eventos/s), erros, timeout e corretude.
- Monitorar contagens e duração de flush/compaction, bytes processados, backlog, número de SSTables, CPU, RAM, I/O e garbage collection.
- Reexecutar S1 com a nova regra para validar comparabilidade; se necessário, repetir S0. Manter a versão do protocolo identificada nos resultados.

**Atenção:** timeout de leitura não limita o tempo de ingestão. Com 6 variantes e 5 repetições, há 3.600 sondagens por escala, mas toda a ingestão prevista continua necessária. Com 3 repetições, há 2.160 sondagens. Não usar interrupção da ingestão como se fosse uma campanha completa.

## 5. TSBS: avaliação de escalabilidade com oito variantes

| Alias | ID/organização |
|---|---|
| H1 | `H_b232019d3428`: TS0 + TS5gm + TS6 |
| H2 | `H_a3de37f3ff0e`: TS0 + TS6 |
| H3 | `H_86ec1f5bf644`: TS0 + TS5gm + TS5hh + TS6 |
| H4 | `H_b9a08f03123b`: TS0 + TS2 + TS5gm + TS6 |
| H5 | `H_4829284e27af`: TS0 + TS2 + TS5gm + TS5hh + TS6 |
| Raw | `H_4c07db3d50ba`: somente TS0 |
| B | `B_tsbs_series_bigint`: baseline externo |
| H1-AA | Controle equivalente a H1 |

TS5gm = máximo global por minuto; TS5hh = máximo por host e hora; TS6 = agregação por dimensão temporal e host. Raw deve ser mantido porque é competitivo na coorte natural e foi excluído da seleção. A/A avalia ruído, não é candidato ao ranking.

Manter as 16 classes e as duas coortes: natural (principal) e alinhada (complementar). Não limitar artificialmente os hosts nem truncar resultados. Q10–Q12 e Q14–Q16 acessam toda a população; são os maiores candidatos a timeout. Q15 e Q16 podem usar LIMIT somente quando semanticamente equivalente ao contrato original.

| Protocolo | Operações medidas |
|---|---:|
| Original: 26 variantes × 16 × 2 × 12 rodadas × 5 repetições | 49.920 por escala |
| S2: 8 × 16 × 2 × 6 × 5 | 7.680 |
| S3: 8 × 16 × 2 × 3 × 5 | 3.840 |

Validar a redução de rodadas em S1, comparando estabilidade de ranking, métricas e incerteza com o protocolo completo. Manter aquecimento padronizado e também sujeito a deadline para evitar execução ilimitada. Três rodadas por repetição oferecem pouca resolução para p95/p99 por classe; explicitar a limitação.

### Oráculo S3

Implementar avaliação independente dos dados de origem com memória limitada, por exemplo DuckDB ou processamento por lotes. Agregar AVG usando soma e contagem, não média de médias. Validar equivalência do novo oráculo com o anterior nas escalas menores, incluindo janelas não alinhadas, máximos, predicados e últimos pontos. Não utilizar a resposta do Cassandra como seu próprio oráculo. Validar integralmente as respostas concluídas; respostas parciais não são sucessos.

## 6. Implementação do deadline lógico

O deadline deve abranger todo QueryPlan: chamadas CQL, páginas, retries, processamento e agregação no cliente até a entrega do resultado lógico completo. Não confundir com `LIMIT` de linhas, page size ou timeout individual de uma chamada CQL.

Exemplo: 1.000 chamadas CQL de 100 ms somam 100 s, embora nenhuma chamada isolada ultrapasse 10 s.

Pseudocódigo conceitual:

```python
start = monotonic()
deadline = start + logical_timeout_seconds
try:
    result = execute_query_plan(
        plan, parameters,
        deadline=deadline,
        # All statements, page fetches, retries and client work share this deadline.
    )
    elapsed = monotonic() - start
    if elapsed > logical_timeout_seconds:
        status = "timeout"
    else:
        status = "completed"  # provisional until oracle validation
        # Validate outside timed interval, consistently for every schema.
except LogicalDeadlineExceeded:
    status = "timeout"
    stop_submitting_new_work()
    cancel_or_drain_outstanding_work()
# Record errors and incorrect results separately from timeout.
# Do not start the next measurement while residual work contaminates it.
```

- Usar relógio monotônico; recalcular tempo restante antes de cada operação, limitar espera no driver ao orçamento remanescente.
- Configurar timeouts de servidor e driver de forma coerente e igual para todas as variantes. Verificar versão efetiva do Cassandra e driver antes de editar parâmetros (`read_request_timeout`, `range_request_timeout` etc. podem ter nomes/unidades dependentes da versão).
- Não permitir retries ou novas requisições após o deadline. Verificar também paginação, processamento CPU-bound e tarefas concorrentes.
- Cancelar/encerrar trabalho quando suportado; timeout no cliente não garante cancelamento no servidor. Se necessário, aguardar drenagem e registrar esse tempo fora da latência lógica, dentro da duração total da campanha.
- Separar deadline global atingido, erro do servidor/driver antes do prazo, erro de corretude e falha de infraestrutura. Não rotular todos como censura temporal.
- Não registrar a duração do timeout como latência real de uma resposta concluída.
- O pseudocódigo é especificação conceitual, não código executável nem API confirmada do projeto.

## 7. Métricas com censura temporal

Para N consultas submetidas e limite T:

- **QCR (Query Completion Rate):** 100 × consultas corretas concluídas dentro do prazo / N.
- **TR (Timeout Rate):** 100 × consultas censuradas por deadline / N.
- Reportar também taxa de erros e resultados incorretos separadamente.
- **CML (Capped Mean Latency):** média de min(t_i, T), para observações concluídas e censuradas pelo deadline. Uma execução censurada contribui T, sem afirmar que sua duração real é T. Erros não temporais precisam de política separada predefinida; não inventar latências para eles.
- Reportar média, p50, p95 e p99 das observações limitadas, identificando-as como métricas capped. Se o percentil atinge T, o percentil real não está identificado; informar o limite/censura, não apresentar T como latência exata. Estatísticas condicionais às consultas concluídas podem ser divulgadas separadamente, mas não usadas isoladamente para ranking.
- Manter pesos de classes originais e separar coortes. Para intervalos de incerteza, preservar pareamento e estrutura das repetições; não tratar todas as operações como independentes.

Exemplo com T=30 s:

| Schema | Observações | QCR | TR | Média das concluídas | CML |
|---|---|---:|---:|---:|---:|
| A | 1, 2, 3, 4, 5 s | 100% | 0% | 3 s | 3 s |
| B | 1, 1, 1 s, timeout, timeout | 60% | 40% | 1 s | 12,6 s |

Descartar timeouts favoreceria artificialmente B. CML mede desempenho sob orçamento, não latência média irrestrita. Sugestão de ranking a congelar antes da execução: apresentar QCR e CML conjuntamente; se precisar de uma ordem única, priorizar conclusão correta e usar CML como desempate, explicitando que é uma nova regra de seleção empírica sob orçamento, não o ranking original.

## 8. Orçamento de duração

### TSBS com deadline de 30 s

| Escala | Consultas medidas | Teto da soma das durações lógicas | Cenário ilustrativo: apenas 6 classes globais atingem 30 s |
|---|---:|---:|---:|
| S2 | 7.680 | 64 h | 24 h + consultas locais |
| S3 | 3.840 | 32 h | 12 h + consultas locais |
| Total | 11.520 | 96 h | 36 h + consultas locais |

O teto de 96 h diz respeito **somente à soma das durações medidas** se o deadline for efetivamente imposto. Não limita a duração total da campanha: aquecimento, carga, oracle, drenagem, preparação e falhas acrescentam tempo. O cenário de 36 h é ilustrativo, não previsão validada.

Sem deadline, a projeção proporcional com oito variantes seria ~35,7 h em S2 e ≥243 h em S3 (hipótese de custo médio semelhante entre variantes). Não usar essas projeções como medições.

### TPCx

Reduzindo de 12 para 6 variantes e mantendo 5 repetições, uma aproximação proporcional grosseira seria 25–30 h em S2 e 90–140 h em S3 (115–170 h acumuladas). Com 3 repetições, aproximadamente 69–102 h acumuladas, se o custo escalar proporcionalmente. O timeout de 10 s não garante redução da ingestão, e a alteração da guarda pode modificar a duração. Medir custo por variante no piloto; não assumir que reduzir variantes divide exatamente o tempo pela metade.

Se houver quatro computadores independentes com capacidade comparável, dividir campanhas ou blocos de repetições, com calibração, variantes de referência comuns e contrabalançamento por máquina. Não misturar resultados de hardware distinto sem controle. Uma topologia de três servidores físicos + cliente é uma condição experimental diferente do cluster Docker original.

## 9. O que será possível afirmar no artigo

Separar explicitamente:

1. **Exhaustive Design-Space Evaluation (S0/S1):** avaliação de todas as alternativas viáveis, regret interno, Ibest, Inear e retenção de Pareto globais no protocolo original.
2. **Large-Scale Selected-Schema Evaluation (S2/S3):** avaliação da escalabilidade das alternativas selecionadas e referências sob deadline, QCR, TR, CML, caudas censuradas, ingestão, armazenamento e comportamento físico.

Com subconjunto de H não é possível calcular regret global exato, Ibest/Inear globais ou retenção global de Pareto. Mesmo medir todas as variantes com timeouts não identifica automaticamente o ranking irrestrito. DR/DSR estrutural permanece calculável se seleção e universo permanecerem congelados. Métricas relativas ao subconjunto e ao orçamento podem ser apresentadas com nomes e escopo explícitos. Não substituir silenciosamente a métrica original por CML.

Reanalisar os dados brutos S0/S1 sob o mesmo deadline para comparação descritiva (censura retrospectiva não reproduz efeitos operacionais de cancelamento); fazer piloto prospectivo para verificar o novo protocolo.

## 10. Checklist de execução

- [ ] Inspecionar executor, scripts, configuração Cassandra, driver e logs atuais.
- [ ] Implementar deadline lógico e testes de paginação, retries, cancelamento e drenagem.
- [ ] Registrar status, elapsed, deadline, classe, coorte, parâmetros, variante, escala, seed, rodada, repetição, máquina, métricas operacionais e resultado do oráculo.
- [ ] Atualizar guardas TPCx sem eliminar controles de isolamento externo.
- [ ] Validar protocolo e deadlines em S1; validar 6/3 rodadas TSBS e eventual redução de repetições TPCx.
- [ ] Congelar manifesto com variantes, workload, seeds, limites, regras de falha, ordem, topologia e hash.
- [ ] Implementar e validar oráculo de memória limitada para TSBS S3.
- [ ] Executar S2, calibrar custo real por variante e planejar S3 sem alterar silenciosamente o protocolo.
- [ ] Executar S3; preservar registros brutos e checkpoints.
- [ ] Gerar tabelas por classe/coorte e agregadas com QCR, TR, erros, CML, p95/p99 capped, armazenamento e ingestão quando pertinente.
- [ ] Atualizar artigo, ameaças à validade e artefatos de reprodução.

## 11. Suggested English wording (for use after implementation and validation)

> To ensure experimental feasibility at larger scales, we designed a bounded query execution protocol with a fixed end-to-end deadline of 10 seconds for TPCx and 30 seconds for TSBS, applied uniformly across evaluated configurations. The deadline is enforced at the logical query level rather than at the individual CQL statement level, preserving the original query semantics and workload population. Timed-out queries are explicitly recorded as right-censored observations. We report query completion rate, timeout rate, and capped mean latency alongside appropriately labeled latency quantiles. Large-scale evaluation is restricted to the frozen selected configurations and predefined comparison variants; it does not establish exhaustive design-space regret or global optimality. Workload-induced flushes and compactions are permitted and monitored during TPCx concurrent ingestion and reads.

## 12. Referências e limites deste documento

- Manuscrito fornecido: `schemalens_cassandra_artigo (2).pdf`, Tabelas 24–26, 35–39, 42, 50; Seções 8.2, 8.6–8.11.
- Documentação CQL/Cassandra para conferência técnica: https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_yaml_file.html
- Discussão anterior mencionou exemplos de timeouts de 30/60 s em avaliações de bancos e 600 s em avaliações analíticas (Join Order Benchmark). Não foi realizada revisão sistemática; verificar as fontes primárias e seus protocolos antes de citar valores no artigo. Não há fundamento para afirmar que 10/30 s sejam limites oficiais ou os mais frequentes na literatura.
- Não houve inspeção do código, testes de implementação ou auditoria dos logs nesta etapa. Os parâmetros propostos, tempos e regras adicionais precisam de validação. Não modificar a semântica dos workloads para cumprir o prazo.

## 13. Instrução para o próximo chat

Utilize este documento como especificação inicial para inspecionar o repositório SchemaLens Cassandra, identificar os executores TPCx/TSBS, implementar o protocolo de deadline lógico e monitoramento, preparar manifests reproduzíveis e executar primeiro pilotos em S1. Preserve os resultados originais e não invente dados de S2/S3. Mostre os arquivos modificados, comandos de teste, critérios de validação e estimativa recalibrada antes da campanha definitiva.
