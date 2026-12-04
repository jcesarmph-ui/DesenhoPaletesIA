"""Revisão de palete (desenhos e pedidos fictícios)."""

from datetime import date

import pytest

from desenho_paletes.base.gerador import Pedido
from desenho_paletes.desenho.gerar_pdf import Carimbo, gerar_pdf
from desenho_paletes.servicos.proposta import propor
from desenho_paletes.servicos.revisao import (
    abrir_existente,
    montar_tabela,
    nome_do_arquivo,
    numero_e_revisao,
    proxima_letra,
)


def test_numero_revisao_e_nome():
    assert numero_e_revisao("50-06-0052 rev C.pdf") == ("50-06-0052", "C")
    assert numero_e_revisao("50-99-0777.pdf") == ("50-99-0777", "A")
    assert numero_e_revisao("50-30-1493 & 50-30-1541.pdf") == ("50-30-1493", "A")
    assert proxima_letra("C") == "D"
    assert nome_do_arquivo("50-99-0001", "A") == "50-99-0001.pdf"
    assert nome_do_arquivo("50-99-0001", "B") == "50-99-0001 rev B.pdf"
    with pytest.raises(ValueError):
        numero_e_revisao("palete.pdf")


def test_tabela_lida_pelo_ocr_com_erros_comuns():
    # como o OCR devolve: palavras soltas, uma letra que não foi lida e colunas grudadas
    palavras = [
        (0.30, 0.33, "Emissão"), (0.40, 0.33, "inicial"),
        (0.61, 0.33, "12:08:26"), (0.73, 0.32, "Fulano"), (0.83, 0.34, "Beltrano"),
        (0.23, 0.49, "B"), (0.33, 0.45, "Adequado"), (0.43, 0.45, "conforme"),
        (0.61, 0.49, "25:08:26| Fulano Beltrano"), (0.32, 0.54, "pedido"),
        (0.15, 0.93, "Protetor"),  # texto da isométrica, abaixo da tabela
    ]
    a, b = montar_tabela(palavras, "B")
    assert (a.letra, a.descricao, a.data, a.desenhista, a.aprovador) == (
        "A", "Emissão inicial", "12/08/26", "Fulano", "Beltrano")
    assert (b.letra, b.descricao, b.data) == ("B", "Adequado conforme pedido", "25/08/26")
    assert (b.desenhista, b.aprovador) == ("Fulano", "Beltrano")


def test_corrigir_gera_a_proxima_revisao_com_a_tabela(tmp_path):
    cb = Carimbo(numero="50-99-0001", desenhista="Fulano", aprovador="Beltrano",
                 data=date(2026, 1, 2))
    pr = propor(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000))
    rev_a = gerar_pdf(pr, tmp_path / "50-99-0001.pdf", cb)

    ex = abrir_existente(rev_a)
    assert (ex.numero, ex.revisao, ex.proxima, ex.item) == ("50-99-0001", "A", "B",
                                                            (1.0, 1000, 2000))
    assert [(r.letra, r.data) for r in ex.revisoes] == [("A", "02/01/26")]

    novo = propor(Pedido(esp=1.0, larg=1000, comp=2100, pedido_kg=1000))  # item mudou
    cb_b = Carimbo(numero=ex.numero, desenhista="Fulano", aprovador="Beltrano",
                   data=date(2026, 2, 3), revisao=ex.proxima,
                   descricao_revisao="Adequado conforme novas dimensões",
                   anteriores=ex.revisoes)
    rev_b = gerar_pdf(novo, tmp_path / nome_do_arquivo(ex.numero, ex.proxima), cb_b)

    ex_b = abrir_existente(rev_b)
    assert (ex_b.revisao, ex_b.proxima, ex_b.item) == ("B", "C", (1.0, 1000, 2100))
    assert [(r.letra, r.data) for r in ex_b.revisoes] == [("A", "02/01/26"), ("B", "03/02/26")]
    assert ex_b.revisoes[1].descricao.startswith("Adequado conforme")
