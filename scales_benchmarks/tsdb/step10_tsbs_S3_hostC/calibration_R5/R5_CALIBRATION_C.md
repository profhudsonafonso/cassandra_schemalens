# Calibração descritiva R5 — piloto S1 C vs piloto S1 A

Descritiva (R5), **não é gate**. Mesmo piloto que A: S1, 6 rodadas, deadline 60 s, 5 repetições, coortes natural+aligned, 8 variantes. Tag C `c10a01`, tag A `d10a01`. 5/5 janelas VALID em C, 0 incorretas, 0 timeouts, 0 erros.

| coorte | variante | CML A (s) | CML C (s) | C/A | p95 A | p95 C | QCR A/C | TR A/C |
|---|---|---|---|---|---|---|---|---|
| aligned | B | 1.4705 | 1.4651 | 0.996 | 7.590 | 8.215 | 100/100 | 0/0 |
| aligned | H1 | 0.4271 | 0.4133 | 0.968 | 3.157 | 2.365 | 100/100 | 0/0 |
| aligned | H1-AA | 0.4320 | 0.3993 | 0.924 | 3.182 | 2.284 | 100/100 | 0/0 |
| aligned | H2 | 0.4666 | 0.4460 | 0.956 | 3.698 | 2.556 | 100/100 | 0/0 |
| aligned | H3 | 0.4423 | 0.4208 | 0.952 | 3.540 | 2.850 | 100/100 | 0/0 |
| aligned | H4 | 0.4295 | 0.4064 | 0.946 | 3.288 | 2.362 | 100/100 | 0/0 |
| aligned | H5 | 0.4361 | 0.4151 | 0.952 | 3.210 | 2.397 | 100/100 | 0/0 |
| aligned | Raw | 0.8448 | 0.8045 | 0.952 | 4.473 | 4.064 | 100/100 | 0/0 |
| natural | B | 1.5559 | 1.6541 | 1.063 | 7.475 | 8.262 | 100/100 | 0/0 |
| natural | H1 | 0.8500 | 0.8638 | 1.016 | 4.519 | 4.735 | 100/100 | 0/0 |
| natural | H1-AA | 0.8588 | 0.8295 | 0.966 | 4.564 | 4.327 | 100/100 | 0/0 |
| natural | H2 | 0.8530 | 0.8457 | 0.991 | 4.541 | 4.746 | 100/100 | 0/0 |
| natural | H3 | 0.8514 | 0.8263 | 0.971 | 4.497 | 4.741 | 100/100 | 0/0 |
| natural | H4 | 0.8505 | 0.8053 | 0.947 | 4.390 | 3.864 | 100/100 | 0/0 |
| natural | H5 | 0.8486 | 0.8268 | 0.974 | 4.519 | 4.493 | 100/100 | 0/0 |
| natural | Raw | 0.8404 | 0.8369 | 0.996 | 4.555 | 4.349 | 100/100 | 0/0 |

- Razão C/A do CML: mediana 0.967 (mín 0.924, máx 1.063).
- Kendall τ da ordem por CML (8 variantes): natural 0.214, aligned 0.786.
- Ordem R4 A: {'aligned': ['H1', 'H4', 'H5', 'H3', 'H2', 'Raw', 'B'], 'natural': ['Raw', 'H5', 'H1', 'H4', 'H3', 'H2', 'B']}; C: {'aligned': ['H4', 'H1', 'H5', 'H3', 'H2', 'Raw', 'B'], 'natural': ['H4', 'H3', 'H5', 'Raw', 'H2', 'H1', 'B']}.
- Piso A/A (%): A {'aligned': 3.700652382304326, 'natural': 3.4980934695877375}; C {'aligned': 8.804521517598518, 'natural': 8.143720151411426}.
- Leitura: na coorte natural, as variantes H1–H5 e Raw ficam a até ~5% umas das outras em A e em C. Essas diferenças estão dentro do piso A/A medido (A ~3,5%, C ~8%), então a ordem natural entre elas não é informativa em nenhuma das máquinas; o τ natural baixo reflete esse empate e não uma inversão real. B é o pior nas duas máquinas e nas duas coortes. Na coorte aligned a ordem é praticamente a mesma (τ 0,79), com H* < Raw < B nas duas.
- Critério R1 aplicado ao piloto: idêntico em A e C (True).
- Wall por rep válida: A 1498.5 s, C 1460.1 s.
- Projeção da janela S3 (coorte N, 3 rodadas, 5 reps), recalculada com o custo medido em C: A 15.78 h, C 15.78 h; < 48 h, então P3 não é acionado. É uma projeção, não uma medição.
