from desenho_paletes.leitura.leitor_pecas import Peca, interpretar_pecas


def test_le_quantidade_e_comprimento():
    textos = ["4 PEÇAS COM 1052mm", "ruído qualquer", "6 PECAS COM 609mm"]
    assert interpretar_pecas(textos) == [Peca(4, 1052), Peca(6, 609)]


def test_reforco_curto_vem_depois_das_madeiras_longas():
    textos = ["3 PECAS COM 1500mm", "5 PECAS COM 1900mm", "6 PECAS COM 240mm"]
    assert [p.comprimento_mm for p in interpretar_pecas(textos)] == [1900, 1500, 240]


def test_numero_perdido_e_completado_por_outra_leitura():
    primeira = ["PECAS COM 1900mm", "3 PECAS COM 1500mm"]
    segunda = ["5 PECAS COM 1900mm"]
    assert interpretar_pecas(primeira) == [Peca(None, 1900), Peca(3, 1500)]
    assert interpretar_pecas(primeira + segunda) == [Peca(5, 1900), Peca(3, 1500)]


def test_sem_lista_devolve_vazio():
    assert interpretar_pecas(["Peso máximo da embalagem: 1000 kg"]) == []
