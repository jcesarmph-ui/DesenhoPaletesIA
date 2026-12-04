"""Junta o inventário (medidas) com a lista de peças e monta a base de exemplos material → palete.

Cada linha da base é um exemplo para a rede neural: de um lado o material (espessura, largura,
comprimento), do outro o palete que foi desenhado para ele (tamanho, cotas, peso, madeiras e
reforços).

Madeira × reforço (regra do usuário, 2026-12-04): as **madeiras** são as da horizontal e da
vertical, as das cotas com setas, que vão de ponta a ponta do palete — o comprimento delas é a
largura ou o comprimento do palete. **Todo o resto é reforço**: normalmente mais peças e mais
curtas, mas pode ser maior (ex.: 312 mm) quando ocupa o vão inteiro entre duas madeiras.
Na prática as peças ficam ou a até 2% da medida do palete, ou muito longe dela (mais de 20%);
as poucas que ficam no meio contam como madeira e vão para a coluna "conferir". Peça maior que o
próprio palete não pode ser reforço: vai só para "conferir" (medida do palete mal lida).
Desenho sem nenhuma madeira fica fora da base: o OCR leu só as peças curtas.

Uso: python -m desenho_paletes.base.exemplos <inventario.csv> <pecas.csv> <exemplos.csv>
Tudo fica em dados/ (fora do Git): são medidas reais da empresa (ADR 0002).
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

from desenho_paletes.leitura.pecas_em_lote import serve_para_a_base

MADEIRA_CERTA = 0.02  # até 2% da largura/comprimento do palete: madeira, sem dúvida
MADEIRA_LIMITE = 0.20  # mais que 20% de diferença: reforço

COLUNAS = [
    "pasta", "arquivo", "obsoleto",
    # material e pedido (entrada da rede)
    "esp", "larg", "comp", "chapa_estimada", "pedido_kg",
    # palete (saída da rede)
    "palete_menor", "palete_maior", "cotas_h", "cotas_v", "peso_palete_kg",
    "madeiras", "reforcos", "tem_reforco", "qtd_reforcos", "conferir",
]

_PECA = re.compile(r"(\d+)x(\d+)")


def separar_pecas(
    texto: str, medidas_palete: tuple[float, float]
) -> tuple[list[tuple[int, int]], list[tuple[int, int]], list[tuple[int, int]]]:
    """Separa a lista de peças em madeiras, reforços e peças a conferir.

    '4x1860 3x308 6x240' num palete 1183 x 1860 → madeiras [(4, 1860)],
    reforços [(3, 308), (6, 240)], conferir [].
    """
    madeiras, reforcos, conferir = [], [], []
    for qtd, comp in _PECA.findall(texto):
        peca = (int(qtd), int(comp))
        diferenca = min(abs(peca[1] - m) / m for m in medidas_palete)
        if peca[1] > max(medidas_palete) * (1 + MADEIRA_LIMITE):
            conferir.append(peca)
        elif diferenca > MADEIRA_LIMITE:
            reforcos.append(peca)
        else:
            madeiras.append(peca)
            if diferenca > MADEIRA_CERTA:
                conferir.append(peca)
    return madeiras, reforcos, conferir


def _texto(pecas: list[tuple[int, int]]) -> str:
    return " ".join(f"{q}x{c}" for q, c in pecas)


def _chave(linha: dict) -> tuple[str, str, str]:
    return linha["pasta"], linha["arquivo"], str(linha["obsoleto"])


def montar(inventario: list[dict], pecas: list[dict]) -> list[dict]:
    """Um exemplo por desenho que serve, com a lista de peças lida e pelo menos uma madeira.

    Desenho antigo (sem a medida da chapa, mas com o peso do pedido): a chapa é estimada pelo
    tamanho do palete (decisão do usuário, 2026-12-04), sem espessura, e `chapa_estimada` = 1.
    """
    pecas_por_desenho = {_chave(p): p["pecas"] for p in pecas if not p["problema"]}
    exemplos = []
    for linha in inventario:
        texto = pecas_por_desenho.get(_chave(linha))
        if not serve_para_a_base(linha) or not texto:
            continue
        medidas = (float(linha["palete_menor"]), float(linha["palete_maior"]))
        madeiras, reforcos, conferir = separar_pecas(texto, medidas)
        if not madeiras:
            continue
        exemplo = {c: linha[c] for c in COLUNAS if c in linha}
        estimada = str(linha["completo"]) != "1"
        if estimada:
            exemplo.update(esp="", larg=linha["palete_menor"], comp=linha["palete_maior"])
        exemplo["chapa_estimada"] = int(estimada)
        exemplo.update(
            madeiras=_texto(madeiras),
            reforcos=_texto(reforcos),
            tem_reforco=int(bool(reforcos)),
            qtd_reforcos=sum(q for q, _ in reforcos),
            conferir=_texto(conferir),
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
