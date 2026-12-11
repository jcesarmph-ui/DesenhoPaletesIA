"""Embalagem do palete fechado: qual exemplo de carga fechada usar no desenho.

Regra do usuário (2026-12-04): o arquivo de regras do ZWCAD tem dezenas de desenhos de carga
fechada; o PDF usa **o desenho do exemplo que mais se encaixa** (não um desenhado pelo
programa) — "se em paletes desse tipo usam tantas cantoneiras, o programa sugere também". Os
exemplos vêm de ``dados/cargas_fechadas.json`` (``leitura/cargas_fechadas.py``). Cada palete
aprovado (GERAR DESENHO) entra no banco (``embalagens_aprovadas.csv``) com o exemplo usado e
pesa mais na escolha dos próximos.

Usuário (2026-12-07): o desenho copiado precisa ter **as mesmas madeiras do palete proposto**
("essa parte é importante para o marceneiro e a embalagem saberem como o palete vai ficar").
Cada exemplo tem as madeiras contadas pelas cavas (``leitura/cargas_fechadas.contar_madeiras``);
sem exemplo com as mesmas madeiras, o PDF desenha o palete fechado a partir da proposta.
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
# exemplo mais longe que isso (≈600 mm no comprimento ou 300 na largura) já tem outra cara
DISTANCIA_MAX = 0.3  # "exemplo igual": tamanho bem parecido (usuário, 2026-12-11)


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
    lista = json.loads(arq.read_text(encoding="utf-8"))
    if any("madeiras" not in d for d in lista):  # arquivo de antes da contagem: conta 1 vez
        from desenho_paletes.leitura.cargas_fechadas import contar_madeiras

        for d in lista:
            d.setdefault("madeiras", contar_madeiras(d["linhas"]))
        arq.write_text(json.dumps(lista, ensure_ascii=False), encoding="utf-8")
    return {d["id"]: d for d in lista}


def madeiras_do_palete(cima: int, baixo: int, comprimento: float,
                       largura: float) -> tuple[int, int]:
    """(madeiras ao longo do lado maior, ao longo do lado menor). As de cima correm no
    comprimento do palete; as de baixo, na largura."""
    return (cima, baixo) if comprimento >= largura else (baixo, cima)


def mesmas_madeiras(contadas: dict | None, madeiras: tuple[int, int]) -> bool:
    if not contadas:
        return False
    if (contadas["maior"], contadas["menor"]) == tuple(madeiras):
        return True
    # palete quase quadrado: não dá para saber qual lado é qual — vale qualquer um
    return not contadas.get("certo", True) and (contadas["menor"], contadas["maior"]) == tuple(
        madeiras)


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


def sugerir(pasta: Path, comprimento: float, largura: float,
            madeiras: tuple[int, int] | None = None) -> Sugestao:
    """Os exemplos de tamanho mais parecido votam na embalagem inteira (aprovado vale 2;
    empate: a do mais parecido); o desenho é o do exemplo mais parecido com essa embalagem.

    ``madeiras`` (ao longo do lado maior, do menor): só serve desenho com essas madeiras; o
    mais parecido no tamanho (de preferência com a embalagem votada). Nenhum → desenho None
    (o PDF desenha o palete fechado a partir da proposta)."""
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
    if madeiras is not None:
        iguais = [e for e in exemplos if e.desenho in desenhos
                  and _distancia(e, comp, larg) <= DISTANCIA_MAX
                  and mesmas_madeiras(desenhos[e.desenho].get("madeiras"), madeiras)]
        if not iguais:
            return Sugestao(emb, None, len(perto))
        escolhido = min(iguais, key=lambda e: (e.embalagem != emb, _distancia(e, comp, larg)))
        return Sugestao(escolhido.embalagem, desenhos[escolhido.desenho], len(perto))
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
