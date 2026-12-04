"""Embalagem do palete fechado: quantas fitas, cantoneiras e protetores de canto.

Regra do usuário (2026-12-04): o arquivo de regras do ZWCAD tem dezenas de exemplos de carga
fechada; o programa procura os **mais parecidos** (comprimento × largura do palete) e usa o que
eles usam — "se em paletes desse tipo usam tantas cantoneiras, o programa sugere também". O
desenho de cada palete aprovado (GERAR DESENHO) entra no mesmo "banco" e vale para os próximos.

Dos exemplos só se aproveitam os textos ("Fita para arqueamento transversal - 2839mm (3x)",
"Cantoneira Polionda (14x)"…): o tamanho do palete sai do comprimento das fitas, pela mesma
conta do Cálculo de Paletes (fita = (altura + lado) × 2 + 100). Escala e cotas não importam.
"""

from __future__ import annotations

import csv
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from pathlib import Path

ARQUIVO = "embalagens.csv"  # na pasta de dados: exemplos do ZWCAD + aprovados
TEXTOS_DXF = Path("zwcad2") / "textos.csv"  # textos lidos do arquivo de regras
VIZINHOS = 5  # quantos exemplos parecidos votam
ALTURA_TIPICA = 60.0  # mm de pilha, só para tirar o tamanho do palete do tamanho da fita
ALTURA_PALETE = 130.0
FOLGA_FITA = 100.0

_FITA = re.compile(r"Fita para arqueamento.*?(transversal|longitudinal).*?(\d{3,5})\s*mm\s*"
                   r"\((\d+)x\)", re.I)
_CANTONEIRA = re.compile(r"Cantoneira Polionda \((\d+)x\)")
_PROTETOR = re.compile(r"Protetor de canto Polionda \((\d+)x\)")


@dataclass(frozen=True)
class Embalagem:
    """O que vai na carga fechada (quantidades)."""

    transversais: int = 3
    longitudinais: int = 2
    cantoneiras: int = 14
    protetores: int = 4


PADRAO = Embalagem()  # o mais comum nos exemplos (3 transversais, 2 longitudinais, 14, 4)


@dataclass(frozen=True)
class Exemplo:
    comprimento: float
    largura: float
    transversais: int
    longitudinais: int
    cantoneiras: int
    protetores: int
    origem: str  # "ZWCAD" ou "aprovado <nº do desenho>"


@dataclass(frozen=True)
class Sugestao:
    embalagem: Embalagem
    parecidos: int  # quantos exemplos votaram (0 = padrão, sem exemplos)


def exemplos_dos_textos(linhas: list[dict]) -> list[Exemplo]:
    """Textos do DXF (tipo;camada;x;y;texto) → um exemplo por fita transversal com a sua
    longitudinal (e cantoneira / protetor) mais perto no desenho."""
    trans, longs, cant, prot = [], [], [], []
    for r in linhas:
        x, y = float(r["x"]), float(r["y"])
        t = re.sub(r"\s+", " ", r["texto"])
        if m := _FITA.search(t):
            item = (x, y, int(m.group(2)), int(m.group(3)))
            (trans if m.group(1).lower() == "transversal" else longs).append(item)
        if m := _CANTONEIRA.search(t):
            cant.append((x, y, int(m.group(1))))
        if m := _PROTETOR.search(t):
            prot.append((x, y, int(m.group(1))))

    def perto(p, lista, limite=3500.0):
        opcoes = [q for q in lista if math.dist(p[:2], q[:2]) < limite]
        return min(opcoes, key=lambda q: math.dist(p[:2], q[:2])) if opcoes else None

    vistos, exemplos = set(), []
    for t in trans:
        lg = perto(t, longs)
        if lg is None:
            continue
        c, p = perto(t, cant), perto(t, prot, 6000)
        comp = (lg[2] - FOLGA_FITA) / 2 - ALTURA_TIPICA
        larg = (t[2] - FOLGA_FITA) / 2 - ALTURA_TIPICA - ALTURA_PALETE
        ex = Exemplo(round(comp), round(larg), t[3], lg[3],
                     c[2] if c else 2 * (t[3] + lg[3]) + 4, p[2] if p else 4, "ZWCAD")
        if comp > 0 and larg > 0 and ex not in vistos:
            vistos.add(ex)
            exemplos.append(ex)
    return exemplos


def carregar(pasta: Path) -> list[Exemplo]:
    """Exemplos guardados; na primeira vez, monta o arquivo a partir dos textos do ZWCAD."""
    arq = Path(pasta) / ARQUIVO
    if not arq.exists():
        textos = Path(pasta) / TEXTOS_DXF
        if not textos.exists():
            return []
        with open(textos, encoding="utf-8-sig", newline="") as f:
            exemplos = exemplos_dos_textos(list(csv.DictReader(f, delimiter=";")))
        _gravar(arq, exemplos, "w")
        return exemplos
    with open(arq, encoding="utf-8-sig", newline="") as f:
        return [Exemplo(float(r["comprimento"]), float(r["largura"]), int(r["transversais"]),
                        int(r["longitudinais"]), int(r["cantoneiras"]), int(r["protetores"]),
                        r["origem"]) for r in csv.DictReader(f, delimiter=";")]


def _gravar(arq: Path, exemplos: list[Exemplo], modo: str) -> None:
    novo = modo == "w" or not arq.exists()
    arq.parent.mkdir(parents=True, exist_ok=True)
    with open(arq, modo, encoding="utf-8-sig" if novo else "utf-8", newline="") as f:
        w = csv.DictWriter(f, [c.name for c in fields(Exemplo)], delimiter=";")
        if novo:
            w.writeheader()
        for e in exemplos:
            w.writerow(asdict(e))


def sugerir(exemplos: list[Exemplo], comprimento: float, largura: float) -> Sugestao:
    """Os exemplos de tamanho mais parecido votam na embalagem inteira (fitas + cantoneiras +
    protetores juntos, para não misturar um exemplo com outro); a mais votada ganha, empate:
    a do mais parecido. Aprovados contam em dobro (são a palavra mais nova)."""
    if not exemplos:
        return Sugestao(PADRAO, 0)
    comp, larg = max(comprimento, largura), min(comprimento, largura)
    perto = sorted(exemplos, key=lambda e: math.hypot((e.comprimento - comp) / 1000,
                                                      (e.largura - larg) / 500))[:VIZINHOS]
    votos: Counter = Counter()
    for i, e in enumerate(perto):
        emb = Embalagem(e.transversais, e.longitudinais, e.cantoneiras, e.protetores)
        votos[emb] += (2 if e.origem != "ZWCAD" else 1) + (VIZINHOS - i) * 0.01  # desempate
    return Sugestao(votos.most_common(1)[0][0], len(perto))


def registrar_aprovada(pasta: Path, comprimento: float, largura: float, emb: Embalagem,
                       desenho: str) -> None:
    """O palete aprovado vira exemplo de embalagem para os próximos."""
    carregar(pasta)  # garante o arquivo com os exemplos do ZWCAD antes de somar
    _gravar(Path(pasta) / ARQUIVO, [Exemplo(
        round(max(comprimento, largura)), round(min(comprimento, largura)), emb.transversais,
        emb.longitudinais, emb.cantoneiras, emb.protetores,
        f"aprovado {desenho} {datetime.now():%d/%m/%Y}")], "a")
