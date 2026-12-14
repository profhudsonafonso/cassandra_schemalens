# Pacote de pré-carga TSBS S3 (Step 12, TSBS-DL-1.1) — gerado na máquina A

Extraia na raiz do repositório `cassandra_schemalens` (o tar contém `scales_benchmarks/...` e `scales_benchmarks_data/...`):

    tar -xf tsbs_S3_preload_bundle_<data>.tar -C <repo>
    cd <repo>/scales_benchmarks/tsdb/step12_tsbs_S3_preload_bundle && sha256sum -c SHA256SUMS
    sha256sum -c <repo>/scales_benchmarks_data/tsbs/S3/dataset/MANIFEST.sha256   (rodar dentro da pasta dataset)

Uso (machine = B, C ou D; a saída fica em `scales_benchmarks/tsdb/step12_tsbs_S3_preload_host<machine>/`):

    python code/preload12.py check                     # arquivos congelados do repositório == hashes do pacote; dataset
    python code/preload12.py shards --machine B        # 1000 shards de 40 hosts, comparados com o manifesto da máquina A
    python code/preload12.py load --machine B Raw      # primeira carga em B e D: Raw, só para calibrar o tempo (D17; não enviar)
    python code/preload12.py load --machine B <LABEL>  # carga + validação exaustiva contra a referência do Step 6 -> LOAD_TIMES.json
    python code/preload12.py validate --machine C <LABEL>   # em C, depois do nodetool import
    python code/preload12.py ddl <LABEL>               # DDL congelado da variante (keyspace = ks_name('e12b3a', LABEL))

Nomes de keyspace iguais em B, C e D: `v1tsbs_e12b3a_<label>`. A mecânica de reserva, snapshot, envio e importação está na
Seção 6 do `prompts_universo_completo_v7.md`. `PROTOCOL_TSBS_DL_1_1_FREEZE.json` tem a lista completa das 26 variantes, os
aliases e as regras R7–R10. `step10_code/` é o executor TSBS-DL-1.0 do Step 10 (mesmos hashes do freeze 1.0).
