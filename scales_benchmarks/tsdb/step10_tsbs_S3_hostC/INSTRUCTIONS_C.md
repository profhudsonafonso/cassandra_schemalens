# Pacote TSBS-DL-1.0 — instruções para a máquina C (TSBS S3, só coorte natural)

1. Confira: `sha256sum -c SHA256SUMS` dentro da pasta extraída; `sha256sum PROTOCOL_TSBS_DL_FREEZE.json` deve ser igual ao
   valor de `PROTOCOL_TSBS_DL_FREEZE.json.sha256`.
2. Instale em `BASE/cassandra_schemalens/scales_benchmarks/tsdb/step10_tsbs_S3_hostC/` (copie `code/`, `tests/`, o freeze e
   `pilot_A/`). O código usa caminhos relativos ao próprio diretório e ao repositório (c6a2c32); nada fora dessa pasta muda.
3. Variáveis de ambiente obrigatórias em C:
   `export SL_MACHINE_ID=C SL_INBOX=/home/hudson/Documents/schemalens/inbox SL_STATE=/home/hudson/Documents/schemalens/STATE.json`
4. Testes (falha → P2): `../../../.venv/bin/python -m pytest -q -p no:cacheprovider tests` (13 testes; o teste o02 só lê
   manifestos de equivalência se existirem).
5. Calibração R5 (descritiva): carregue S1 com uma tag própria e rode o mesmo piloto da máquina A:
   `python code/run10.py oracle --scale S1`
   `python code/run10.py load --scale S1 --tag <tag6hex>`
   `python code/run10.py measure --scale S1 --tag <tag6hex> --rounds 6 --deadline <deadline do freeze> --reps 5 --cohorts natural,aligned --run pilot_S1_C --freeze PROTOCOL_TSBS_DL_FREEZE.json`
   `python code/analyze10.py --run pilot_S1_C --pilot` e compare com `pilot_A/analysis/` (razões por variante, ordem R4, τ).
6. S3 (D10, só natural; 3 rodadas; 5 repetições; deadline congelado):
   `python code/run10.py oracle --scale S3` (oráculo em lotes, memória limitada; dataset em
   `scales_benchmarks_data/tsbs/S3/dataset/tsbs_cpu_only_cassandra_double.txt.gz`, conforme o manifesto do Step 3)
   `python code/run10.py load --scale S3 --tag <tag6hex>` (exige os 1000 shards de 40 hosts em `scales_benchmarks_data/step06_tmp/tsbs_shards/`)
   `python code/run10.py measure --scale S3 --tag <tag6hex> --rounds 3 --deadline <deadline do freeze> --reps 5 --cohorts natural --run S3_C --freeze PROTOCOL_TSBS_DL_FREEZE.json`
   A execução é retomável por repetição (rode o mesmo comando de novo). O monitor HTML fica em `monitor/index.html`.
7. Antes de medir S3, recalcule a duração com o custo medido na calibração (`analysis/ANALYSIS.json` → `pilot.duration_projection.S3`);
   se passar de 48 h, é a parada P3.
8. Não mude o deadline, as rodadas, as sementes nem os timeouts depois de ver resultados (R6). Timeout é resultado.
