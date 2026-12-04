"""Palete fechado: exemplos de carga fechada separados do DXF e a escolha do mais parecido
(desenhos e textos fictícios)."""

import json

from desenho_paletes.leitura.cargas_fechadas import separar_exemplos, tipo_do_texto
from desenho_paletes.servicos.embalagem import (
    DESENHOS,
    PADRAO,
    Embalagem,
    carregar,
    registrar_aprovada,
    sugerir,
)


def _escada(x0, y0, n=200):
    """Um 'desenho' de n traços ligados (uma escadinha)."""
    return [(x0 + i * 10, y0, x0 + i * 10 + 10, y0) for i in range(n)]


def _texto(x, y, texto):
    return {"x": x, "y": y, "texto": texto, "altura": 30.0, "anexo": 1}


def test_separa_cada_exemplo_com_os_seus_textos():
    tracos = _escada(0, 0) + _escada(10000, 0) + [(50000, 0, 50010, 0)]  # 2 desenhos + 1 solto
    textos = [
        _texto(100, 300, "Fita para arqueamento transversal - 2845mm (3x)"),
        _texto(500, -300, "Fita para arqueamento -\nlongitudinal - 4669mm (2x)"),  # 2 linhas
        _texto(900, 200, "-Cantoneira Polionda (14x)"),
        _texto(1500, 400, "Protetor de canto Polionda (4x) -"),
        _texto(10100, 300, "Fita para arqueamento transversal - 1600mm (4x)"),
        _texto(10500, -300, "Fita para arqueamento - longitudinal - 2600mm (2x)"),
        _texto(10900, 200, "Cantoneira Polionda (16x)"),
        _texto(30000, 0, "Embalagem: 1 pilha"),  # não é de carga fechada
    ]
    ex = separar_exemplos(tracos, textos)
    assert len(ex) == 2
    a, b = sorted(ex, key=lambda e: -e["comprimento"])
    # tamanho do palete pela conta da fita: (4669 − 100) / 2 − 60 ≈ 2224; (2845 − 100) / 2 − 190
    assert (a["comprimento"], a["largura"]) == (2224, 1182)
    assert (a["transversais"], a["longitudinais"], a["cantoneiras"], a["protetores"]) == (
        3, 2, 14, 4)
    assert len(a["linhas"]) == 200 and len(a["textos"]) == 4
    assert (b["transversais"], b["cantoneiras"], b["protetores"]) == (4, 16, 4)  # sem protetor
    assert tipo_do_texto("Fita para arqueamento -\nlongitudinal - 4669mm (2x)") == "longitudinal"


def _banco(tmp_path):
    exemplos = [
        {"id": 1, "comprimento": 2224, "largura": 1182, "transversais": 3, "longitudinais": 2,
         "cantoneiras": 14, "protetores": 4, "linhas": [[0, 0, 10, 10]], "textos": []},
        {"id": 2, "comprimento": 1200, "largura": 700, "transversais": 4, "longitudinais": 2,
         "cantoneiras": 16, "protetores": 4, "linhas": [[0, 0, 10, 10]], "textos": []},
    ]
    (tmp_path / DESENHOS).write_text(json.dumps(exemplos), encoding="utf-8")


def test_sugere_o_desenho_do_exemplo_mais_parecido(tmp_path):
    _banco(tmp_path)
    s = sugerir(tmp_path, 1200, 2242)
    assert s.embalagem == Embalagem(3, 2, 14, 4) and s.desenho["id"] == 1
    assert sugerir(tmp_path / "vazia", 1200, 2242).embalagem == PADRAO  # sem exemplos
    assert sugerir(tmp_path / "vazia", 1200, 2242).desenho is None


def test_aprovado_entra_no_banco_e_pesa_mais(tmp_path):
    _banco(tmp_path)
    # um palete de 1200 × 2242 aprovado com a embalagem (e o desenho) do exemplo 2
    s2 = sugerir(tmp_path, 700, 1200)
    registrar_aprovada(tmp_path, 2242, 1200, s2, "50-99-0001")
    ex = carregar(tmp_path)
    assert len(ex) == 3 and ex[-1].origem.startswith("aprovado 50-99-0001")
    # aprovado (peso 2) ganha do exemplo do ZWCAD de mesmo tamanho (peso 1)
    s = sugerir(tmp_path, 1200, 2242)
    assert s.embalagem == Embalagem(4, 2, 16, 4) and s.desenho["id"] == 2
