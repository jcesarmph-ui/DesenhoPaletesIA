"""Exemplos de carga fechada do arquivo de regras do ZWCAD (DXF) → desenhos reaproveitáveis.

O arquivo de regras tem dezenas de desenhos do palete fechado (carga, fitas de arqueamento,
cantoneiras, protetores de canto), cada um com os seus textos ("Cantoneira Polionda (14x)"…).
O usuário pediu (2026-12-04) que o PDF use **um desses desenhos**, o que mais se encaixa, em
vez de um desenhado pelo programa. Aqui cada exemplo é separado e guardado assim:

- **linhas**: todos os traços do desenho (blocos explodidos; hachuras ficam de fora — eram
  preenchimentos cheios), já com as setas que apontam para cada peça;
- **textos**: onde está cada texto, de que tipo é (protetor, cantoneira, fita transversal,
  fita longitudinal), altura e alinhamento — o PDF escreve no mesmo lugar o texto novo, com
  as quantidades do exemplo e o comprimento das fitas da conta;
- quantidades e o tamanho do palete (tirado do comprimento das fitas).

Um exemplo = um grupo de traços ligados entre si (as setas ligam os textos ao desenho).
Sai em ``dados/cargas_fechadas.json`` (dados da empresa: fora do Git).

Uso: python -m desenho_paletes.leitura.cargas_fechadas <arquivo.dxf> <saida.json>
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

TIPOS = {
    "protetor": re.compile(r"Protetor de canto.*?\((\d+)x\)", re.I | re.S),
    "cantoneira": re.compile(r"Cantoneira Polionda.*?\((\d+)x\)", re.I | re.S),
    "transversal": re.compile(r"Fita para arqueamento.*?transversal.*?(\d{3,5})\s*mm\s*\((\d+)x\)",
                              re.I | re.S),
    "longitudinal": re.compile(
        r"Fita para arqueamento.*?longitudinal.*?(\d{3,5})\s*mm\s*\((\d+)x\)", re.I | re.S),
}
JUNTA = 20.0  # traços com pontas a menos disso fazem parte do mesmo desenho
MIN_TRACOS = 150  # menos que isso não é um desenho de carga (é texto solto, seta perdida…)
TEXTO_LONGE = 2500.0  # texto a mais que isso do desenho não é dele
ALTURA_TIPICA, ALTURA_PALETE, FOLGA_FITA = 60.0, 130.0, 100.0


def tipo_do_texto(texto: str) -> str | None:
    for tipo, rx in TIPOS.items():
        if rx.search(texto):
            return tipo
    return None


def _ler_entidades(dxf: Path):
    import ezdxf
    from ezdxf import path as caminho

    doc = ezdxf.readfile(dxf)
    tracos, textos = [], []

    def somar(e, profundidade=0):
        t = e.dxftype()
        try:
            if t == "LINE":
                tracos.append((e.dxf.start.x, e.dxf.start.y, e.dxf.end.x, e.dxf.end.y))
            elif t in ("LWPOLYLINE", "POLYLINE", "ARC", "CIRCLE", "ELLIPSE", "SPLINE"):
                pts = [(p.x, p.y) for p in caminho.make_path(e).flattening(5)]
                tracos.extend((a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:], strict=False))
            elif t == "MTEXT":
                p = e.dxf.insert
                textos.append({"x": p.x, "y": p.y, "texto": e.plain_text(),
                               "altura": e.dxf.char_height,
                               "anexo": e.dxf.get("attachment_point", 1)})
            elif t == "TEXT":
                p = e.dxf.insert
                textos.append({"x": p.x, "y": p.y, "texto": e.dxf.text,
                               "altura": e.dxf.height, "anexo": 7})
            elif t in ("INSERT", "DIMENSION", "LEADER", "MULTILEADER") and profundidade < 4:
                for v in e.virtual_entities():
                    somar(v, profundidade + 1)
        except Exception:  # entidade estranha: pula (não pode derrubar a leitura toda)
            pass

    for e in doc.modelspace():
        somar(e)
    return tracos, textos


LARGURA_LETRA = 0.66  # largura média de uma letra no ZWCAD, em alturas de texto
PERTO_TEXTO = 150.0  # ponta de seta a menos disso de um texto é a seta dele
SETA_MIN = 80.0  # traço menor que isso não é seta (é detalhe do desenho)


def caixa_do_texto(t: dict) -> tuple[float, float, float, float]:
    """Retângulo aproximado do texto no ZWCAD (x0, y0, x1, y1), com y para cima."""
    linhas = t["texto"].split("\n")
    larg = LARGURA_LETRA * t["altura"] * max(len(lin) for lin in linhas)
    alto = 1.6 * t["altura"] * len(linhas)
    col, lin = (t["anexo"] - 1) % 3, (t["anexo"] - 1) // 3
    x0 = t["x"] - larg * col / 2
    y1 = t["y"] + alto * lin / 2
    return x0, y1 - alto, x0 + larg, y1


def _distancia_ao_traco(x, y, a, b, c, d) -> float:
    dx, dy = c - a, d - b
    q = dx * dx + dy * dy
    k = 0.0 if q == 0 else max(0.0, min(1.0, ((x - a) * dx + (y - b) * dy) / q))
    return math.hypot(x - (a + k * dx), y - (b + k * dy))


def tirar_setas_soltas(linhas: list[list[float]], textos: list[dict]) -> list[list[float]]:
    """Tira as setas que não levam a nenhum texto da embalagem (o texto delas era outra
    coisa, que não é copiada): traço comprido com uma ponta solta — sem encostar em nenhum
    outro traço — longe de todos os textos. Pedido do usuário: "alguns [riscos] vão pra
    lugar nenhum"."""
    celula = 50.0
    grade = defaultdict(set)
    for i, (a, b, c, d) in enumerate(linhas):
        for gx in range(int(min(a, c) // celula) - 1, int(max(a, c) // celula) + 2):
            for gy in range(int(min(b, d) // celula) - 1, int(max(b, d) // celula) + 2):
                grade[(gx, gy)].add(i)
    caixas = [caixa_do_texto(t) for t in textos]

    def solta(i, x, y):
        vizinhos = grade.get((int(x // celula), int(y // celula)), ())
        return all(j == i or _distancia_ao_traco(x, y, *linhas[j]) > 4 for j in vizinhos)

    def longe_dos_textos(x, y):
        return all(math.hypot(max(c[0] - x, 0, x - c[2]), max(c[1] - y, 0, y - c[3]))
                   > PERTO_TEXTO for c in caixas)

    # a seta do texto tem uma ponta no texto e a outra solta no desenho: essa fica
    fora = {i for i, (a, b, c, d) in enumerate(linhas)
            if math.hypot(c - a, d - b) >= SETA_MIN
            and all(longe_dos_textos(x, y) for x, y in ((a, b), (c, d)))
            and any(solta(i, x, y) for x, y in ((a, b), (c, d)))}
    return [s for i, s in enumerate(linhas) if i not in fora]


def separar_exemplos(tracos: list[tuple], textos: list[dict]) -> list[dict]:
    """Grupos de traços ligados que têm textos de embalagem por perto → exemplos."""
    nossos = [dict(t, tipo=tipo_do_texto(t["texto"])) for t in textos]
    nossos = [t for t in nossos if t["tipo"]]
    if not nossos:
        return []
    x0 = min(t["x"] for t in nossos) - 4000
    x1 = max(t["x"] for t in nossos) + 4000
    y0 = min(t["y"] for t in nossos) - 4000
    y1 = max(t["y"] for t in nossos) + 4000
    tr = [s for s in tracos if x0 <= s[0] <= x1 and y0 <= s[1] <= y1]

    pai = list(range(len(tr)))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i

    grade = defaultdict(list)
    for i, (a, b, c, d) in enumerate(tr):
        for x, y in ((a, b), (c, d)):
            grade[(round(x / JUNTA), round(y / JUNTA))].append(i)
    for (cx, cy), ids in grade.items():
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in grade.get((cx + dx, cy + dy), []):
                    a, b = raiz(ids[0]), raiz(j)
                    if a != b:
                        pai[a] = b
    grupos = defaultdict(list)
    for i in range(len(tr)):
        grupos[raiz(i)].append(tr[i])
    desenhos = [g for g in grupos.values() if len(g) >= MIN_TRACOS]

    def caixa(g):
        xs = [v for s in g for v in (s[0], s[2])]
        ys = [v for s in g for v in (s[1], s[3])]
        return min(xs), min(ys), max(xs), max(ys)

    caixas = [caixa(g) for g in desenhos]

    def distancia(t, c):
        dx = max(c[0] - t["x"], 0, t["x"] - c[2])
        dy = max(c[1] - t["y"], 0, t["y"] - c[3])
        return math.hypot(dx, dy)

    textos_de = defaultdict(list)
    for t in nossos:
        i = min(range(len(caixas)), key=lambda k: distancia(t, caixas[k]))
        if distancia(t, caixas[i]) <= TEXTO_LONGE:
            textos_de[i].append(t)

    exemplos = []
    for i, g in enumerate(desenhos):
        tx = textos_de.get(i, [])
        quantos = {}
        tamanho = {}
        for t in tx:
            m = TIPOS[t["tipo"]].search(t["texto"])
            if t["tipo"] in ("transversal", "longitudinal"):
                tamanho[t["tipo"]] = int(m.group(1))
                quantos[t["tipo"]] = int(m.group(2))
            else:
                quantos[t["tipo"]] = int(m.group(1))
        # só serve se tem as duas fitas (dá o tamanho do palete) e a cantoneira
        if not {"transversal", "longitudinal", "cantoneira"} <= set(quantos):
            continue
        comp = (tamanho["longitudinal"] - FOLGA_FITA) / 2 - ALTURA_TIPICA
        larg = (tamanho["transversal"] - FOLGA_FITA) / 2 - ALTURA_TIPICA - ALTURA_PALETE
        cx0, cy0, _, _ = caixas[i]
        g = tirar_setas_soltas([list(s) for s in g], tx)
        exemplos.append({
            "id": len(exemplos) + 1,
            "comprimento": round(comp), "largura": round(larg),
            "transversais": quantos["transversal"], "longitudinais": quantos["longitudinal"],
            "cantoneiras": quantos["cantoneira"], "protetores": quantos.get("protetor", 4),
            # coordenadas a partir do canto do desenho (números menores no arquivo)
            "linhas": [[round(a - cx0, 1), round(b - cy0, 1), round(c - cx0, 1),
                        round(d - cy0, 1)] for a, b, c, d in g],
            "textos": [{"x": round(t["x"] - cx0, 1), "y": round(t["y"] - cy0, 1),
                        "tipo": t["tipo"], "texto": t["texto"], "altura": t["altura"],
                        "anexo": t["anexo"]} for t in tx],
        })
    return exemplos


# ---------------------------------------------------------------- madeiras do exemplo
# Usuário (2026-12-07): o palete fechado do PDF mostrou 2 madeiras quando o proposto tinha 3 —
# "essa parte é importante para o marceneiro e a embalagem saberem como o palete vai ficar".
# O desenho não diz quantas madeiras tem, mas toda ponta de madeira à vista tem a CAVA
# desenhada (corte 10×30 no pé): contando as cavas de cada face, sai o número de madeiras.
TAN30 = math.tan(math.radians(30))
MAX_MADEIRAS = 8  # mais que isso numa face é leitura errada (nenhum palete real tem)


def _cavas(linhas: list) -> list[tuple[int, float, float, float]]:
    """Cavas achadas: (face, x, y, profundidade). face −1 = face da esquerda, +1 = direita.

    Cava na isométrica = dois traços em pé, da mesma altura (a profundidade), afastados de
    ~2 a 3 vezes essa altura; do alto de cada um sai o fundo da cava, inclinado a 30° (às
    vezes cortado pela fita que passa na frente), e do pé de cada um sai a borda da madeira.
    """
    em_pe = [(a, min(b, d), max(b, d)) for a, b, c, d in linhas
             if abs(a - c) < 0.3 and abs(b - d) > 0.5]
    inclinadas = [s for s in linhas if abs(s[2] - s[0]) > 0.3
                  and abs(abs((s[3] - s[1]) / (s[2] - s[0])) - TAN30) < 0.05]

    def sai(x, y, tol, inc=None):
        for a, b, c, d in inclinadas:
            if math.hypot(a - x, b - y) < tol or math.hypot(c - x, d - y) < tol:
                if inc is None or abs((d - b) / (c - a) - inc) < 0.06:
                    return True
        return False

    achadas = []
    for i, (x1, y1a, y1b) in enumerate(em_pe):
        h = y1b - y1a
        for x2, y2a, y2b in em_pe[i + 1:]:
            if abs(h - (y2b - y2a)) > 0.1 * h or not 1.8 * h <= abs(x1 - x2) <= 3.3 * h:
                continue
            inc = (y2b - y1b) / (x2 - x1)
            tol = 0.08 * h + 0.3
            if (abs(abs(inc) - TAN30) > 0.06 or not sai(x1, y1b, tol, inc)
                    or not sai(x2, y2b, tol, inc) or not sai(x1, y1a, tol)
                    or not sai(x2, y2a, tol)):
                continue
            face = 1 if (y2b - y1b) * (x2 - x1) > 0 else -1
            achadas.append((face, (x1 + x2) / 2, min(y1a, y2a), h))
    if not achadas:
        return []
    # a cava é a MENOR forma desse tipo no desenho (fivelas e cantoneiras parecidas são maiores)
    menor = min(c[3] for c in achadas)
    achadas = [c for c in achadas if abs(c[3] - menor) < 0.15 * menor]
    # uma madeira = uma posição na face: duas cavas uma em cima da outra (a fita passando na
    # frente corta o desenho e a mesma ponta aparece duas vezes) contam uma vez só
    unicas = []
    for c in sorted(achadas, key=lambda c: c[2]):
        if not any(c[0] == u[0] and abs(c[1] - u[1]) < 2 * c[3] for u in unicas):
            unicas.append(c)
    return unicas


def contar_madeiras(linhas: list) -> dict | None:
    """Madeiras do palete do exemplo: {"maior": nº de madeiras ao longo do lado maior,
    "menor": ao longo do lado menor, "certo": False se não dá para saber qual lado é qual}.
    None = não achou cavas nas duas faces (não dá para comparar com a proposta)."""
    cavas = _cavas(linhas)
    esq = [c for c in cavas if c[0] < 0]
    dir_ = [c for c in cavas if c[0] > 0]
    if len(esq) < 2 or len(dir_) < 2:
        return None
    for face in (esq, dir_):  # duas madeiras (mesmo juntas) ficam a 65 mm ≈ 6,5 cavas
        xs = sorted(c[1] for c in face)
        if any(b - a < 4 * face[0][3] for a, b in zip(xs, xs[1:], strict=False)):
            return None  # cavas apertadas demais: leu outra coisa (pilha de chapas…)

    # tamanho de cada face na folha: só os traços da caixa (em pé ou a 30°; as setas dos
    # textos ficam de fora). O canto da frente é o ponto mais baixo; a face da esquerda vai
    # dele até a ponta esquerda, a da direita até a ponta direita.
    caixa = [s for s in linhas if abs(s[0] - s[2]) < 0.3
             or abs(abs((s[3] - s[1]) / (s[2] - s[0])) - TAN30) < 0.05]
    pontos = [(x, y) for a, b, c, d in caixa for x, y in ((a, b), (c, d))]
    canto = min(pontos, key=lambda q: q[1])[0]
    face_esq = canto - min(x for x, _ in pontos)
    face_dir = max(x for x, _ in pontos) - canto
    # as pontas que aparecem na face CURTA são das madeiras que correm ao longo do lado maior
    curta, comprida = (esq, dir_) if face_esq <= face_dir else (dir_, esq)
    if max(len(curta), len(comprida)) > MAX_MADEIRAS:  # leu traço de chapa como cava
        return None
    return {"maior": len(curta), "menor": len(comprida),
            "certo": abs(face_esq - face_dir) > 0.1 * max(face_esq, face_dir)}


def ler(dxf: Path) -> list[dict]:
    tracos, textos = _ler_entidades(Path(dxf))
    exemplos = separar_exemplos(tracos, textos)
    for e in exemplos:
        e["madeiras"] = contar_madeiras(e["linhas"])
    return exemplos


def main(argv: list[str]) -> None:
    dxf, saida = Path(argv[0]), Path(argv[1])
    exemplos = ler(dxf)
    saida.write_text(json.dumps(exemplos, ensure_ascii=False), encoding="utf-8")
    print(f"{len(exemplos)} exemplos de carga fechada -> {saida}")


if __name__ == "__main__":
    main(sys.argv[1:])
