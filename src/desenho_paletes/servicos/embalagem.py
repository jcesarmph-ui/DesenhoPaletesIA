"""Embalagem do palete fechado: qual exemplo de carga fechada usar no desenho.

Regra do usuário (2026-12-04): o arquivo de regras do ZWCAD tem dezenas de desenhos de carga
fechada; o PDF usa **o desenho do exemplo que mais se encaixa** (não um desenhado pelo
programa) — "se em paletes desse tipo usam tantas cantoneiras, o programa sugere também". Os
exemplos vêm de ``dados/cargas_fechadas.json`` (``leitura/cargas_fechadas.py``). Cada palete
aprovado (GERAR DESENHO) entra no banco (``embalagens_aprovadas.csv``) com o exemplo usado e
pesa mais na escolha dos próximos.
"""

from __future__ import annotations

import csv
import json
import math
from collections import Counter
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from pathlib import Path

DESENHOS = "cargas_fechadas.json"
APROVADAS = "embalagens_aprovadas.csv"
VIZINHOS = 5  # quantos exemplos parecidos votam


@dataclass(frozen=True)
class Embalagem:
    """O que vai na carga fechada (quantidades)."""

    transversais: int = 3
    longitudinais: int = 2
    cantoneiras: int = 14
    protetores: int = 4


PADRAO = Embalagem()  # o mais comum nos exemplos (44 de 79)


@dataclass(frozen=True)
class Exemplo:
    comprimento: float
    largura: float
    transversais: int
    longitudinais: int
    cantoneiras: int
    protetores: int
    desenho: int  # id do exemplo de carga fechada (desenho)
    origem: str  # "ZWCAD" ou "aprovado <nº do desenho> <data>"

    @property
    def embalagem(self) -> Embalagem:
        return Embalagem(self.transversais, self.longitudinais, self.cantoneiras,
                         self.protetores)


@dataclass(frozen=True)
class Sugestao:
    embalagem: Embalagem
    desenho: dict | None  # o exemplo de carga fechada (linhas + textos) para o PDF
    parecidos: int  # quantos exemplos votaram (0 = sem exemplos)


def ler_desenhos(pasta: Path) -> dict[int, dict]:
    arq = Path(pasta) / DESENHOS
    if not arq.exists():
        return {}
    return {d["id"]: d for d in json.loads(arq.read_text(encoding="utf-8"))}


def carregar(pasta: Path, desenhos: dict[int, dict] | None = None) -> list[Exemplo]:
    """Exemplos do ZWCAD + paletes aprovados."""
    desenhos = ler_desenhos(pasta) if desenhos is None else desenhos
    exemplos = [Exemplo(d["comprimento"], d["largura"], d["transversais"], d["longitudinais"],
                        d["cantoneiras"], d["protetores"], d["id"], "ZWCAD")
                for d in desenhos.values()]
    arq = Path(pasta) / APROVADAS
    if arq.exists():
        with open(arq, encoding="utf-8-sig", newline="") as f:
            exemplos += [Exemplo(float(r["comprimento"]), float(r["largura"]),
                                 int(r["transversais"]), int(r["longitudinais"]),
                                 int(r["cantoneiras"]), int(r["protetores"]), int(r["desenho"]),
                                 r["origem"]) for r in csv.DictReader(f, delimiter=";")]
    return exemplos


def _distancia(e: Exemplo, comp: float, larg: float) -> float:
    return math.hypot((e.comprimento - comp) / 1000, (e.largura - larg) / 500)


def sugerir(pasta: Path, comprimento: float, largura: float) -> Sugestao:
    """Os exemplos de tamanho mais parecido votam na embalagem inteira (aprovado vale 2;
    empate: a do mais parecido); o desenho é o do exemplo mais parecido com essa embalagem."""
    desenhos = ler_desenhos(pasta)
    exemplos = carregar(pasta, desenhos)
    if not exemplos:
        return Sugestao(PADRAO, None, 0)
    comp, larg = max(comprimento, largura), min(comprimento, largura)
    perto = sorted(exemplos, key=lambda e: _distancia(e, comp, larg))[:VIZINHOS]
    votos: Counter = Counter()
    for i, e in enumerate(perto):
        votos[e.embalagem] += (2 if e.origem != "ZWCAD" else 1) + (VIZINHOS - i) * 0.01
    emb = votos.most_common(1)[0][0]
    com_desenho = [e for e in exemplos if e.embalagem == emb and e.desenho in desenhos]
    escolhido = min(com_desenho, key=lambda e: _distancia(e, comp, larg), default=None)
    return Sugestao(emb, desenhos[escolhido.desenho] if escolhido else None, len(perto))


def registrar_aprovada(pasta: Path, comprimento: float, largura: float, sug: Sugestao,
                       desenho_pdf: str) -> None:
    """O palete aprovado vira exemplo de embalagem para os próximos."""
    if sug.desenho is None:
        return
    arq = Path(pasta) / APROVADAS
    novo = not arq.exists()
    e = sug.embalagem
    linha = Exemplo(round(max(comprimento, largura)), round(min(comprimento, largura)),
                    e.transversais, e.longitudinais, e.cantoneiras, e.protetores,
                    sug.desenho["id"], f"aprovado {desenho_pdf} {datetime.now():%d/%m/%Y}")
    with open(arq, "a", encoding="utf-8-sig" if novo else "utf-8", newline="") as f:
        w = csv.DictWriter(f, [c.name for c in fields(Exemplo)], delimiter=";")
        if novo:
            w.writeheader()
        w.writerow(asdict(linha))
