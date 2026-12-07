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


def test_cada_seta_na_sua_peca_espalhadas():
    """Cada texto "N PEÇAS" aponta para uma peça do seu tipo; pontas longe umas das outras,
    a 1ª lá atrás (em cima na folha) e a última na frente."""
    from desenho_paletes.desenho.gerar_pdf import DISTANCIA_SETAS, escolher_alvos

    P = pymupdf.Point
    pontos = {"cima": [P(100, 10), P(300, 20), P(300, 150)],
              "baixo": [P(280, 30), P(250, 90)],
              "reforco": [P(290, 35), P(260, 150), P(200, 160)]}
    a = escolher_alvos(["cima", "baixo", "reforco"], pontos)
    assert a[0] in pontos["cima"] and a[1] in pontos["baixo"] and a[2] in pontos["reforco"]
    assert a[0].y < a[1].y < a[2].y  # de trás para a frente, sem cruzar
    assert all(abs(p - q) >= DISTANCIA_SETAS for p in a for q in a if p is not q)
    # tipo sem ponto à vista: sem seta (não quebra)
    assert escolher_alvos(["reforco"], {"reforco": []}) == [None]


def test_embalagem_igual_ao_desenho_real():
    """Contas do Cálculo de Paletes conferidas no 50-99-1124 (1200 × 2242, pilha de 43 mm):
    fita longitudinal 4669, transversal 2845, filme 1600 × 4569 (1 mm de arredondamento)."""
    from desenho_paletes.desenho.gerar_pdf import calcular_embalagem

    class Pr:  # só o que a conta usa
        largura, comprimento, chapas_por_pilha = 1200.0, 2242.0, 22

        class pedido:
            esp = 1.9

    e = calcular_embalagem(Pr())
    assert e.altura_pilha == 42  # 22 × 1,9 = 41,8 → 42
    assert abs(e.fita_longitudinal - 4669) <= 3 and abs(e.fita_transversal - 2845) <= 3
    assert e.filme_largura == 1600 and abs(e.filme_comprimento - 4569) <= 3
    assert not e.filme_pela_conta
    Pr.largura = 1580.0  # 1580 + 42 não cabe no rolo de 1600: vale a conta
    e = calcular_embalagem(Pr())
    assert e.filme_pela_conta and e.filme_largura == 1622


def test_pdf_tem_filme_plastico(tmp_path):
    pr = propor(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000), RedeFalsa())
    texto = pymupdf.open(gerar_pdf(pr, tmp_path / "p.pdf"))[0].get_text()
    assert "Filme plástico:" in texto and "Largura: 1600mm" in texto


def test_pdf_tem_o_palete_embalado(tmp_path):
    """O desenho do exemplo é copiado; nos textos, só o comprimento das fitas muda (conta)."""
    from desenho_paletes.desenho.gerar_pdf import calcular_embalagem

    carga = {"id": 1, "linhas": [[0, 0, 1000, 0], [0, 0, 0, 500], [1000, 0, 1000, 500]],
             "textos": [
                 {"x": 900, "y": 600, "tipo": "protetor",
                  "texto": "Protetor de canto Polionda (4x) -",
                  "altura": 30, "anexo": 1},
                 {"x": 0, "y": 600, "tipo": "cantoneira", "texto": "-Cantoneira Polionda (16x)",
                  "altura": 30, "anexo": 1},
                 {"x": 0, "y": -50, "tipo": "longitudinal",
                  "texto": "Fita para arqueamento -\nlongitudinal - 4875mm (2x)", "altura": 30,
                  "anexo": 1},
                 {"x": 800, "y": -50, "tipo": "transversal",
                  "texto": "-Fita para arqueamento transversal - 2960mm (4x)", "altura": 30,
                  "anexo": 1}]}
    pr = propor(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000), RedeFalsa())
    contas = calcular_embalagem(pr)
    texto = pymupdf.open(gerar_pdf(pr, tmp_path / "p.pdf", carga=carga))[0].get_text()
    for esperado in ("Protetor de canto Polionda (4x)", "Cantoneira Polionda (16x)",
                     f"transversal - {round(contas.fita_transversal)}mm (4x)",
                     f"longitudinal - {round(contas.fita_longitudinal)}mm (2x)"):
        assert esperado in texto, esperado
    assert "4875" not in texto and "2960" not in texto  # medidas do exemplo trocadas


def test_cotas_verticais_como_nos_reais(tmp_path):
    """Da ponta até a 1ª madeira de baixo; do começo dela até o FIM de cada uma das outras
    (como as horizontais); por fora, o comprimento (real 50-99-1124: 350 | 804 | 1542 | 2242)."""
    pr = propor(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000), RedeFalsa())
    ys = sorted(p.y for p in pr.pecas if p.tipo == "baixo")
    texto = pymupdf.open(gerar_pdf(pr, tmp_path / "p.pdf"))[0].get_text().split()
    from desenho_paletes.desenho.gerar_pdf import _mm

    for valor in [ys[0], *(y + 65 - ys[0] for y in ys[1:]), 2000]:
        assert _mm(valor) in texto, valor


def test_hachura_do_3d_igual_a_de_cima():
    """Retas a 45° a cada 3 pt dentro da face, sem sair dela."""
    from desenho_paletes.desenho.gerar_pdf import _hachura_poligono

    P = pymupdf.Point
    face = [P(0, 20), P(30, 0), P(60, 20), P(30, 40)]  # losango (face no 3D)
    doc = pymupdf.open()
    pg = doc.new_page()
    _hachura_poligono(pg, face)
    linhas = [it for d in pg.get_drawings() for it in d["items"] if it[0] == "l"]
    assert len(linhas) >= 15
    for _, a, b in linhas:
        assert abs((a.x + a.y) - (b.x + b.y)) < 0.01  # 45°
        for p in (a, b):
            assert -0.01 <= p.x <= 60.01 and -0.01 <= p.y <= 40.01


def test_palete_fechado_desenhado_pela_proposta(tmp_path):
    """Sem exemplo do ZWCAD com as mesmas madeiras: o PDF desenha o palete fechado a partir
    da proposta, com as quantidades da embalagem e o comprimento das fitas da conta."""
    from desenho_paletes.desenho.gerar_pdf import calcular_embalagem
    from desenho_paletes.servicos.embalagem import Embalagem

    pr = propor(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000), RedeFalsa())
    contas = calcular_embalagem(pr)
    texto = pymupdf.open(gerar_pdf(pr, tmp_path / "p.pdf", embalagem=Embalagem(3, 2, 14, 4)))[
        0].get_text()
    for esperado in ("Protetor de canto Polionda (4x)", "Cantoneira Polionda (14x)",
                     f"transversal - {round(contas.fita_transversal)}mm (3x)",
                     f"longitudinal - {round(contas.fita_longitudinal)}mm (2x)"):
        assert esperado in texto, esperado
