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
    grupos_por_pilha,
    inteiro,
    peso_palete,
    propor_palete,
    qtd_madeiras_por_pilha,
)


# Degraus do reforço (rótulo "meio|tocos|tamanho", ver `rede.modelo.padrao_do_reforco`):
# "+ reforço" sobe um degrau, "− reforço" desce. A ordem é pela madeira gasta (`_peso_padrao`).
# Os degraus são os padrões que aparecem nos desenhos reais; "" = sem reforço.
def _peso_padrao(padrao: str) -> float:
    if "|" not in padrao:
        return 0.0
    meio, por_ponta, tamanho = (int(v) for v in padrao.split("|"))
    return por_ponta * tamanho + meio * 250  # vão do meio ~250 mm num palete típico


ESCADA_REFORCO = tuple(sorted(
    ("", "0|1|120", "0|1|150", "0|1|240", "0|2|120", "0|2|150", "0|2|240", "1|0|0",
     "1|1|120", "1|1|150", "1|1|240", "1|2|120", "1|2|150", "1|2|240"), key=_peso_padrao))


@dataclass(frozen=True)
class Ajustes:
    """O que a pessoa pediu para mudar na proposta (ciclo de aprendizado).

    madeiras: madeiras de cima a mais (+) ou a menos (−) — por pilha, quando há várias;
    reforco: degraus na `ESCADA_REFORCO` (+ = mais reforçado, − = menos);
    juntas: duas madeiras juntas entre as pilhas, no lugar de uma no meio;
    madeiras_baixo: madeiras de baixo (transversais) a mais (+) ou a menos (−); todas
    são redistribuídas por igual, como nas de cima.
    """

    madeiras: int = 0
    reforco: int = 0
    juntas: bool = False
    madeiras_baixo: int = 0

    def texto(self) -> str:
        partes = []
        if self.madeiras:
            partes.append(f"madeiras {self.madeiras:+d}")
        if self.madeiras_baixo:
            partes.append(f"madeiras de baixo {self.madeiras_baixo:+d}")
        if self.reforco:
            partes.append(f"reforço {self.reforco:+d}")
        if self.juntas:
            partes.append("duas juntas entre pilhas")
        return "; ".join(partes)


def subir_reforco(padrao: str, degraus: int) -> str:
    """Padrão do reforço depois de subir (ou descer) `degraus` na escada."""
    if not degraus:
        return padrao
    if "|" not in padrao:  # sem reforço ou fora do padrão ("outro"): começa do zero
        padrao = ""
    escada = sorted(set(ESCADA_REFORCO) | {padrao}, key=_peso_padrao)
    i = escada.index(padrao)
    return escada[min(max(i + degraus, 0), len(escada) - 1)]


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
    ajustes: Ajustes = Ajustes()
    colunas: int = 1  # colunas de pilhas lado a lado (madeiras de cima por pilha)


def _reforcos_da_fileira(xs_cima: list[float], y: float, padrao: str) -> list[Peca]:
    """Reforços de uma fileira de baixo: vão inteiro nos vãos do meio, tocos nas pontas
    (1 toco: encostado na madeira do lado de dentro; 2 tocos: um em cada madeira do vão)."""
    if not padrao or "|" not in padrao or len(xs_cima) < 2:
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
        sobra = (v1 - v0) - tamanho * por_ponta  # vão livre que os tocos deixariam
        if (sobra <= 0 or (por_ponta == 2 and sobra < tamanho)
                or (por_ponta == 1 and sobra < tamanho / 2)):
            # toco não cabe, dois tocos quase fecham o vão, ou um toco só deixa um buraco
            # menor que meio toco: UM reforço no vão inteiro. Cortar dois do mesmo tamanho é
            # trabalho à toa; com um toco só vale o mesmo (usuário, 2026-12-04).
            pecas.append(Peca(v0, y, v1 - v0, LARGURA_MADEIRA, "reforco"))
        elif por_ponta == 2:
            pecas += [Peca(v0, y, tamanho, LARGURA_MADEIRA, "reforco"),
                      Peca(v1 - tamanho, y, tamanho, LARGURA_MADEIRA, "reforco")]
        elif len(vaos) == 1:  # vão único (ex.: uma pilha só entre duas madeiras): o toco fica
            # CENTRALIZADO, senão o peso fica de um lado só (usuário, 2026-12-11)
            x = inteiro(v0 + (v1 - v0 - tamanho) / 2)
            pecas.append(Peca(x, y, tamanho, LARGURA_MADEIRA, "reforco"))
        else:  # 1 toco: encostado na madeira de dentro (mais perto do meio)
            x = v1 - tamanho if ponta_esq else v0
            pecas.append(Peca(x, y, tamanho, LARGURA_MADEIRA, "reforco"))
    return pecas


def propor(pedido: Pedido, modelo=None, ajustes: Ajustes = Ajustes()) -> PropostaCompleta:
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
    # mais de uma pilha no lado menor: cada pilha precisa de madeira de cima nas duas bordas;
    # padrão = uma madeira no meio, centrada na divisa (desenhos reais); se não aguentar,
    # duas juntas (ajuste da pessoa) — regra do usuário, 2026-12-04
    colunas, larg_pilha = ((base.grade[0], pedido.larg) if largura <= comprimento
                           else (base.grade[1], pedido.comp))
    if colunas > 1:
        por_pilha = qtd_madeiras_por_pilha(larg_pilha) + ajustes.madeiras
        grupos = grupos_por_pilha(larg_pilha, colunas, por_pilha, ajustes.juntas)
    else:
        grupos = [espalhar(0, lado_menor, max(n_cima + ajustes.madeiras, 2))]
    xs = sorted({x for g in grupos for x in g})
    ponta = distancia_corrente(lado_maior)
    # madeiras de baixo: no máximo uma a cada 130 mm (madeira + vão do tamanho dela)
    vao_util = lado_maior - 2 * ponta - LARGURA_MADEIRA
    maximo_baixo = max(int(vao_util // (2 * LARGURA_MADEIRA)) + 1, n_baixo, 2)
    qtd_baixo = min(max(n_baixo + ajustes.madeiras_baixo, 2), maximo_baixo)
    ys = espalhar(ponta, lado_maior - ponta, qtd_baixo)
    pecas = [Peca(x, 0, LARGURA_MADEIRA, lado_maior, "cima") for x in xs]
    pecas += [Peca(0, y, lado_menor, LARGURA_MADEIRA, "baixo") for y in ys]

    def reforcos(pad: str) -> list[Peca]:  # o reforço vale para cada pilha (vãos dela)
        return [pc for y in ys for g in grupos for pc in _reforcos_da_fileira(g, y, pad)]

    # "+ reforço" = o padrão que gasta a próxima quantidade MAIOR de madeira neste palete;
    # "− reforço" = a próxima menor (não gastar madeira além do necessário). Padrões que dão
    # a mesma quantidade (ex.: toco que não cabe no vão estreito e vira vão inteiro) são pulados.
    atual = reforcos(padrao)
    if ajustes.reforco:
        def gasto(pad: str) -> float:
            return round(sum(pc.largura for pc in reforcos(pad)), 1)

        opcoes: dict[float, str] = {}
        for pad in sorted(ESCADA_REFORCO, key=_peso_padrao):
            opcoes.setdefault(gasto(pad), pad)  # mesmo gasto: fica o padrão mais simples
        if "|" not in padrao:
            padrao = ""
        opcoes[gasto(padrao)] = padrao
        degraus = sorted(opcoes)
        i = degraus.index(gasto(padrao)) + ajustes.reforco
        padrao = opcoes[degraus[min(max(i, 0), len(degraus) - 1)]]
        atual = reforcos(padrao)
    pecas += atual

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
        chance, padrao, origem, avisos, ajustes, colunas,
    )
