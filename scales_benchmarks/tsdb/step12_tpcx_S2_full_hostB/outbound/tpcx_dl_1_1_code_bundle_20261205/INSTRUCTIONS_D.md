# Código TPCX-DL-1.1 — instruções para a máquina D (Step 12, TPCx S3 completo)

1. `sha256sum -c SHA256SUMS` dentro da pasta extraída.
2. Confira o freeze: sha256 do JSON canônico (`json.dumps(obj, sort_keys=True, separators=(',', ':'))`) de
   `PROTOCOL_TPCX_DL_1_1_FREEZE.json` = `2c1b35885eb7b9e1fef90104aa1d86eab16bc32edd1c7077e360dd5b28c01b5d` (o mesmo valor do arquivo `.sha256` e do `.READY` na INBOX).
3. Copie `code/` SEM ALTERAÇÕES para `<BASE>/cassandra_schemalens/scales_benchmarks/tsdb/step12_tpcx_S3_full_hostD/harness/tpcx_dl/`
   e o freeze (`.json` e `.sha256`) para `step12_tpcx_S3_full_hostD/`. A pasta de saída é derivada da localização do código.
   Valores da máquina pelo ambiente: `export TPCXDL_MACHINE_ID=D TPCXDL_INBOX=/home/hudson/schemalens/inbox`.
   `python -B freeze_bundle.py verify` falha se algum arquivo mudar.
4. Testes: `python -B -m pytest -q -p no:cacheprovider tests/test_unit_dl.py` (offline, 28) e
   `python -B tests/test_integration_d6_d7.py` (cluster vivo, 8 variantes). Falha -> P2.
5. S3: `--scale S3 --mode correctness`, depois `--scale S3 --mode campaign --reps 5 --p3-hours 60 --freeze <caminho absoluto>`.
   R7 (âncoras H2 e baseline contra o Step 10 de D): referência e limite no freeze (`R7.reference.S3`).
