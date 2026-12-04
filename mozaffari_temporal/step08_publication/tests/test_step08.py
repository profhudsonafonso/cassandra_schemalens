"""Step 08 tests: deliverables exist, the final report has the 10 mandated sections, figures and LaTeX tables are present."""
from pathlib import Path
MT = Path(__file__).resolve().parents[2]; S8 = MT / 'step08_publication'


def test_t01_deliverables():
    for p in ('FINAL_REPORT.md', 'FINAL_REPORT.pdf', 'SECAO_COMPARACAO_MOZAFFARI.md'):
        assert (MT / p).exists() and (MT / p).stat().st_size > 0, p


def test_t02_ten_sections():
    md = (MT / 'FINAL_REPORT.md').read_text()
    for i, h in enumerate(['Resumo executivo', 'O que foi executado', 'Desenho', 'Equivalência estrutural', 'Reprodução de Mozaffari',
                           'Resultados principais', 'Escala, robustez', 'Mecanismos', 'Ameaças à validade', 'Texto para o artigo'], 1):
        assert f'## {i}. {h}' in md, h


def test_t03_figures_and_tables():
    for n in ('fig_h1_ratio', 'fig_protocol_mozaffari_runtime', 'fig_robustness', 'fig_regret'):
        assert (S8 / 'figures' / f'{n}.pdf').exists() and (S8 / 'figures' / f'{n}.png').exists()
    assert len(list((S8 / 'tables').glob('*.tex'))) >= 8
