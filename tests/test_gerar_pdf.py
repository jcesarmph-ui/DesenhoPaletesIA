"""PDF do desenho (pedido fictício): textos do carimbo, lista de peças e embalagem."""

from datetime import date

import pymupdf

from desenho_paletes.base.gerador import Pedido
from desenho_paletes.desenho.gerar_pdf import Carimbo, gerar_pdf
from desenho_paletes.servicos.proposta import propor


class RedeFalsa:
    def propor(self, largura, comprimento, esp, pedido_kg):
        return {"madeiras_cima": 4, "madeiras_baixo": 3, "chance_reforco": 0.9,
                "padrao_reforco": "1|1|150", "reforcos": []}


def test_pdf_a3_com_carimbo_e_pecas(tmp_path):
    pr = propor(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000), RedeFalsa())
    cb = Carimbo(numero="99-001", produto="99-1 (TESTE)", desenhista="Fulano",
                 aprovador="Beltrano", data=date(2026, 1, 2))
    doc = pymupdf.open(gerar_pdf(pr, tmp_path / "p.pdf", cb))
    assert len(doc) == 1
    pg = doc[0]
    assert round(pg.rect.width) == 1191 and round(pg.rect.height) == 842  # A3 deitado
    texto = pg.get_text()
    for esperado in ("99-001", "99-1 (TESTE)", "Fulano", "Beltrano", "02/01/26",
                     "4 PEÇAS COM 2000mm", "3 PEÇAS COM 1000mm", "6 PEÇAS COM 150mm (REFORÇO)",
                     "1,00 x 1000 x 2000", "1 Pilha de 64 chapas", "A3", "S/esc."):
        assert esperado in texto, esperado
    # cotas da vista de cima
    for cota in ("1000", "2000", "350"):
        assert cota in texto.split()


def test_pdf_quatro_pilhas(tmp_path):
    pr = propor(Pedido(esp=1.0, larg=400, comp=500, pedido_kg=800, pilhas=4))
    texto = pymupdf.open(gerar_pdf(pr, tmp_path / "p.pdf"))[0].get_text()
    assert "3 PEÇAS COM 1000mm" in texto and "4 Pilhas de" in texto
    assert {"432,5", "800"} <= set(texto.split())  # madeira do meio


def test_cada_seta_na_sua_peca_sem_cruzar():
    """Cada texto "N PEÇAS" aponta para uma peça diferente, de cima para baixo na folha."""
    from desenho_paletes.desenho.gerar_pdf import escolher_alvos

    P = pymupdf.Point
    pontos = {"cima": [P(100, 10), P(300, 50)], "baixo": [P(250, 60), P(280, 120)],
              "reforco": [P(290, 55), P(260, 150)]}
    a = escolher_alvos([50, 90, 130], ["cima", "baixo", "reforco"], pontos)
    assert a[0] == P(300, 50)
    assert a[1].y > a[0].y and a[2].y > a[1].y  # sem cruzar
    assert len({(q.x, q.y) for q in a}) == 3  # três pontos diferentes
    # tipo sem ponto à vista: sem seta (não quebra)
    assert escolher_alvos([10], ["reforco"], {"reforco": []}) == [None]
