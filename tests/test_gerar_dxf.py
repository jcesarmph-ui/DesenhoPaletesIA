"""Ida e volta: o DXF gerado é lido pelo nosso leitor e dá o mesmo palete (pedido fictício)."""

from desenho_paletes.base.gerador import Pedido
from desenho_paletes.desenho.gerar_dxf import gerar_dxf
from desenho_paletes.leitura.leitor_dxf import ler_dxf
from desenho_paletes.servicos.proposta import propor


class RedeFalsa:
    def propor(self, largura, comprimento, esp, pedido_kg):
        return {"madeiras_cima": 4, "madeiras_baixo": 3, "chance_reforco": 0.9,
                "padrao_reforco": "1|1|150", "reforcos": []}


def test_dxf_gerado_e_lido_de_volta(tmp_path):
    proposta = propor(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000), RedeFalsa())
    caminho = gerar_dxf(proposta, tmp_path / "palete.dxf", codigo="99-001")
    (d,) = ler_dxf(caminho)
    assert (d.codigo, d.pedido_kg) == ("99-001", 1000)
    assert (d.madeiras_cima, d.comp_madeira_cima) == (4, 2000)
    assert (d.madeiras_baixo, d.comp_madeira_baixo) == (3, 1000)
    assert d.hachurados == 9  # todo reforço hachurado: 3 inteiros + 6 tocos
    linha = d.linha_csv()
    assert linha["reforcos"] == "6x150 3x246.7"
    assert d.conferir == []
    assert d.cotas_h[0] == 1000 and d.cotas_v[0] == 2000
    assert 350 in d.cotas_v  # distância da corrente para 2000 de comprimento


def test_dxf_sem_reforco(tmp_path):
    proposta = propor(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000))
    (d,) = ler_dxf(gerar_dxf(proposta, tmp_path / "p.dxf", codigo="99-002"))
    assert (d.madeiras_cima, d.madeiras_baixo, d.hachurados) == (3, 3, 0)
    assert d.reforcos == []


def test_texto_das_cotas_em_mm(tmp_path):
    import ezdxf

    proposta = propor(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000))
    doc = ezdxf.readfile(gerar_dxf(proposta, tmp_path / "p.dxf"))
    textos = set()
    for cota in doc.modelspace().query("DIMENSION"):
        bloco = doc.blocks.get(cota.dxf.geometry)
        textos |= {e.plain_text() for e in bloco if e.dxftype() == "MTEXT"}
    assert {"1000", "2000", "350"} <= textos  # nada de "100000" (cota multiplicada)


def test_dxf_com_quatro_pilhas(tmp_path):
    proposta = propor(Pedido(esp=1.0, larg=400, comp=500, pedido_kg=800, pilhas=4))
    (d,) = ler_dxf(gerar_dxf(proposta, tmp_path / "p.dxf", codigo="99-003"))
    assert d.madeiras_cima == 6 and d.comp_madeira_cima == 1000
    assert d.cotas_h[0] == 800
