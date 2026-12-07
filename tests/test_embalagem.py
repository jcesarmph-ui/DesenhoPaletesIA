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


def test_tira_seta_que_nao_leva_a_texto():
    """Seta com ponta solta longe de todo texto sai; a que chega no texto fica (mesmo com a
    outra ponta solta no desenho); traço do desenho (encostado nos outros) fica."""
    from desenho_paletes.leitura.cargas_fechadas import tirar_setas_soltas

    caixa = [[0, 0, 1000, 0], [1000, 0, 1000, 500], [1000, 500, 0, 500], [0, 500, 0, 0]]
    seta_do_texto = [500, 500, 500, 900]  # vai até o texto
    seta_solta = [1000, 250, 1400, 300]  # o texto dela não foi copiado
    texto = {"x": 300, "y": 960, "texto": "Protetor de canto Polionda (4x) -", "altura": 30,
             "anexo": 1}
    ficou = tirar_setas_soltas(caixa + [seta_do_texto, seta_solta], [texto])
    assert seta_do_texto in ficou and seta_solta not in ficou
    assert all(t in ficou for t in caixa)


def test_texto_encosta_na_ponta_da_sua_seta():
    from desenho_paletes.desenho.gerar_pdf import _ponta_da_seta

    linhas = [[500, 500, 960, 940], [0, 0, 1000, 0]]
    fim = {"x": 300, "y": 960, "texto": "Protetor de canto Polionda (4x) -", "altura": 30,
           "anexo": 1}  # seta sai do fim do texto (~300 + 0,66 × 30 × 33)
    assert _ponta_da_seta(linhas, fim) == (960, 940)
    comeco = {"x": 1010, "y": 15, "texto": "-Cantoneira Polionda (14x)", "altura": 30,
              "anexo": 1}  # seta sai do começo
    assert _ponta_da_seta(linhas, comeco) == (1000, 0)
    longe = dict(comeco, x=5000)
    assert _ponta_da_seta(linhas, longe) is None


def _linhas_do_palete(pr):
    """Os traços da isométrica do próprio programa (com a cava na ponta das madeiras), como
    viriam do DXF: y para cima."""
    from desenho_paletes.desenho.gerar_pdf import _caixas, _faces

    def pt(x, y, z):
        import math

        return ((x - y) * math.cos(math.radians(30)), (x + y) * 0.5 - z)

    linhas = []
    for c in _caixas(pr):
        for f in _faces(c, pt):
            for (a, b), (c2, d) in zip(f, f[1:] + f[:1], strict=False):
                linhas.append([a, -b, c2, -d])
    return linhas


def test_conta_as_madeiras_pelas_cavas():
    """Usuário (2026-12-07): o palete fechado mostrou 2 madeiras com o proposto tendo 3."""
    from desenho_paletes.base.gerador import Pedido
    from desenho_paletes.leitura.cargas_fechadas import contar_madeiras
    from desenho_paletes.servicos.proposta import Ajustes, propor

    pr = propor(Pedido(esp=1.0, larg=1000, comp=2300, pedido_kg=1500), ajustes=Ajustes())
    cima = sum(p.tipo == "cima" for p in pr.pecas)
    baixo = sum(p.tipo == "baixo" for p in pr.pecas)
    m = contar_madeiras(_linhas_do_palete(pr))
    # as de cima correm no comprimento (lado maior)
    assert (m["maior"], m["menor"], m["certo"]) == (cima, baixo, True)
    assert contar_madeiras([[0, 0, 10, 10]]) is None  # sem cavas: não dá para saber


def test_so_usa_desenho_com_as_mesmas_madeiras(tmp_path):
    from desenho_paletes.servicos.embalagem import madeiras_do_palete, mesmas_madeiras

    _banco(tmp_path)
    desenhos = json.loads((tmp_path / DESENHOS).read_text(encoding="utf-8"))
    desenhos[0]["madeiras"] = {"maior": 3, "menor": 3, "certo": True}
    desenhos[1]["madeiras"] = {"maior": 2, "menor": 3, "certo": True}
    (tmp_path / DESENHOS).write_text(json.dumps(desenhos), encoding="utf-8")
    assert sugerir(tmp_path, 1200, 2242, (3, 3)).desenho["id"] == 1
    # nenhum exemplo com 4 × 3: o PDF desenha a partir da proposta (desenho None)
    s = sugerir(tmp_path, 1200, 2242, (4, 3))
    assert s.desenho is None and s.embalagem == Embalagem(3, 2, 14, 4)
    # exemplo com as mesmas madeiras, mas de tamanho muito diferente: também não serve
    assert sugerir(tmp_path, 1200, 2242, (2, 3)).desenho is None
    assert madeiras_do_palete(4, 3, comprimento=2000, largura=1000) == (4, 3)
    assert madeiras_do_palete(4, 3, comprimento=1000, largura=2000) == (3, 4)
    assert mesmas_madeiras({"maior": 3, "menor": 4, "certo": False}, (4, 3))  # quase quadrado
    assert not mesmas_madeiras({"maior": 3, "menor": 4, "certo": True}, (4, 3))


def test_arquivo_antigo_ganha_a_contagem(tmp_path):
    from desenho_paletes.servicos.embalagem import ler_desenhos

    _banco(tmp_path)
    assert all("madeiras" in d for d in ler_desenhos(tmp_path).values())
    assert "madeiras" in (tmp_path / DESENHOS).read_text(encoding="utf-8")  # guardada
