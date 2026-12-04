"""Pedido → proposta completa do palete (regras do manual + rede neural).

As regras dão o tamanho (pilhas em grade), as contas (chapas, altura, peso) e a posição das
madeiras de baixo (distância da corrente). A rede, quando existe, corrige o nº de madeiras e
propõe o reforço (padrão "vão inteiro no meio + tocos nas pontas"). Sem rede treinada, sai a
proposta só com as regras. A tela só mostra; nada aqui conhece a tela.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from desenho_paletes.base.gerador import (
    LARGURA_MADEIRA,
    Pedido,
    distancia_corrente,
    espalhar,
    peso_palete,
    propor_palete,
    qtd_madeiras_cima,
)


@dataclass(frozen=True)
class Peca:
    """Retângulo na vista de cima (mm, origem no canto do palete). x = largura, y = comprimento."""

    x: float
    y: float
    largura: float
    comprimento: float
    tipo: str  # "cima", "baixo" ou "reforco"


@dataclass
class PropostaCompleta:
    pedido: Pedido
    largura: float
    comprimento: float
    grade: tuple[int, int]
    pecas: list[Peca]
    lista: list[tuple[int, float, str]]  # (quantidade, comprimento, tipo) — lista de corte
    peso_palete_kg: float
    peso_por_palete_kg: float
    chapas_por_pilha: int
    altura_total: float
    chance_reforco: float | None  # None = sem rede
    padrao_reforco: str
    origem: str  # "regras" ou "regras + rede"
    avisos: list[str] = field(default_factory=list)


def _reforcos_da_fileira(xs_cima: list[float], y: float, padrao: str) -> list[Peca]:
    """Reforços de uma fileira de baixo: vão inteiro nos vãos do meio, tocos nas pontas
    (1 toco: encostado na madeira do lado de dentro; 2 tocos: um em cada madeira do vão)."""
    if not padrao or "|" not in padrao or len(xs_cima) < 3:
        return []
    meio, por_ponta, tamanho = (int(v) for v in padrao.split("|"))
    vaos = [(xs_cima[i] + LARGURA_MADEIRA, xs_cima[i + 1]) for i in range(len(xs_cima) - 1)]
    pecas = []
    for i, (v0, v1) in enumerate(vaos):
        ponta_esq, ponta_dir = i == 0, i == len(vaos) - 1
        if not (ponta_esq or ponta_dir):
            if meio:
                pecas.append(Peca(v0, y, v1 - v0, LARGURA_MADEIRA, "reforco"))
            continue
        if not por_ponta:
            continue
        if tamanho * por_ponta >= v1 - v0:  # toco não cabe no vão: um reforço no vão inteiro
            pecas.append(Peca(v0, y, v1 - v0, LARGURA_MADEIRA, "reforco"))
        elif por_ponta == 2:
            pecas += [Peca(v0, y, tamanho, LARGURA_MADEIRA, "reforco"),
                      Peca(v1 - tamanho, y, tamanho, LARGURA_MADEIRA, "reforco")]
        else:  # 1 toco: encostado na madeira de dentro (mais perto do meio)
            x = v1 - tamanho if ponta_esq else v0
            pecas.append(Peca(x, y, tamanho, LARGURA_MADEIRA, "reforco"))
    return pecas


def propor(pedido: Pedido, modelo=None) -> PropostaCompleta:
    base = propor_palete(pedido)
    largura, comprimento = base.largura, base.comprimento
    n_cima, n_baixo = len(base.madeiras_cima), len(base.madeiras_baixo)
    chance, padrao, origem = None, "", "regras"
    if modelo is not None:
        r = modelo.propor(largura, comprimento, pedido.esp, pedido.pedido_kg)
        # a rede pensa em "lado menor × lado maior": madeiras de cima = as do lado maior
        n_cima, n_baixo = r["madeiras_cima"], r["madeiras_baixo"]
        chance, padrao, origem = r["chance_reforco"], r["padrao_reforco"], "regras + rede"
    # madeiras de cima correm no lado maior; o palete é desenhado com o maior na vertical
    lado_menor, lado_maior = sorted((largura, comprimento))
    # mais de uma pilha no lado menor: cada pilha é um palete ao lado do outro, com madeira
    # de cima nas duas bordas (duas madeiras juntas entre pilhas) — regra do usuário
    colunas, larg_pilha = ((base.grade[0], pedido.larg) if largura <= comprimento
                           else (base.grade[1], pedido.comp))
    if colunas > 1:
        por_pilha = qtd_madeiras_cima(larg_pilha)
        grupos = [espalhar(c * larg_pilha, (c + 1) * larg_pilha, por_pilha)
                  for c in range(colunas)]
    else:
        grupos = [espalhar(0, lado_menor, max(n_cima, 2))]
    xs = [x for g in grupos for x in g]
    ponta = distancia_corrente(lado_maior)
    ys = espalhar(ponta, lado_maior - ponta, max(n_baixo, 2))
    pecas = [Peca(x, 0, LARGURA_MADEIRA, lado_maior, "cima") for x in xs]
    pecas += [Peca(0, y, lado_menor, LARGURA_MADEIRA, "baixo") for y in ys]
    for y in ys:
        for g in grupos:  # o reforço vale para cada pilha (vãos entre as madeiras dela)
            pecas += _reforcos_da_fileira(g, y, padrao)

    lista: dict[tuple[float, str], int] = {}
    for p in pecas:
        medida = p.comprimento if p.tipo == "cima" else p.largura
        chave = (round(medida, 1), p.tipo)
        lista[chave] = lista.get(chave, 0) + 1
    peso = round(peso_palete([c for (c, _), q in lista.items() for _ in range(q)]), 1)
    carga = pedido.pedido_kg / pedido.paletes
    avisos = list(base.avisos)
    if chance is not None and 0.35 <= chance < 0.5:
        avisos.append(f"A rede está em dúvida sobre o reforço ({chance:.0%}): avalie.")
    return PropostaCompleta(
        pedido, lado_menor, lado_maior, base.grade, pecas,
        sorted(((q, c, t) for (c, t), q in lista.items()), key=lambda v: ("cbr".index(v[2][0]),
                                                                          -v[1])),
        peso, round(carga + peso, 1), base.chapas_por_pilha, base.altura_total,
        chance, padrao, origem, avisos,
    )
