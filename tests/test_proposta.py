"""Testes do serviço de proposta (pedido fictício)."""

from desenho_paletes.base.gerador import Pedido
from desenho_paletes.servicos.proposta import Ajustes, propor


class RedeFalsa:
    """Faz o papel da rede treinada: 4 madeiras em cima, 3 embaixo, reforço '1|1|150'."""

    def propor(self, largura, comprimento, esp, pedido_kg):
        return {"madeiras_cima": 4, "madeiras_baixo": 3, "chance_reforco": 0.9,
                "padrao_reforco": "1|1|150", "reforcos": []}


def test_so_regras():
    p = propor(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000))
    assert (p.largura, p.comprimento, p.origem) == (1000, 2000, "regras")
    assert [q for q, _, t in p.lista] == [3, 3]  # 3 de cima (2000) e 3 de baixo (1000)
    assert p.lista == [(3, 2000, "cima"), (3, 1000, "baixo")]
    assert p.peso_palete_kg == 21.2 and p.chance_reforco is None
    baixo = sorted(pc.y for pc in p.pecas if pc.tipo == "baixo")
    assert baixo[0] == 350  # distância da corrente para 2000 de comprimento


def test_com_rede_reforcos_no_lugar_certo():
    p = propor(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000), RedeFalsa())
    assert p.origem == "regras + rede"
    # vão = (1000 - 4*65) / 3 = 246,7: 1 vão do meio inteiro + 1 toco de 150 em cada ponta
    assert p.lista == [(4, 2000, "cima"), (3, 1000, "baixo"),
                       (3, 246, "reforco"), (6, 150, "reforco")]
    reforcos = [pc for pc in p.pecas if pc.tipo == "reforco"]
    xs = sorted({round(pc.x, 1) for pc in reforcos})
    # toco da ponta esquerda encostado na 2ª madeira (x=311,7−150); da direita na 3ª (x=688,3)
    assert xs == [162, 377, 688]
    assert p.peso_palete_kg > 21.2


def test_quatro_pilhas_uma_madeira_no_meio():
    # a rede diria 4 madeiras de cima para o palete inteiro: com 2 colunas de pilhas vale a
    # regra por pilha — pilha de 400 (estreita) leva só as bordas, a do meio serve às duas
    p = propor(Pedido(esp=1.0, larg=400, comp=500, pedido_kg=800, pilhas=4), RedeFalsa())
    xs = sorted(pc.x for pc in p.pecas if pc.tipo == "cima")
    assert xs == [0, 368, 735] and p.colunas == 2
    assert (3, 1000, "cima") in p.lista
    # reforço de cada pilha fica dentro dela (nunca atravessa a madeira do meio)
    for pc in p.pecas:
        if pc.tipo == "reforco":
            assert pc.x + pc.largura <= 368 + 0.1 or pc.x >= 433 - 0.1


def test_ajustes_da_pessoa():
    from desenho_paletes.servicos.proposta import Ajustes, subir_reforco

    pedido = Pedido(esp=1.0, larg=400, comp=500, pedido_kg=800, pilhas=4)
    juntas = propor(pedido, ajustes=Ajustes(juntas=True))
    assert sorted(pc.x for pc in juntas.pecas if pc.tipo == "cima") == [0, 335, 400, 735]
    mais = propor(pedido, ajustes=Ajustes(madeiras=1))  # 3 por pilha, meio compartilhado
    assert sorted(pc.x for pc in mais.pecas if pc.tipo == "cima") == [0, 168, 368, 568,
                                                                         735]
    # uma pilha só: + madeira = uma a mais no palete; nunca menos de 2
    um = Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000)
    assert propor(um, ajustes=Ajustes(madeiras=1)).lista[0] == (4, 2000, "cima")
    assert propor(um, ajustes=Ajustes(madeiras=-5)).lista[0] == (2, 2000, "cima")
    # reforço: sobe e desce a escada; sem reforço, "+" põe o mais leve (1 toco de 120)
    assert subir_reforco("", 1) == "0|1|120" and subir_reforco("0|1|120", -3) == ""
    assert subir_reforco("outro", 1) == "0|1|120"
    assert subir_reforco("0|1|300", 1) not in ("", "0|1|120", "0|1|300")
    # na proposta, cada degrau gasta MAIS madeira de reforço (ou menos, no "−")
    def gasto(pr):
        return sum(q * c for q, c, t in pr.lista if t == "reforco")

    gastos = [gasto(propor(um, RedeFalsa(), Ajustes(reforco=r))) for r in (-2, -1, 0, 1, 2)]
    # (o "+2" pode já estar no topo: toco que quase fecha o vão vira peça inteira e repete)
    assert gastos == sorted(gastos) and len(set(gastos[:4])) == 4
    assert propor(um, RedeFalsa(), Ajustes(reforco=-20)).padrao_reforco == ""
    assert Ajustes(madeiras=1, reforco=-1, juntas=True).texto() == (
        "madeiras +1; reforço -1; duas juntas entre pilhas")


def test_dois_tocos_que_quase_fecham_o_vao_viram_um_so():
    """Vão de ~313 com 2 tocos de 150 (sobra 13): corta UM reforço de 313, não dois de 150."""
    from desenho_paletes.servicos.proposta import _reforcos_da_fileira

    xs = [0, 378.3, 756.7, 1135]  # vãos de 313,3
    pecas = _reforcos_da_fileira(xs, 100, "0|2|150")
    assert [round(p.largura, 1) for p in pecas] == [313.3, 313.3]
    # vão grande (535) com 2 tocos de 120 (sobra 295 > 120): continuam dois tocos
    xs = [0, 600, 1200]
    pecas = _reforcos_da_fileira(xs, 100, "0|2|120")
    assert [p.largura for p in pecas] == [120, 120, 120, 120]


def test_um_toco_que_quase_fecha_o_vao_vira_um_so():
    """1 toco de 240 em vão de 313 (sobra 73 < meio toco): UM reforço de 313. Toco de 150 em
    vão de ~250 (o padrão de 90% dos desenhos reais) continua toco."""
    from desenho_paletes.servicos.proposta import _reforcos_da_fileira

    xs = [0, 378.3, 756.7, 1135]  # vãos de 313,3
    assert [round(p.largura, 1) for p in _reforcos_da_fileira(xs, 100, "0|1|240")] == [
        313.3, 313.3]
    xs = [0, 315, 630, 945]  # vãos de 250
    assert [p.largura for p in _reforcos_da_fileira(xs, 100, "0|1|150")] == [150, 150]


def test_mais_e_menos_madeira_de_baixo_redistribui_por_igual():
    pedido = Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000)

    def baixo(a):
        return sorted(pc.y for pc in propor(pedido, None, a).pecas if pc.tipo == "baixo")

    base = baixo(Ajustes())
    mais = baixo(Ajustes(madeiras_baixo=1))
    menos = baixo(Ajustes(madeiras_baixo=-1))
    assert len(mais) == len(base) + 1 and len(menos) == max(len(base) - 1, 2)
    passos = {round(b - a, 3) for a, b in zip(mais, mais[1:], strict=False)}
    assert max(passos) - min(passos) <= 1  # espaçamento igual (inteiros: até 1 mm de diferença)
    assert baixo(Ajustes(madeiras_baixo=-50)) == baixo(Ajustes(madeiras_baixo=-51))  # mínimo 2
    assert Ajustes(madeiras_baixo=1).texto() == "madeiras de baixo +1"
