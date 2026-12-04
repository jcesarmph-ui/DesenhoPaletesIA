"""Testes da base de exemplos com desenhos e medidas fictícios."""

from desenho_paletes.base.exemplos import montar, separar_pecas


def _inventario(arquivo, completo=1, **medidas):
    linha = {
        "pasta": "50-99-XXXX TESTE", "arquivo": arquivo, "obsoleto": "0", "esp": "1.0",
        "larg": "1000.0", "comp": "2000.0", "palete_menor": "1000", "palete_maior": "2000",
        "cotas_h": "1000 500", "cotas_v": "2000 1000", "peso_palete_kg": "30.0",
        "completo": str(completo),
    }
    linha.update(medidas)
    return linha


def _pecas(arquivo, pecas, problema=""):
    return {"pasta": "50-99-XXXX TESTE", "arquivo": arquivo, "obsoleto": "0", "pecas": pecas,
            "problema": problema}


def test_madeira_e_a_do_tamanho_do_palete_e_o_resto_e_reforco():
    madeiras, reforcos, conferir = separar_pecas("4x1900 3x1200 3x320 6x240", (1200, 1900))
    assert madeiras == [(4, 1900), (3, 1200)]
    assert reforcos == [(3, 320), (6, 240)]
    assert conferir == []


def test_reforco_maior_no_vao_entre_madeiras_continua_reforco():
    _, reforcos, _ = separar_pecas("4x1900 3x312", (1200, 1900))
    assert reforcos == [(3, 312)]


def test_peca_um_pouco_menor_que_o_palete_e_madeira_a_conferir():
    madeiras, reforcos, conferir = separar_pecas("3x1800 3x1200", (1200, 1900))
    assert madeiras == [(3, 1800), (3, 1200)]
    assert reforcos == []
    assert conferir == [(3, 1800)]


def test_exemplo_junta_medidas_e_pecas():
    [exemplo] = montar([_inventario("A.pdf")], [_pecas("A.pdf", "4x2000 2x1000 6x240")])
    assert exemplo["comp"] == "2000.0"
    assert exemplo["madeiras"] == "4x2000 2x1000"
    assert exemplo["reforcos"] == "6x240"
    assert exemplo["tem_reforco"] == 1
    assert exemplo["qtd_reforcos"] == 6


def test_sem_reforco():
    [exemplo] = montar([_inventario("B.pdf")], [_pecas("B.pdf", "3x1000 3x2000")])
    assert exemplo["tem_reforco"] == 0
    assert exemplo["reforcos"] == ""


def test_desenho_incompleto_ou_sem_pecas_fica_de_fora():
    inventario = [_inventario("C.pdf", completo=0), _inventario("D.pdf"), _inventario("E.pdf")]
    pecas = [_pecas("C.pdf", "4x2000"), _pecas("D.pdf", "?x2000", "incompleto")]
    assert montar(inventario, pecas) == []


def test_obsoleto_e_atual_com_mesmo_nome_sao_exemplos_diferentes():
    inventario = [_inventario("F.pdf"), _inventario("F.pdf", obsoleto="1", comp="1800.0")]
    pecas = [_pecas("F.pdf", "4x2000"), {**_pecas("F.pdf", "4x1800"), "obsoleto": "1"}]
    exemplos = montar(inventario, pecas)
    assert [e["madeiras"] for e in exemplos] == ["4x2000", "4x1800"]


def test_peca_maior_que_o_palete_vai_so_para_conferir():
    madeiras, reforcos, conferir = separar_pecas("3x1000 4x3000", (1000, 2000))
    assert (madeiras, reforcos, conferir) == ([(3, 1000)], [], [(4, 3000)])


def test_desenho_so_com_pecas_curtas_fica_de_fora():
    assert montar([_inventario("G.pdf")], [_pecas("G.pdf", "3x313 6x240")]) == []


def test_desenho_antigo_com_pedido_usa_o_tamanho_do_palete_como_chapa():
    antigo = _inventario("H.pdf", completo=0, esp="", larg="", comp="", pedido_kg="2500")
    [exemplo] = montar([antigo], [_pecas("H.pdf", "4x2000 3x1000 6x240")])
    assert (exemplo["larg"], exemplo["comp"], exemplo["esp"]) == ("1000", "2000", "")
    assert exemplo["chapa_estimada"] == 1
    assert exemplo["pedido_kg"] == "2500"
    assert exemplo["tem_reforco"] == 1


def test_desenho_completo_nao_e_estimado():
    [exemplo] = montar([_inventario("I.pdf")], [_pecas("I.pdf", "4x2000 3x1000")])
    assert exemplo["chapa_estimada"] == 0
