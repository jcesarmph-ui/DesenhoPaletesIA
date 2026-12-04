"""Palete fechado: quantidades copiadas dos exemplos de carga fechada mais parecidos (fictícios)."""

from desenho_paletes.servicos.embalagem import (
    ARQUIVO,
    PADRAO,
    Embalagem,
    carregar,
    exemplos_dos_textos,
    registrar_aprovada,
    sugerir,
)


def _linha(x, y, texto):
    return {"tipo": "MTEXT", "camada": "COTA", "x": str(x), "y": str(y), "texto": texto}


TEXTOS = [  # dois exemplos longe um do outro no desenho
    _linha(0, 0, "Fita para arqueamento transversal - 2845mm (3x)"),
    _linha(500, 300, "Fita para arqueamento - longitudinal - 4669mm (2x)"),
    _linha(300, 900, "-Cantoneira Polionda (14x)"),
    _linha(800, 1200, "Protetor de canto Polionda (4x) -"),
    _linha(20000, 0, "Fita para arqueamento transversal - 1600mm (4x)"),
    _linha(20400, 200, "Fita para arqueamento - longitudinal - 2600mm (2x)"),
    _linha(20300, 800, "Cantoneira Polionda (16x)"),
]


def test_exemplos_tirados_dos_textos():
    ex = exemplos_dos_textos(TEXTOS)
    assert len(ex) == 2
    grande = max(ex, key=lambda e: e.comprimento)
    # tamanho pela conta da fita: (4669 − 100) / 2 − 60 ≈ 2224; (2845 − 100) / 2 − 60 − 130 ≈ 1182
    assert abs(grande.comprimento - 2224) < 2 and abs(grande.largura - 1182) < 2
    assert (grande.transversais, grande.longitudinais, grande.cantoneiras,
            grande.protetores) == (3, 2, 14, 4)
    pequeno = min(ex, key=lambda e: e.comprimento)
    assert (pequeno.transversais, pequeno.cantoneiras) == (4, 16)


def test_sugere_o_do_exemplo_mais_parecido():
    ex = exemplos_dos_textos(TEXTOS)
    assert sugerir(ex, 1200, 2242).embalagem == Embalagem(3, 2, 14, 4)
    assert sugerir([], 1200, 2242).embalagem == PADRAO  # sem exemplos: o mais comum


def test_aprovado_entra_no_banco_e_pesa_mais(tmp_path):
    (tmp_path / "zwcad2").mkdir()
    linhas = ["tipo;camada;x;y;texto"] + [
        f"{r['tipo']};{r['camada']};{r['x']};{r['y']};{r['texto']}" for r in TEXTOS]
    (tmp_path / "zwcad2" / "textos.csv").write_text("\n".join(linhas), encoding="utf-8")
    assert len(carregar(tmp_path)) == 2 and (tmp_path / ARQUIVO).exists()
    registrar_aprovada(tmp_path, 2242, 1200, Embalagem(4, 2, 16, 4), "50-99-0001")
    ex = carregar(tmp_path)
    assert len(ex) == 3 and ex[-1].origem.startswith("aprovado 50-99-0001")
    # o aprovado (peso 2) ganha do exemplo do ZWCAD de mesmo tamanho
    assert sugerir(ex, 1200, 2242).embalagem.transversais == 4
