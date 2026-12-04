"""Lê o PDF de um desenho de palete e separa o que interessa ao programa.

O que dá para ler como texto no PDF gerado pelo ZWCAD:
- o carimbo (material, desenhista, data, descrição, dimensão do item, código, peso);
- as cotas da vista de cima (números maiores que o texto do carimbo).
Os textos em itálico (Embalagem, fitas, "4 PEÇAS COM…") viraram linhas no PDF e não saem
como texto — e não precisam: pilhas, fita, filme e altura são calculados (contas do
CalculoPaletes).

A regra (`interpretar`) não conhece o PDF: recebe uma lista de `Texto`. Assim os testes usam
textos inventados, e o adaptador (`ler_pdf`) é a única parte que depende do PyMuPDF.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

# "2,65 x 131,5 x 304,5" ou "1,70 X 581 X 157" (espessura x largura x comprimento)
_DIMENSAO = re.compile(
    r"^\s*(\d+(?:[.,]\d+)?)\s*[xX]\s*(\d+(?:[.,]\d+)?)\s*[xX]\s*(\d+(?:[.,]\d+)?)\s*$"
)
_NUMERO = re.compile(r"^\d+(?:[.,]\d+)?$")
_CODIGO = re.compile(r"^50-\d{2}-\d{3,4}$")
_DATA = re.compile(r"^\d{2}/\d{2}/\d{2,4}$")
# Desenhos antigos trazem "Palete p/ 2500kg" em vez da embalagem
# Peso TOTAL do pedido (regra do usuário, 2026-12-04): o palete só aguenta tudo se o pedido
# couber num palete só. "Palete p/ 2500 kg", "Palete p/2500kg" ou só "p/ 2500 kg".
_PEDIDO = re.compile(r"(?:palete\s*)?p/\s*(\d+)\s*kg", re.IGNORECASE)

# Cota tem letra maior que o carimbo (12,5 × 8,3 nos desenhos atuais)
TAMANHO_MINIMO_COTA = 10.0


@dataclass(frozen=True)
class Texto:
    """Um texto do PDF: conteúdo, direção (vetor) e tamanho da letra."""

    texto: str
    direcao: tuple[float, float]
    tamanho: float


@dataclass
class DesenhoLido:
    arquivo: str = ""
    codigo: str = ""
    item: tuple[float, float, float] | None = None  # espessura, largura, comprimento
    descricao: str = ""
    material: str = ""
    data: str = ""
    peso_palete_kg: float | None = None
    pedido_kg: int | None = None
    cotas_horizontais: list[int] = field(default_factory=list)
    cotas_verticais: list[int] = field(default_factory=list)

    @property
    def palete(self) -> tuple[int, int] | None:
        """Medida do palete = a maior cota de cada direção (menor, maior)."""
        if not self.cotas_horizontais or not self.cotas_verticais:
            return None
        a, b = max(self.cotas_horizontais), max(self.cotas_verticais)
        return (min(a, b), max(a, b))


def _numero(texto: str) -> float:
    return float(texto.replace(",", "."))


def _eh_horizontal(direcao: tuple[float, float]) -> bool:
    return abs(direcao[0]) >= abs(direcao[1])


def interpretar(textos: list[Texto], arquivo: str = "") -> DesenhoLido:
    d = DesenhoLido(arquivo=arquivo)
    carimbo = [t for t in textos if t.tamanho < TAMANHO_MINIMO_COTA]
    for t in textos:
        s = t.texto.strip()
        if m := _DIMENSAO.match(s):
            d.item = tuple(_numero(g) for g in m.groups())  # type: ignore[assignment]
        elif _CODIGO.match(s):
            d.codigo = s
        elif m := _PEDIDO.search(s):
            d.pedido_kg = int(m.group(1))
        elif _NUMERO.match(s) and t.tamanho >= TAMANHO_MINIMO_COTA:
            valor = round(_numero(s))
            alvo = d.cotas_horizontais if _eh_horizontal(t.direcao) else d.cotas_verticais
            alvo.append(valor)
    for t in carimbo:
        s = t.texto.strip()
        if s.lower().startswith("madeira"):
            d.material = s
        elif s.lower().startswith("palete"):
            d.descricao = s
        elif _DATA.match(s) and not d.data:
            d.data = s
        elif _NUMERO.match(s) and d.peso_palete_kg is None:
            d.peso_palete_kg = _numero(s)
    return d


def ler_pdf(caminho: Path) -> DesenhoLido:
    """Adaptador: tira os textos da 1ª página do PDF e interpreta."""
    import pymupdf

    with pymupdf.open(caminho) as doc:
        textos = [
            Texto(
                "".join(s["text"] for s in linha["spans"]),
                tuple(linha["dir"]),
                linha["spans"][0]["size"],
            )
            for bloco in doc[0].get_text("dict")["blocks"]
            for linha in bloco.get("lines", [])
            if linha["spans"]
        ]
    return interpretar(textos, arquivo=caminho.name)
