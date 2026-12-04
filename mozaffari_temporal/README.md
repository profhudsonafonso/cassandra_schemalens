# SchemaLens × Mozaffari et al. (TKDE 2026) — dataset Employees

Comparação, passo a passo e com gates, entre as implantações retidas pelo SchemaLens e os schemas escolhidos pelo método de
Mozaffari, Dignös, Kahramanoğulları e Gamper (*Automated Transformation of Temporal Conceptual Models Into Cassandra Schemas*,
IEEE TKDE 38(8), 2026) no dataset Employees (`datacharmer/test_db`). Especificação: `PROMPT_MOZAFFARI2026.md`.

| step | conteúdo | estado |
|---|---|---|
| 00 | contrato e código de Mozaffari (`step00_contract/`) | concluído — **GATE 00** |
| 01–08 | dataset, workload/oráculo, Stages 1–6, Stage 7/8 + pré-registro, espaço de Mozaffari, medição, análise, publicação | não iniciados |

Regras: branch `experiment/mozaffari2026-employees`, um commit por step, sem push; nada é apagado nem sobrescrito; os arquivos
congelados da V3 são somente leitura (`./reproduce.sh verify` antes e depois de cada step); os números reportados por Mozaffari
(`source/reported/`) só são lidos no Step 07.

Fora do git (ver `.gitignore`): o clone `source/mzf_code/` (commit e SHA-256 de cada arquivo no contrato), o PDF do artigo
(licença IEEE; SHA-256 registrado) e o ambiente `.venv_mzf/` do notebook deles (versões em `step00_contract/extracted/`).
