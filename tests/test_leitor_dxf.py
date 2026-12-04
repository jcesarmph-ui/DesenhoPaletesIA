"""Testes do leitor de DXF com um palete fictício desenhado pelo próprio teste (ADR 0002)."""

import ezdxf

from desenho_paletes.leitura.leitor_dxf import DesenhoDXF, _juntar_medidas, ler_modelo

M = 65.0  # largura da madeira


def _retangulo(msp, x0, y0, x1, y1):
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)),
                 ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        msp.add_line(a, b, dxfattribs={"layer": "DESENHO"})


def _palete_ficticio():
    """Palete 1000 x 1500: 3 madeiras de cima (em pé), 2 fileiras de baixo.

    Vão entre madeiras = (1000 - 3*65) / 2 = 402,5.
    Fileira de cima: vão 1 com reforço hachurado inteiro; vão 2 com um toco de 100 (uma linha).
    Fileira de baixo: vão 1 com dois tocos de 120 (duas linhas); vão 2 vazio.
    """
    doc = ezdxf.new()
    msp = doc.modelspace()
    xs = [0.0, 467.5, 935.0]
    for x in xs:  # madeiras de cima, 1500 de comprimento
        _retangulo(msp, x, 0, x + M, 1500)
    for y in (1100.0, 300.0):  # fileiras de baixo, quebradas entre as madeiras de cima
        for v0, v1 in ((65.0, 467.5), (532.5, 935.0)):
            msp.add_line((v0, y), (v1, y), dxfattribs={"layer": "DESENHO"})
            msp.add_line((v0, y + M), (v1, y + M), dxfattribs={"layer": "DESENHO"})
    hachura = msp.add_hatch(dxfattribs={"layer": "COTA"})
    hachura.paths.add_polyline_path([(65, 1100), (467.5, 1100), (467.5, 1165), (65, 1165)])
    # toco de 100 encostado na madeira de dentro (a do meio): linha a 100 dela
    msp.add_line((632.5, 1100), (632.5, 1165), dxfattribs={"layer": "DESENHO"})
    # dois tocos de 120, um em cada madeira do vão 1 da fileira de baixo
    msp.add_line((185.0, 300), (185.0, 365), dxfattribs={"layer": "DESENHO"})
    msp.add_line((347.5, 300), (347.5, 365), dxfattribs={"layer": "DESENHO"})
    msp.add_linear_dim(base=(0, 1600), p1=(0, 1500), p2=(1000, 1500),
                       dxfattribs={"layer": "COTA"}).render()
    msp.add_linear_dim(base=(-100, 0), p1=(0, 0), p2=(0, 1500), angle=90,
                       dxfattribs={"layer": "COTA"}).render()
    msp.add_mtext("99-001 - 20kg\nPalete p/ 1000 kg", dxfattribs={"insert": (400, 1900)})
    return msp


def test_le_rotulo_madeiras_e_cotas():
    (d,) = ler_modelo(_palete_ficticio())
    assert (d.codigo, d.peso_palete_kg, d.pedido_kg) == ("99-001", 20, 1000)
    assert (d.madeiras_cima, d.comp_madeira_cima) == (3, 1500)
    assert (d.madeiras_baixo, d.comp_madeira_baixo) == (2, 1000)
    assert d.cotas_h == [1000.0] and d.cotas_v == [1500.0]
    assert d.conferir == []


def test_reforcos_hachurado_um_toco_e_dois_tocos():
    (d,) = ler_modelo(_palete_ficticio())
    assert d.hachurados == 1
    assert sorted(d.reforcos) == [100.0, 120.0, 120.0, 402.5]
    linha = d.linha_csv()
    assert linha["reforcos"] == "1x100 2x120 1x402.5"
    assert linha["madeiras"] == "3x1500 2x1000"
    assert (linha["palete_menor"], linha["palete_maior"]) == ("1000", "1500")
    assert linha["tem_reforco"] == 1


def test_rotulo_sem_desenho_vai_para_conferir():
    msp = ezdxf.new().modelspace()
    msp.add_mtext("99-002 - 5kg", dxfattribs={"insert": (0, 0)})
    (d,) = ler_modelo(msp)
    assert d.conferir == ["desenho não encontrado abaixo do rótulo"]
    assert d.linha_csv()["tem_reforco"] == 0


def test_juntar_medidas_de_arredondamento():
    assert _juntar_medidas([186.2, 186.3, 120.0]) == [120.0, 186.2, 186.2]
    assert DesenhoDXF("x", 1, None).linha_csv()["madeiras"] == ""
