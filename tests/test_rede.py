"""Testes da rede neural com paletes fictícios (gerados pelas regras + um padrão de reforço)."""

import random

from desenho_paletes.base.gerador import qtd_madeiras_baixo, qtd_madeiras_cima
from desenho_paletes.rede.modelo import (
    Amostra,
    amostra_da_linha,
    avaliar,
    carregar,
    salvar,
    treinar,
)


def _ficticias(n=150, semente=1):
    """Paletes inventados: madeiras pelas regras; reforço quando o pedido passa de 1500 kg."""
    s = random.Random(semente)
    amostras = []
    for _ in range(n):
        larg = float(s.randrange(400, 1600, 10))
        comp = larg + float(s.randrange(100, 1500, 10))
        pedido = float(s.randrange(200, 2600, 50))
        amostras.append(Amostra(larg, comp, 1.0, pedido, qtd_madeiras_cima(larg),
                                qtd_madeiras_baixo(comp), int(pedido > 1500)))
    return amostras


def test_amostra_da_linha():
    linha = {"palete_menor": "1000", "palete_maior": "1500", "esp": "", "pedido_kg": "2500",
             "madeiras": "4x1500 3x1000", "tem_reforco": "1"}
    a = amostra_da_linha(linha)
    assert (a.madeiras_cima, a.madeiras_baixo, a.tem_reforco) == (4, 3, 1)
    assert a.esp is None and a.pedido_kg == 2500
    quadrado = dict(linha, palete_maior="1000", madeiras="3x1000 3x1000")
    assert amostra_da_linha(quadrado) is None  # não dá para saber o que é de cima


def test_rede_aprende_o_padrao_do_reforco():
    r = avaliar(_ficticias(), partes=3)
    assert r["tem_reforco"]["regras"] < 0.75  # regras escritas nunca pedem reforço
    assert r["tem_reforco"]["rede_teste"] > 0.85  # a rede descobre o "pedido > 1500"
    assert r["madeiras_as_duas"]["rede"] > 0.8


def test_propor_salvar_e_carregar(tmp_path):
    modelo = treinar(_ficticias())
    destino = tmp_path / "modelo.joblib"
    salvar(modelo, destino)
    proposta = carregar(destino).propor(1500, 900, esp=1.0, pedido_kg=2400)
    assert proposta["madeiras_cima"] == 3  # largura 900 → 3 madeiras
    assert proposta["madeiras_baixo"] == 3
    assert proposta["chance_reforco"] > 0.5
    assert "reforcos" in proposta and "padrao_reforco" in proposta


def test_padrao_do_reforco_ida_e_volta():
    from desenho_paletes.rede.modelo import OUTRO, padrao_do_reforco, pecas_do_padrao

    # palete fictício 1000 de largura, 4 madeiras em cima (vão 246,7), 3 fileiras embaixo
    assert padrao_do_reforco("3x246.7 6x150", 1000, 4, 3) == "1|1|150"
    assert padrao_do_reforco("12x120", 1000, 4, 3) == "0|2|120"
    assert padrao_do_reforco("5x150", 1000, 4, 3) == OUTRO  # não fecha por fileira
    assert padrao_do_reforco("4x150", 600, 2, 2) == OUTRO  # 1 vão só: sem meio nem ponta
    assert padrao_do_reforco("", 1000, 4, 3) == ""
    assert pecas_do_padrao("1|1|150", 1000, 4, 3) == [(3, 246.7), (6, 150.0)]
    assert pecas_do_padrao("0|2|120", 1000, 4, 3) == [(12, 120.0)]
    assert pecas_do_padrao(OUTRO, 1000, 4, 3) == []
