# Correção de nomenclatura: DSR × DStR

O relatório do Step 5 (`STEP05_REPORT.md`, §15) e os arquivos `manifests/STEP05_SUMMARY.json` e
`analysis/PRESERVATION_METRICS.json` chamaram de **DSR** a *taxa de estabilidade de decisão*. Na campanha, porém, DSR é a sigla
de *Design-Space Reduction*. A partir do Step 6 as duas grandezas ficam separadas:

| sigla | nome | definição | depende de medição? |
|---|---|---|---|
| **DSR** | Design-Space Reduction | `1 − |HBench| / |H|` | não (estrutural) |
| **DStR** | Decision Stability Rate | fração dos critérios de decisão pré-declarados que não mudam entre dois cenários | sim (latência nos dois cenários) |

Valores (V3 congelado): DSR IoT = 1 − 1/3 = 0,667; TPCx = 1 − 2/9 = 0,778; TSBS = 1 − 5/24 = 0,792 (coincide com o campo
`reduction` dos Steps 4/5). DStR do Step 5 (RF1 → RF3; critérios Top-1 estrito, Top-1 no ruído, Top-3, near-best 5%): 1,00 nos
quatro casos — é o valor que o Step 5 publicou como "DSR".

Os arquivos históricos não foram alterados (estão no snapshot protegido); nenhum resultado medido mudou. O Step 6 não calcula
DStR, porque não mede latência.
