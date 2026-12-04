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


def test_peca_curta_e_reforco_e_a_longa_e_madeira():
    madeiras, reforcos = separar_pecas("4x1900 3x320 6x240 12x150")
    assert madeiras == [(4, 1900), (3, 320)]
    assert reforcos == [(6, 240), (12, 150)]


def test_exemplo_junta_medidas_e_pecas():
    [exemplo] = montar([_inventario("A.pdf")], [_pecas("A.pdf", "4x2000 6x240")])
    assert exemplo["comp"] == "2000.0"
    assert exemplo["madeiras"] == "4x2000"
    assert exemplo["reforcos"] == "6x240"
    assert exemplo["tem_reforco"] == 1
    assert exemplo["qtd_reforcos"] == 6


def test_sem_reforco():
    [exemplo] = montar([_inventario("B.pdf")], [_pecas("B.pdf", "3x1000 3x320")])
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
