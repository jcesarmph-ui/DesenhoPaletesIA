"""Passa por todos os PDFs de uma pasta e grava a tabela do inventário (CSV).

Uso: python -m desenho_paletes.leitura.inventario <pasta dos desenhos> <arquivo.csv>
A pasta e o CSV ficam em dados/ (fora do Git): são desenhos reais da empresa.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

from desenho_paletes.leitura.leitor_pdf import ler_pdf

COLUNAS = [
    "pasta", "arquivo", "obsoleto", "codigo", "esp", "larg", "comp", "palete_menor",
    "palete_maior", "cotas_h", "cotas_v", "peso_palete_kg", "capacidade_kg", "data", "problema",
    "completo",
]


def esta_completo(linha: dict) -> bool:
    """Só serve para aprender o desenho que tem dimensão do item E cotas do palete.

    Regra do usuário (2026-12-02): os que não têm essas informações são ignorados.
    """
    return all(linha.get(c) for c in ("esp", "larg", "comp", "palete_menor", "cotas_h"))


def gerar(pasta: Path, saida: Path) -> list[dict]:
    linhas = []
    for pdf in sorted(pasta.rglob("*.pdf")):
        obsoleto = "obsoleto" in pdf.parent.name.lower()
        grupo = (pdf.parent.parent if obsoleto else pdf.parent).name
        linha = {"pasta": grupo, "arquivo": pdf.name, "obsoleto": int(obsoleto)}
        try:
            d = ler_pdf(pdf)
        except Exception as erro:  # PDF vazio ou corrompido: registra e segue
            linha["problema"] = f"não abriu: {erro.__class__.__name__}"
            linhas.append(linha)
            continue
        esp, larg, comp = d.item or ("", "", "")
        menor, maior = d.palete or ("", "")
        linha.update(
            codigo=d.codigo, esp=esp, larg=larg, comp=comp, palete_menor=menor,
            palete_maior=maior, cotas_h=" ".join(map(str, d.cotas_horizontais)),
            cotas_v=" ".join(map(str, d.cotas_verticais)), peso_palete_kg=d.peso_palete_kg,
            capacidade_kg=d.capacidade_kg, data=d.data,
            problema="" if d.palete else "sem cotas",
        )
        linhas.append(linha)
    for linha in linhas:
        linha["completo"] = int(esta_completo(linha))
    with saida.open("w", newline="", encoding="utf-8-sig") as f:  # -sig: Excel abre acentos
        w = csv.DictWriter(f, COLUNAS, delimiter=";")
        w.writeheader()
        w.writerows(linhas)
    return linhas


if __name__ == "__main__":
    linhas = gerar(Path(sys.argv[1]), Path(sys.argv[2]))
    print(f"{len(linhas)} desenhos lidos -> {sys.argv[2]}")
