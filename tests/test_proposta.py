"""Testes do serviço de proposta (pedido fictício)."""

from desenho_paletes.base.gerador import Pedido
from desenho_paletes.servicos.proposta import propor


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
                       (3, 246.7, "reforco"), (6, 150, "reforco")]
    reforcos = [pc for pc in p.pecas if pc.tipo == "reforco"]
    xs = sorted({round(pc.x, 1) for pc in reforcos})
    # toco da ponta esquerda encostado na 2ª madeira (x=311,7−150); da direita na 3ª (x=688,3)
    assert xs == [161.7, 376.7, 688.3]
    assert p.peso_palete_kg > 21.2
