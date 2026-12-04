"""Testes do leitor com textos inventados (nenhum desenho real)."""

from desenho_paletes.leitura.leitor_pdf import Texto, interpretar

H, V = (1.0, 0.0), (0.0, -1.0)


def _desenho_ficticio():
    return [
        Texto("Madeira - Pinus 65 x 65 com cava", H, 8.3),
        Texto("01/02/25", H, 8.3),
        Texto("Palete de madeira para chapa", H, 8.3),
        Texto("2,00 x 300 x 500", H, 8.3),
        Texto("50-99-123", H, 16.7),
        Texto("21", H, 8.3),
        Texto("700", H, 12.5),
        Texto("350", H, 12.5),
        Texto("120", V, 12.5),
        Texto("600", V, 12.5),
    ]


def test_le_carimbo():
    d = interpretar(_desenho_ficticio())
    assert d.codigo == "50-99-123"
    assert d.item == (2.0, 300.0, 500.0)
    assert d.data == "01/02/25"
    assert d.peso_palete_kg == 21.0


def test_separa_cotas_por_direcao_e_mede_palete():
    d = interpretar(_desenho_ficticio())
    assert d.cotas_horizontais == [700, 350]
    assert d.cotas_verticais == [120, 600]
    assert d.palete == (600, 700)


def test_dimensao_com_x_maiusculo_e_peso_do_pedido():
    d = interpretar([Texto("1,70 X 581 X 157", H, 8), Texto("Palete p/ 2500kg", H, 12)])
    assert d.item == (1.7, 581.0, 157.0)
    assert d.pedido_kg == 2500


def test_sem_cotas_nao_inventa_palete():
    assert interpretar([Texto("50-99-1", H, 16)]).palete is None


def test_completo_exige_item_e_cotas():
    from desenho_paletes.leitura.inventario import esta_completo

    base = {"esp": "2", "larg": "100", "comp": "200", "palete_menor": "700", "cotas_h": "1 2"}
    assert esta_completo(base)
    assert not esta_completo({**base, "esp": ""})
    assert not esta_completo({**base, "cotas_h": ""})


def test_peso_do_pedido_sem_a_palavra_palete_e_com_espaco_duro():
    d = interpretar([Texto("p/ 2000 kg", H, 12)])
    assert d.pedido_kg == 2000
