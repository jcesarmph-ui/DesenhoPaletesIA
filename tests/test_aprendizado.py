"""Testes do ciclo de aprendizado (pedidos fictícios)."""

import csv

from desenho_paletes.base.exemplos import COLUNAS
from desenho_paletes.base.gerador import Pedido, gerar_ficticios
from desenho_paletes.rede.modelo import amostra_da_linha, carregar
from desenho_paletes.servicos import aprendizado
from desenho_paletes.servicos.proposta import Ajustes, propor


def _base_ficticia(pasta, quantidade=60):
    with (pasta / "exemplos.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLUNAS, delimiter=";")
        w.writeheader()
        w.writerows(gerar_ficticios(quantidade, semente=3))


def test_linha_do_aprovado_volta_igual_para_a_rede():
    pr = propor(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000),
                ajustes=Ajustes(madeiras=1, reforco=7))
    linha = aprendizado.linha_da_proposta(pr, "50-99-0001", "fulano")
    assert set(COLUNAS) <= set(linha)
    assert linha["madeiras"] == "4x2000 3x1000" and linha["tem_reforco"] == 1
    assert linha["ajustes"] == "madeiras +1; reforço +7"
    a = amostra_da_linha({k: str(v) for k, v in linha.items()})
    assert (a.madeiras_cima, a.madeiras_baixo, a.tem_reforco) == (4, 3, 1)
    assert a.padrao == pr.padrao_reforco  # a rede reconhece o padrão escolhido pela pessoa


def test_registrar_substitui_o_mesmo_desenho(tmp_path):
    pedido = Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000)
    aprendizado.registrar(tmp_path, propor(pedido), "50-99-0001")
    aprendizado.registrar(tmp_path, propor(pedido, ajustes=Ajustes(madeiras=1)), "50-99-0001")
    aprendizado.registrar(tmp_path, propor(pedido), "50-99-0002")
    linhas = aprendizado.ler_aprovados(tmp_path)
    assert [lin["arquivo"] for lin in linhas] == ["50-99-0001", "50-99-0002"]
    assert linhas[0]["madeiras"].startswith("4x2000")  # a última aprovação é a que vale


def test_retreinar_aprende_com_o_aprovado(tmp_path):
    _base_ficticia(tmp_path)
    pedido = Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000)
    antes = propor(pedido)  # só regras: 3 madeiras de cima, sem reforço
    # a pessoa achou pouco: + madeira e + reforço, várias vezes (itens parecidos)
    for i, larg in enumerate((980, 1000, 1020, 1040)):
        p = Pedido(esp=1.0, larg=larg, comp=2000, pedido_kg=1000)
        aprendizado.registrar(tmp_path, propor(p, ajustes=Ajustes(madeiras=1, reforco=7)),
                              f"50-99-{i:04d}")
    desenhos, aprovados = aprendizado.retreinar(tmp_path)
    assert aprovados == 4 and desenhos > 50  # palete quadrado fica fora
    depois = propor(pedido, carregar(tmp_path / aprendizado.MODELO))
    assert antes.lista[0] == (3, 2000, "cima")
    assert depois.lista[0] == (4, 2000, "cima")  # aprendeu: agora já propõe 4
    assert any(t == "reforco" for _, _, t in depois.lista)
