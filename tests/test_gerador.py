"""Testes do gerador de paletes pelas regras (dados fictícios)."""

import pytest

from desenho_paletes.base.exemplos import COLUNAS
from desenho_paletes.base.gerador import (
    Pedido,
    distancia_corrente,
    gerar_ficticios,
    linha_base,
    propor_palete,
    qtd_madeiras_baixo,
    qtd_madeiras_cima,
)


def test_regras_de_quantidade_e_corrente():
    assert [qtd_madeiras_cima(x) for x in (800, 1200, 1300, 1399, 1400, 2000)] == [3, 3, 4, 4, 5, 5]
    assert [qtd_madeiras_baixo(x) for x in (1000, 2499, 2500)] == [3, 3, 4]
    assert [distancia_corrente(x) for x in (700, 701, 1500, 1880, 2301, 3000, 3500)] == [
        75, 100, 200, 350, 450, 500, 500]


def test_proposta_de_um_pedido():
    pr = propor_palete(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000))
    assert (pr.largura, pr.comprimento) == (1000, 2000)
    assert pr.madeiras_cima == [0, 467.5, 935]  # 3 madeiras por igual na largura
    assert pr.madeiras_baixo == [350, 967.5, 1585]  # a 350 da ponta (faixa 1801–2300)
    assert pr.peso_palete_kg == 21.2  # 3925 mm² × (3×2000 + 3×1000) × 0,6 g/cm³
    assert pr.chapas_por_pilha == 64  # ⌈1000 ÷ 15,7 kg⌉
    assert pr.altura_total == 194  # 64 × 1,0 + 130
    assert pr.peso_por_palete_kg == 1021.2
    assert pr.avisos == []


def test_pilhas_lado_a_lado_e_aviso_de_altura():
    pr = propor_palete(Pedido(esp=3.0, larg=500, comp=1000, pedido_kg=2500, pilhas=2))
    assert pr.largura == 1000
    assert pr.altura_total > 420 and "dividir em mais paletes" in pr.avisos[0]


def test_entrada_invalida():
    with pytest.raises(ValueError):
        propor_palete(Pedido(esp=0, larg=1000, comp=1000, pedido_kg=100))


def test_linha_no_formato_da_base():
    p = Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000)
    linha = linha_base(p)
    assert set(linha) == set(COLUNAS)
    assert linha["madeiras"] == "3x2000 3x1000"
    assert linha["cotas_h"] == "1000 532.5" and linha["cotas_v"] == "2000 350"


def test_ficticios_repetem_com_a_mesma_semente_e_respeitam_a_altura():
    a, b = gerar_ficticios(30, semente=7), gerar_ficticios(30, semente=7)
    assert a == b and len(a) == 30
    for linha in a:
        p = Pedido(linha["esp"], linha["larg"], linha["comp"], linha["pedido_kg"])
        assert linha["pasta"] == "FICTICIO" and linha["tem_reforco"] == 0
        assert propor_palete(p).largura >= linha["larg"]


def test_grade_das_pilhas():
    from desenho_paletes.base.gerador import escolher_grade

    assert escolher_grade(300, 1000, 2) == (2, 1)  # 2 pilhas: dobra a largura
    assert escolher_grade(400, 400, 4) == (2, 2)  # 4 pilhas: dobra largura e comprimento
    assert escolher_grade(200, 400, 8) == (4, 2)  # 800 × 800
    assert escolher_grade(300, 300, 16) == (4, 4)
    assert escolher_grade(500, 500, 2) == (2, 1)  # empate: mais na largura
    pr = propor_palete(Pedido(esp=1.0, larg=400, comp=400, pedido_kg=500, pilhas=4))
    assert (pr.largura, pr.comprimento, pr.grade) == (800, 800, (2, 2))
    pr = propor_palete(Pedido(1.0, 400, 400, 500, pilhas=4, grade=(4, 1)))
    assert (pr.largura, pr.comprimento) == (1600, 400)
    with pytest.raises(ValueError):
        propor_palete(Pedido(1.0, 400, 400, 500, pilhas=4, grade=(3, 1)))


def test_mais_de_uma_pilha_uma_madeira_no_meio():
    """Usuário (2026-12-04): a maioria é feita com UMA madeira no meio, centrada na divisa
    entre as pilhas (como nos desenhos reais: 2 × 365 → madeiras em 0, 332,5 e 665)."""
    from desenho_paletes.base.gerador import madeiras_por_coluna

    assert madeiras_por_coluna(365, 2, 2) == [0, 332.5, 665]
    # pilha larga: 3 por pilha, a do meio do palete serve às duas
    assert madeiras_por_coluna(1000, 2, 3) == [0, 467.5, 967.5, 1467.5, 1935]
    pr = propor_palete(Pedido(esp=1.0, larg=400, comp=500, pedido_kg=800, pilhas=4))
    assert (pr.largura, pr.comprimento, pr.grade) == (800, 1000, (2, 2))
    assert pr.madeiras_cima == [0, 367.5, 735]  # pilha estreita (≤ 450): só as bordas


def test_duas_madeiras_juntas_quando_nao_aguenta():
    from desenho_paletes.base.gerador import madeiras_por_coluna

    assert madeiras_por_coluna(400, 2, 3, juntas=True) == [0, 167.5, 335, 400, 567.5, 735]


def test_chapa_maior_que_a_maior_madeira():
    pr = propor_palete(Pedido(esp=1.0, larg=1610, comp=3500, pedido_kg=1000))
    assert pr.comprimento == 3000 and "passa 250 mm de cada lado" in pr.avisos[0]
    assert "centralizada" in pr.avisos[0]
    assert pr.madeiras_baixo[0] == 500  # corrente da faixa 2801–3000


def test_aviso_da_empilhadeira():
    pr = propor_palete(Pedido(esp=3.0, larg=1500, comp=3000, pedido_kg=4500))
    assert any("4000 kg" in a for a in pr.avisos)
