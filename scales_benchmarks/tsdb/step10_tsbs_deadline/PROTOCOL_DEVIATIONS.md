# PROTOCOL_DEVIATIONS — TSBS-DL-1.0 (máquina A, S2)

| ID | Mudança | Natureza | Aplica-se a este S2 |
|---|---|---|---|
| D1 | Deadline lógico por consulta: 60 s no TSBS (regra R1), sobre o QueryPlan inteiro; censura, QCR, TR, CML e quantis limitados | protocolo novo | sim |
| D2 | Subconjunto de 8 variantes (H1–H5, Raw, B, H1-AA) | escopo; sem regret global | sim |
| D3 | Rodadas: 6 em S2 (3 em S3); R2 não atingido, redução mantida e limitação declarada | escopo | sim |
| D4 | Compactação/flush da keyspace medida permitidos (TPCx) | regra de admissão | não (TPCx) |
| D5 | Outbox em lotes (TPCx) | contabilidade do cliente | não (TPCx) |
| D6 | Estado semente por snapshot (TPCx) | preparação | não (TPCx) |
| D7 | DROP de keyspaces de execuções novas (TPCx) | ambiente | não (TPCx) |
| D8 | Oráculo em lotes pré-calculado por consulta; conferência pós-janela de todas as respostas | momento da validação | sim |
| D9 | Aquecimento de 1 rodada, sujeito ao deadline | preparação | sim |
| D10 | TSBS S3 só na coorte natural | escopo | não em S2 (S2 mede as duas coortes) |
| D11 | S2 na máquina A, S3 na máquina C (réplica), calibração em S1 | ambiente | sim (S2 = máquina A, a mesma do Step 7) |
| D12 | Inferência principal no nível da repetição | análise | sim |

## Justificativas

- **D1:** As consultas de população inteira crescem linearmente com os hosts (Step 7: ~10,2× de S0 para S1); sem limite, TSBS S2 levaria ~116–191 h. O deadline cobre chamadas, páginas, retries e processamento no cliente; timeout é resultado (R6), nunca latência imputada.
- **D2:** Redução de 26 para 8 variantes por orçamento. Mantidos os 5 HBench, o Raw (competitivo na coorte natural e fora da seleção), o baseline externo B e o controle A/A. Sem regret, Ibest, Inear ou Pareto globais.
- **D3:** Orçamento. A subamostragem do S1 (R2) não atingiu τ ≥ 0,8 na coorte natural (0,52), que é plana; o conjunto de empate do melhor se manteve. A redução foi mantida e a limitação é declarada.
- **D8:** Remove a pré-checagem por variante (2,85 h no S1) e a comparação dentro do laço. O oráculo em lotes é idêntico ao atual em S0, S1 e S2 (416/416 instâncias por escala, igualdade exata); toda resposta concluída é conferida depois da janela.
- **D9:** Uma rodada de aquecimento por repetição, também limitada pelo deadline, em vez de 2 rodadas sem limite.
- **D11:** O S2 foi medido na própria máquina A (a do Step 7); o S3 vai para a máquina C, réplica com a mesma imagem e configuração (cápsula), com calibração descritiva em S1 (R5).
- **D12:** As 5 repetições a frio são as unidades experimentais; IC t (n = 5) e bootstrap pareado sobre repetições.

Os desvios D4–D7 pertencem ao protocolo TPCX-DL-1.0 (máquinas B e D); D10 aplica-se ao S3 (máquina C).
