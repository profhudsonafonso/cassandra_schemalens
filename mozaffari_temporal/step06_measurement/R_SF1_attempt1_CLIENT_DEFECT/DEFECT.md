# R_SF1, tentativa 1: defeito do cliente (preservada, não usada na análise principal)

- **Defeito, meu, no `run06.py`:**
  - a opção de sensibilidade `AS_PUBLISHED_FIRST_PAGE` (statements simples, só a primeira página) foi passada para o bloco inteiro e
    ativada em **todas** as execuções das configurações de Mozaffari, não só nas execuções `*_FIRSTPAGE`;
  - consequência 1: as leituras de Mozaffari nas execuções principais não foram conferidas pelo oráculo
    (`first_page_reads_unchecked`);
  - consequência 2: os U1 falharam (`Invalid set literal`), porque o statement simples não serializa `set<frozen<UDT>>`.
- **Não afetadas:** as implantações SchemaLens (3.500 leituras, todas corretas) e os U2.
- **Correção:**
  - `run06.py`: o modo primeira página só vale para rótulos `_FIRSTPAGE`;
  - `deploy06.py`: o modo primeira página só se aplica a SELECT, e as escritas usam sempre statements preparados.
- **Ação:**
  - o bloco foi renomeado para este diretório, com os brutos e hashes intactos;
  - R_SF1 é refeito por inteiro no mesmo cluster, com o mesmo carregamento RF1;
  - a análise do Step 07 usa só o R_SF1 refeito. Esta tentativa entra no relatório apenas como registro.
