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
     [<exemplos_dxf.csv> [<ignorar_dxf.txt>]]   (desenhos lidos do DXF do ZWCAD)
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
PESO_MAXIMO_PALETE = 500  # kg; acima disso o peso do palete de madeira foi mal lido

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
        try:
            peso = float(exemplo.get("peso_palete_kg") or 0)
        except ValueError:
            peso = PESO_MAXIMO_PALETE + 1
        if peso > PESO_MAXIMO_PALETE:  # OCR leu errado (ex.: "4316625 kg")
            exemplo["conferir"] = (exemplo["conferir"] + " peso lido errado").strip()
            exemplo["peso_palete_kg"] = ""
        exemplos.append(exemplo)
    return exemplos


def _codigo_do_arquivo(arquivo: str) -> str:
    """'50-06-0052 rev C.pdf' → '06-52'; '06-052' (rótulo do DXF) → '06-52'."""
    m = re.search(r"(?:50-)?(\d{2})-(\d{3,4})", arquivo)
    return f"{m.group(1)}-{int(m.group(2))}" if m else arquivo


def _palete(linha: dict) -> tuple:
    """Palete comparável: PDF escreve '3x247 6x150', DXF '6x150 3x246.7' — é o mesmo."""

    def pecas(texto: str) -> tuple:
        return tuple(sorted((int(q), round(float(c))) for q, c in
                            re.findall(r"(\d+)x([\d.]+)", texto)))

    return (round(float(linha["palete_menor"] or 0)), round(float(linha["palete_maior"] or 0)),
            pecas(linha["madeiras"]), pecas(linha["reforcos"]))


def juntar_dxf(
    exemplos: list[dict], desenhos_dxf: list[dict], ignorar: set[str] = frozenset()
) -> list[dict]:
    """Acrescenta os desenhos lidos do DXF do ZWCAD (cotas exatas, sem OCR).

    - o mesmo código com o mesmo palete que já veio do PDF entra uma vez só;
    - o mesmo código com palete diferente é outra revisão: entra também (desenho obsoleto
      está correto, só desatualizado — decisão do usuário);
    - o DXF não traz a medida da chapa: ela é estimada pelo tamanho do palete
      (`chapa_estimada` = 1, sem espessura), como nos desenhos antigos dos PDFs;
    - `ignorar`: "código" ou "código peso" (ex.: "99-001 20kg") que o usuário mandou deixar fora.
    """
    ja_tem = {(_codigo_do_arquivo(e["arquivo"]), _palete(e)) for e in exemplos}
    novos = []
    for d in desenhos_dxf:
        rotulo = f"{d['codigo']} {d['peso_palete_kg']}kg"
        if d["codigo"] in ignorar or rotulo in ignorar or d["conferir"] or not d["madeiras"]:
            continue
        chave = (_codigo_do_arquivo(d["codigo"]), _palete(d))
        if chave in ja_tem:
            continue
        ja_tem.add(chave)
        novos.append({
            "pasta": "DXF ZWCAD", "arquivo": rotulo, "obsoleto": 0,
            "esp": "", "larg": d["palete_menor"], "comp": d["palete_maior"],
            "chapa_estimada": 1, "pedido_kg": d["pedido_kg"],
            "palete_menor": d["palete_menor"], "palete_maior": d["palete_maior"],
            "cotas_h": d["cotas_h"], "cotas_v": d["cotas_v"],
            "peso_palete_kg": d["peso_palete_kg"], "madeiras": d["madeiras"],
            "reforcos": d["reforcos"], "tem_reforco": int(d["tem_reforco"]),
            "qtd_reforcos": int(d["qtd_reforcos"]), "conferir": "",
        })
    return exemplos + novos


def _ler_csv(caminho: Path) -> list[dict]:
    with caminho.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def _ler_ignorar(caminho: Path | None) -> set[str]:
    """Um código por linha ("06-015" ou "06-026 32kg"); '#' começa comentário."""
    if not caminho or not caminho.exists():
        return set()
    linhas = (lin.split("#")[0].strip() for lin in caminho.read_text(encoding="utf-8").splitlines())
    return {lin for lin in linhas if lin}


def gerar(
    inventario: Path, pecas: Path, saida: Path,
    dxf: Path | None = None, ignorar: Path | None = None,
) -> list[dict]:
    exemplos = montar(_ler_csv(inventario), _ler_csv(pecas))
    if dxf:
        exemplos = juntar_dxf(exemplos, _ler_csv(dxf), _ler_ignorar(ignorar))
    with saida.open("w", newline="", encoding="utf-8-sig") as f:  # -sig: Excel abre acentos
        w = csv.DictWriter(f, COLUNAS, delimiter=";")
        w.writeheader()
        w.writerows(exemplos)
    return exemplos


if __name__ == "__main__":
    extras = [Path(a) for a in sys.argv[4:6]]
    feitos = gerar(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), *extras)
    com = sum(int(e["tem_reforco"]) for e in feitos)
    do_dxf = sum(1 for e in feitos if e["pasta"] == "DXF ZWCAD")
    print(f"{len(feitos)} exemplos ({com} com reforço, {len(feitos) - com} sem; "
          f"{do_dxf} do DXF)")
