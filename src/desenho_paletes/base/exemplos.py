"""Junta o inventário (medidas) com a lista de peças e monta a base de exemplos material → palete.

Cada linha da base é um exemplo para a rede neural: de um lado o material (espessura, largura,
comprimento), do outro o palete que foi desenhado para ele (tamanho, cotas, peso, madeiras e
reforços).

Reforço = peça curta (regra confirmada pelo usuário em 2026-12-04): quase sempre 6 ou 12
unidades, de cerca de 120 a 259 mm. Só aparece na lista de peças (vista isométrica).

Uso: python -m desenho_paletes.base.exemplos <inventario.csv> <pecas.csv> <exemplos.csv>
Tudo fica em dados/ (fora do Git): são medidas reais da empresa (ADR 0002).
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

REFORCO_MIN_MM = 100
REFORCO_MAX_MM = 259  # o grupo seguinte (~280–350 mm, 3 unidades) ainda não foi confirmado

COLUNAS = [
    "pasta", "arquivo", "obsoleto",
    # material (entrada da rede)
    "esp", "larg", "comp",
    # palete (saída da rede)
    "palete_menor", "palete_maior", "cotas_h", "cotas_v", "peso_palete_kg",
    "madeiras", "reforcos", "tem_reforco", "qtd_reforcos",
]

_PECA = re.compile(r"(\d+)x(\d+)")


def separar_pecas(texto: str) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """'4x1860 3x308 6x240' → madeiras [(4, 1860), (3, 308)] e reforços [(6, 240)]."""
    madeiras, reforcos = [], []
    for qtd, comp in _PECA.findall(texto):
        peca = (int(qtd), int(comp))
        if REFORCO_MIN_MM <= peca[1] <= REFORCO_MAX_MM:
            reforcos.append(peca)
        else:
            madeiras.append(peca)
    return madeiras, reforcos


def _texto(pecas: list[tuple[int, int]]) -> str:
    return " ".join(f"{q}x{c}" for q, c in pecas)


def _chave(linha: dict) -> tuple[str, str, str]:
    return linha["pasta"], linha["arquivo"], str(linha["obsoleto"])


def montar(inventario: list[dict], pecas: list[dict]) -> list[dict]:
    """Um exemplo por desenho completo que tem a lista de peças lida sem problema."""
    pecas_por_desenho = {_chave(p): p["pecas"] for p in pecas if not p["problema"]}
    exemplos = []
    for linha in inventario:
        texto = pecas_por_desenho.get(_chave(linha))
        if str(linha["completo"]) != "1" or not texto:
            continue
        madeiras, reforcos = separar_pecas(texto)
        exemplo = {c: linha[c] for c in COLUNAS if c in linha}
        exemplo.update(
            madeiras=_texto(madeiras),
            reforcos=_texto(reforcos),
            tem_reforco=int(bool(reforcos)),
            qtd_reforcos=sum(q for q, _ in reforcos),
        )
        exemplos.append(exemplo)
    return exemplos


def _ler_csv(caminho: Path) -> list[dict]:
    with caminho.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def gerar(inventario: Path, pecas: Path, saida: Path) -> list[dict]:
    exemplos = montar(_ler_csv(inventario), _ler_csv(pecas))
    with saida.open("w", newline="", encoding="utf-8-sig") as f:  # -sig: Excel abre acentos
        w = csv.DictWriter(f, COLUNAS, delimiter=";")
        w.writeheader()
        w.writerows(exemplos)
    return exemplos


if __name__ == "__main__":
    feitos = gerar(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
    com = sum(e["tem_reforco"] for e in feitos)
    print(f"{len(feitos)} exemplos ({com} com reforço, {len(feitos) - com} sem)")
