"""Gerador de paletes pelas regras do manual — a proposta "só com regras".

Serve para duas coisas:
1. **Linha de base** da rede neural (Etapa 4): a rede só vale a pena se propuser melhor que
   estas regras escritas.
2. **Exemplos fictícios**: chapas e pedidos inventados (`gerar_ficticios`), para os testes e o
   GitHub, sem nenhum dado real da empresa (ADR 0002).

Regras usadas (todas confirmadas pelo usuário; estão no Manual de regras):
- palete do tamanho da chapa; com mais de uma pilha, as pilhas formam uma **grade** (pilha =
  cada monte de chapas em cima do mesmo palete): 2 pilhas dobram a largura; 4 pilhas (2×2)
  dobram largura e comprimento; item pequeno chega a 8 ou 16 pilhas. A grade escolhida é a
  que deixa o palete **mais perto de quadrado** (carga uniforme, sem medida desproporcional);
  no empate, mais pilhas na largura. Também dá para informar a grade (`grade=(larg, comp)`);
- madeiras de cima (ao longo do comprimento C), pela largura L: L <= 1200 → 3;
  1200 < L < 1400 → 4; L >= 1400 → 5 — espalhadas por igual;
- madeiras de baixo (atravessam a largura): C >= 2500 → 4, senão 3; a primeira e a última
  ficam à **distância da corrente** da ponta (tabela por faixa), as do meio por igual;
- peso do palete = área útil da madeira (65×65 − cava 10×30 = 3925 mm²) × soma dos
  comprimentos × 0,6 g/cm³; peso por palete = pedido ÷ nº de paletes + peso do palete;
- chapas por pilha = ⌈carga ÷ peso da chapa ÷ pilhas⌉ (aço 7,85 g/cm³); altura = chapas × esp
  + 130 mm do palete. As contas vêm do projeto Cálculo de Paletes (`regras/calculos.py`).
- **Reforço não entra**: o critério do reforço é justamente o que a rede vai aprender.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

LARGURA_MADEIRA = 65.0
AREA_UTIL_MADEIRA = 65 * 65 - 10 * 30  # mm² (seção menos a cava)
DENSIDADE_MADEIRA = 0.6e-6  # kg/mm³ (0,6 g/cm³)
DENSIDADE_ACO = 7.85e-6  # kg/mm³ (7,85 g/cm³)
ALTURA_PALETE = 130.0  # 65 mm × 2 madeiras
ALTURA_MAXIMA = 420.0  # 400 + 20 mm (regra "Altura máxima do palete")
MAIOR_MADEIRA = 3000.0  # regra "Madeiras compradas na medida" (800 … 3000 mm)
EMPILHADEIRA_KG = 4000.0  # regra "Capacidade das empilhadeiras": Toyota e Hyster, 4 t

# Distância para pegar o palete com a corrente: (até este comprimento, distância da ponta)
CORRENTE = ((700, 75), (900, 100), (1100, 150), (1500, 200), (1800, 300), (2300, 350),
            (2800, 450), (3000, 500))


@dataclass(frozen=True)
class Pedido:
    esp: float
    larg: float
    comp: float
    pedido_kg: float
    paletes: int = 1
    pilhas: int = 1
    grade: tuple[int, int] | None = None  # (pilhas na largura, pilhas no comprimento)


@dataclass
class Proposta:
    largura: float  # palete, mm
    comprimento: float
    grade: tuple[int, int]  # (pilhas na largura, pilhas no comprimento)
    madeiras_cima: list[float]  # posição (borda esquerda) de cada madeira, a partir de 0
    madeiras_baixo: list[float]  # posição a partir da ponta
    peso_palete_kg: float
    peso_por_palete_kg: float
    chapas_por_pilha: int
    altura_total: float
    avisos: list[str] = field(default_factory=list)


def distancia_corrente(comprimento: float) -> float:
    for limite, distancia in CORRENTE:
        if comprimento <= limite:
            return distancia
    return CORRENTE[-1][1]


def qtd_madeiras_cima(largura: float) -> int:
    if largura <= 1200:
        return 3
    return 4 if largura < 1400 else 5


PILHA_ESTREITA = 450.0  # mm


def qtd_madeiras_por_pilha(larg_pilha: float) -> int:
    """Madeiras de cima de cada pilha quando há várias lado a lado.

    Pilha estreita (até 450 mm) leva só as das bordas (2): nos desenhos reais com 2 pilhas
    de até 450 mm, o mais comum (20 de 39) é 3 madeiras no total — borda, meio, borda.
    Mais larga: a mesma regra de uma pilha só (`qtd_madeiras_cima`).
    """
    return 2 if larg_pilha <= PILHA_ESTREITA else qtd_madeiras_cima(larg_pilha)


def qtd_madeiras_baixo(comprimento: float) -> int:
    return 4 if comprimento >= 2500 else 3


def espalhar(inicio: float, fim: float, n: int) -> list[float]:
    """n madeiras de 65 mm por igual entre inicio e fim (borda esquerda de cada uma).

    Posições em **milímetros inteiros**: a marcenaria mede com a trena e não consegue
    acertar meio milímetro (usuário, 2026-12-11)."""
    if n == 1:
        return [inteiro((inicio + fim - LARGURA_MADEIRA) / 2)]
    passo = (fim - inicio - LARGURA_MADEIRA) / (n - 1)
    return [inteiro(inicio + i * passo) for i in range(n)]


def inteiro(v: float) -> float:
    """Arredonda para o milímetro inteiro mais perto (0,5 sobe, sem o "par" do round)."""
    return float(math.floor(v + 0.5))


def peso_palete(comprimentos: list[float]) -> float:
    return AREA_UTIL_MADEIRA * sum(comprimentos) * DENSIDADE_MADEIRA


def escolher_grade(larg: float, comp: float, pilhas: int) -> tuple[int, int]:
    """Grade (na largura, no comprimento) que deixa o palete mais perto de quadrado.

    2 pilhas de 300 × 1000 → (2, 1): 600 × 1000. 4 pilhas → (2, 2). Empate: mais na largura.
    """
    opcoes = [(a, pilhas // a) for a in range(1, pilhas + 1) if pilhas % a == 0]

    def desproporcao(g: tuple[int, int]) -> tuple[float, int]:
        lado1, lado2 = larg * g[0], comp * g[1]
        return max(lado1, lado2) / min(lado1, lado2), -g[0]

    return min(opcoes, key=desproporcao)


def madeiras_por_coluna(larg_pilha: float, colunas: int, por_pilha: int,
                        juntas: bool = False) -> list[float]:
    """Madeiras de cima (verticais) quando há mais de uma coluna de pilhas.

    O material apoia nas madeiras de cima; cada pilha precisa de madeira nas duas bordas.
    Padrão (usuário, 2026-12-04, igual aos desenhos reais): **uma madeira no meio, centrada na
    divisa** entre duas pilhas, servindo às duas — 2 colunas de 365 com 2 por pilha →
    [0, 333, 665]. Quando não aguenta, `juntas=True` põe **duas madeiras juntas** (uma de
    cada pilha): 2 colunas de 400 com 3 por pilha → [0, 168, 335, 400, 568, 735].
    """
    grupos = grupos_por_pilha(larg_pilha, colunas, por_pilha, juntas)
    return sorted({x for g in grupos for x in g})


def grupos_por_pilha(larg_pilha: float, colunas: int, por_pilha: int,
                     juntas: bool = False) -> list[list[float]]:
    """As madeiras de cima de cada coluna de pilhas (a madeira do meio entra nas duas).

    Serve para pôr o reforço dentro de cada pilha, nos vãos entre as madeiras dela.
    """
    por_pilha = max(por_pilha, 2)
    if juntas or colunas == 1:
        return [espalhar(c * larg_pilha, (c + 1) * larg_pilha, por_pilha)
                for c in range(colunas)]
    total = larg_pilha * colunas
    passo = larg_pilha / (por_pilha - 1)

    def borda(centro: float) -> float:  # a madeira da ponta fica toda dentro do palete
        return inteiro(min(max(centro - LARGURA_MADEIRA / 2, 0), total - LARGURA_MADEIRA))

    return [[borda(c * larg_pilha + i * passo) for i in range(por_pilha)]
            for c in range(colunas)]


def propor_palete(p: Pedido) -> Proposta:
    if min(p.esp, p.larg, p.comp, p.pedido_kg) <= 0 or p.paletes < 1 or p.pilhas < 1:
        raise ValueError("Medidas, pedido, paletes e pilhas precisam ser maiores que zero.")
    grade = p.grade or escolher_grade(p.larg, p.comp, p.pilhas)
    if grade[0] * grade[1] != p.pilhas:
        raise ValueError(f"A grade {grade[0]}×{grade[1]} não dá {p.pilhas} pilhas.")
    largura, comprimento = p.larg * grade[0], p.comp * grade[1]
    avisos = []
    # chapa maior que a maior madeira comprada: o palete fica com 3000 e a chapa passa para
    # fora, CENTRALIZADA — mesma sobra nas duas pontas (usuário, 2026-12-04; 6 de 7 desenhos
    # reais com chapa > 3000 mm, ex.: 1610 × 3500 → palete 1610 × 3000, 250 mm de cada lado)
    if comprimento > MAIOR_MADEIRA and grade[1] == 1:
        sobra = (p.comp - MAIOR_MADEIRA) / 2
        avisos.append(f"Chapa de {p.comp:.0f} mm: palete com {MAIOR_MADEIRA:.0f} mm (maior "
                      f"madeira comprada); a chapa fica centralizada e passa {sobra:g} mm "
                      "de cada lado.")
        comprimento = MAIOR_MADEIRA
    elif comprimento > MAIOR_MADEIRA:
        avisos.append(f"Palete de {comprimento:.0f} mm passa da maior madeira comprada "
                      f"({MAIOR_MADEIRA:.0f} mm): mude a grade das pilhas.")
    cima = madeiras_por_coluna(p.larg, grade[0], qtd_madeiras_cima(p.larg)
                               if grade[0] == 1 else qtd_madeiras_por_pilha(p.larg))
    ponta = distancia_corrente(comprimento)
    baixo = espalhar(ponta, comprimento - ponta, qtd_madeiras_baixo(comprimento))
    peso = peso_palete([comprimento] * len(cima) + [largura] * len(baixo))

    carga = p.pedido_kg / p.paletes
    peso_chapa = p.esp * p.larg * p.comp * DENSIDADE_ACO
    chapas = math.ceil(round(carga / peso_chapa / p.pilhas, 9))
    altura = chapas * p.esp + ALTURA_PALETE

    if altura > ALTURA_MAXIMA:
        avisos.append(f"Altura {altura:.0f} mm passa do máximo de {ALTURA_MAXIMA:.0f} mm: "
                      "dividir em mais paletes.")
    if carga + peso > EMPILHADEIRA_KG:
        avisos.append(f"Palete de {carga + peso:.0f} kg passa de {EMPILHADEIRA_KG:.0f} kg "
                      "(Toyota e Hyster): só a Yale (5 t) levanta, ou divida em mais paletes.")
    return Proposta(round(largura, 1), round(comprimento, 1), grade, cima, baixo,
                    round(peso, 1), round(carga + peso, 1), chapas, round(altura, 1), avisos)


def linha_base(p: Pedido, proposta: Proposta | None = None) -> dict:
    """A proposta no formato da base de exemplos (mesmas colunas de `exemplos.COLUNAS`)."""
    pr = proposta or propor_palete(p)
    menor, maior = sorted((pr.largura, pr.comprimento))
    cotas_h = sorted({round(x + LARGURA_MADEIRA, 1) for x in pr.madeiras_cima[1:]},
                     reverse=True)
    cotas_v = [pr.comprimento, round(pr.madeiras_baixo[0], 1)]
    return {
        "pasta": "FICTICIO", "arquivo": "", "obsoleto": 0,
        "esp": p.esp, "larg": p.larg, "comp": p.comp, "chapa_estimada": 0,
        "pedido_kg": p.pedido_kg, "palete_menor": menor, "palete_maior": maior,
        "cotas_h": " ".join(f"{c:g}" for c in cotas_h),
        "cotas_v": " ".join(f"{c:g}" for c in cotas_v),
        "peso_palete_kg": pr.peso_palete_kg,
        "madeiras": f"{len(pr.madeiras_cima)}x{pr.comprimento:g} "
                    f"{len(pr.madeiras_baixo)}x{pr.largura:g}",
        "reforcos": "", "tem_reforco": 0, "qtd_reforcos": 0, "conferir": "",
    }


def gerar_ficticios(quantidade: int, semente: int = 0) -> list[dict]:
    """Chapas e pedidos inventados (faixas parecidas com as reais), com a proposta das regras."""
    sorteio = random.Random(semente)
    linhas = []
    for i in range(quantidade):
        larg = float(sorteio.randrange(100, 1500, 10))
        comp = float(sorteio.randrange(200, 3000, 10))
        # item pequeno (os dois lados até 600) pode ter 4, 8 ou 16 pilhas; o resto, 1 ou 2
        pequeno = max(larg, comp) <= 600
        p = Pedido(
            esp=sorteio.choice([0.5, 0.6, 0.75, 0.9, 1.0, 1.2, 1.5, 2.0, 2.65, 3.0]),
            larg=larg, comp=comp,
            pedido_kg=float(sorteio.randrange(300, 2600, 50)),
            pilhas=sorteio.choice([1, 2, 4, 8, 16] if pequeno else [1, 1, 1, 2]),
        )
        pr = propor_palete(p)
        while pr.avisos and p.paletes < 20:  # passou da altura: divide em mais paletes
            p = Pedido(p.esp, p.larg, p.comp, p.pedido_kg, p.paletes + 1, p.pilhas, pr.grade)
            pr = propor_palete(p)
        linha = linha_base(p, pr)
        linha["arquivo"] = f"ficticio-{i + 1:04d}"
        linhas.append(linha)
    return linhas
