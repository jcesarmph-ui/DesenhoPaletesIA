"""Lê os desenhos de palete direto do arquivo do ZWCAD salvo em DXF (sem OCR).

No PDF o desenho é uma "foto" e o OCR erra; no DXF cada cota, linha e hachura vem exata.
Cada desenho tem um rótulo "06-026 - 37kg Palete p/2500 kg" (código, peso do palete e, às
vezes, o peso total do pedido) logo acima da vista de cima do palete.

Como o desenho é montado (vista de cima, confirmado pelo usuário em 2026-12-04):
- **madeiras de cima**: as linhas compridas (do comprimento do palete), em pares de 65 mm;
- **madeiras de baixo**: as fileiras na outra direção, também com 65 mm, que aparecem
  "quebradas" entre as madeiras de cima;
- **reforços**: ficam em cima das madeiras de baixo, **entre as madeiras de cima**. Às vezes
  completam o vão inteiro, às vezes não (aí uma linha curta de 65 mm fecha a peça). **A hachura
  identifica o reforço.** O reforço que não completa o vão fica encostado na madeira do lado de
  dentro (mais perto do meio do palete).

Uso: python -m desenho_paletes.leitura.leitor_dxf <arquivo.dxf> <saida.csv>
A saída fica em dados/ (fora do Git): são medidas reais da empresa (ADR 0002).
"""

from __future__ import annotations

import csv
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

LARGURA_MADEIRA = 65.0
FOLGA = 2.0  # mm de tolerância ao comparar medidas do desenho
DISTANCIA_GRUPO = 150.0  # peças mais perto que isso são do mesmo desenho
CAMADAS = {"DESENHO", "COTA", "0"}

ROTULO = re.compile(
    r"(\d{2}-\d{3,4})\s*-\s*(\d+)\s*kg(?:.*?p/\s*(\d+)\s*kg)?", re.IGNORECASE | re.DOTALL
)

COLUNAS = [
    "codigo", "peso_palete_kg", "pedido_kg", "palete_menor", "palete_maior",
    "cotas_h", "cotas_v", "madeiras", "reforcos", "tem_reforco", "qtd_reforcos",
    "reforcos_hachurados", "conferir",
]


@dataclass
class DesenhoDXF:
    codigo: str
    peso_palete_kg: int
    pedido_kg: int | None
    cotas_h: list[float] = field(default_factory=list)
    cotas_v: list[float] = field(default_factory=list)
    madeiras_cima: int = 0
    comp_madeira_cima: float = 0.0
    madeiras_baixo: int = 0
    comp_madeira_baixo: float = 0.0
    reforcos: list[float] = field(default_factory=list)  # comprimento de cada peça
    hachurados: int = 0
    conferir: list[str] = field(default_factory=list)

    def linha_csv(self) -> dict:
        medidas = sorted(x for x in (self.comp_madeira_cima, self.comp_madeira_baixo) if x)
        madeiras = [f"{n}x{_mm(c)}" for n, c in
                    ((self.madeiras_cima, self.comp_madeira_cima),
                     (self.madeiras_baixo, self.comp_madeira_baixo)) if n]
        return {
            "codigo": self.codigo,
            "peso_palete_kg": self.peso_palete_kg,
            "pedido_kg": self.pedido_kg or "",
            "palete_menor": _mm(medidas[0]) if medidas else "",
            "palete_maior": _mm(medidas[-1]) if medidas else "",
            "cotas_h": " ".join(_mm(c) for c in self.cotas_h),
            "cotas_v": " ".join(_mm(c) for c in self.cotas_v),
            "madeiras": " ".join(madeiras),
            "reforcos": _agrupar_pecas(self.reforcos),
            "tem_reforco": int(bool(self.reforcos)),
            "qtd_reforcos": len(self.reforcos),
            "reforcos_hachurados": self.hachurados,
            "conferir": " | ".join(self.conferir),
        }


def _mm(valor: float) -> str:
    """1400.0 → '1400'; 268.75 → '268.8'."""
    v = round(valor, 1)
    return str(int(v)) if v == int(v) else str(v)


def _agrupar_pecas(pecas: list[float]) -> str:
    """[150, 268.8, 150] → '2x150 1x268.8' (do mais curto para o mais longo)."""
    contagem = Counter(round(p, 1) for p in pecas)
    return " ".join(f"{n}x{_mm(c)}" for c, n in sorted(contagem.items()))


# ---- leitura do arquivo --------------------------------------------------------------------
def ler_dxf(caminho: Path) -> list[DesenhoDXF]:
    """Todos os desenhos com rótulo "código - N kg" do arquivo, na ordem da esquerda p/ direita."""
    from ezdxf import recover

    doc, _ = recover.readfile(str(caminho))
    return ler_modelo(doc.modelspace())


def ler_modelo(msp) -> list[DesenhoDXF]:
    from ezdxf import bbox

    rotulos, itens = [], []
    for e in msp:
        if e.dxf.layer not in CAMADAS:
            continue
        if e.dxftype() == "MTEXT":
            m = ROTULO.search(e.plain_text())
            if m:
                rotulos.append((m, e.dxf.insert.x, e.dxf.insert.y))
            continue
        if e.dxftype() not in ("LINE", "HATCH", "DIMENSION"):
            continue
        try:
            caixa = bbox.extents([e], fast=True)
        except Exception:  # entidade quebrada não derruba a leitura
            continue
        if caixa.has_data:
            itens.append((e, caixa.extmin.x, caixa.extmin.y, caixa.extmax.x, caixa.extmax.y))

    grupos = _agrupar(itens)
    desenhos = []
    for m, rx, ry in sorted(rotulos, key=lambda r: r[1]):
        # o desenho é o grupo grande logo abaixo do rótulo (até 1,5 m), na mesma coluna
        perto = [g for g in grupos if g["topo"] < ry and g["topo"] > ry - 1500
                 and g["x0"] < rx + 600 and g["x1"] > rx - 600 and len(g["ents"]) >= 15]
        d = DesenhoDXF(m.group(1), int(m.group(2)), int(m.group(3)) if m.group(3) else None)
        if not perto:
            d.conferir.append("desenho não encontrado abaixo do rótulo")
        else:
            grupo = max(perto, key=lambda g: g["topo"])  # o mais próximo do rótulo
            medir(d, grupo["ents"])
        desenhos.append(d)
    return desenhos


def _agrupar(itens: list) -> list[dict]:
    """Junta as peças que se tocam (com folga) — cada grupo é uma vista de um desenho."""
    pai = list(range(len(itens)))

    def raiz(i: int) -> int:
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i

    g, celula = DISTANCIA_GRUPO, 500.0
    grade: dict[tuple[int, int], list[int]] = defaultdict(list)
    for i, (_, x0, y0, x1, y1) in enumerate(itens):
        for gx in range(int((x0 - g) // celula), int((x1 + g) // celula) + 1):
            for gy in range(int((y0 - g) // celula), int((y1 + g) // celula) + 1):
                for j in grade[(gx, gy)]:
                    _, a0, b0, a1, b1 = itens[j]
                    if a0 - g <= x1 and x0 - g <= a1 and b0 - g <= y1 and y0 - g <= b1:
                        pai[raiz(i)] = raiz(j)
                grade[(gx, gy)].append(i)
    juntos: dict[int, list[int]] = defaultdict(list)
    for i in range(len(itens)):
        juntos[raiz(i)].append(i)
    return [
        {
            "ents": [itens[i][0] for i in ids],
            "x0": min(itens[i][1] for i in ids),
            "x1": max(itens[i][3] for i in ids),
            "topo": max(itens[i][4] for i in ids),
        }
        for ids in juntos.values()
    ]


# ---- medição de um desenho -----------------------------------------------------------------
def medir(d: DesenhoDXF, ents: list) -> None:
    """Preenche cotas, madeiras e reforços a partir das entidades da vista de cima."""
    linhas_h, linhas_v = [], []  # (fixo, ini, fim): y fixo p/ horizontal, x fixo p/ vertical
    for e in ents:
        if e.dxftype() == "DIMENSION":
            valor, horizontal = _cota(e)
            if valor:
                (d.cotas_h if horizontal else d.cotas_v).append(valor)
        elif e.dxftype() == "LINE":
            s, t = e.dxf.start, e.dxf.end
            if abs(s.y - t.y) < 0.5:
                linhas_h.append((s.y, min(s.x, t.x), max(s.x, t.x)))
            elif abs(s.x - t.x) < 0.5:
                linhas_v.append((s.x, min(s.y, t.y), max(s.y, t.y)))
    d.cotas_h = sorted(set(d.cotas_h), reverse=True)
    d.cotas_v = sorted(set(d.cotas_v), reverse=True)

    # as madeiras de cima são as linhas mais compridas do desenho
    maior_h = max((b - a for _, a, b in linhas_h), default=0)
    maior_v = max((b - a for _, a, b in linhas_v), default=0)
    if maior_v >= maior_h:
        cima, baixo, vertical = linhas_v, linhas_h, True
    else:
        cima, baixo, vertical = linhas_h, linhas_v, False
    comprido = max(maior_v, maior_h)
    if not comprido:
        d.conferir.append("sem linhas")
        return
    bordas = _pares(sorted({round(f, 1) for f, a, b in cima if b - a >= comprido * 0.9}))
    d.madeiras_cima, d.comp_madeira_cima = len(bordas), comprido
    if len(bordas) < 2:
        d.conferir.append("menos de 2 madeiras de cima")
        return
    vaos = [(bordas[i] + LARGURA_MADEIRA, bordas[i + 1]) for i in range(len(bordas) - 1)]
    inicio, fim = bordas[0], bordas[-1] + LARGURA_MADEIRA
    d.comp_madeira_baixo = fim - inicio
    meio = (inicio + fim) / 2

    # fileiras de baixo: linhas na outra direção, dentro dos vãos, em pares de 65 mm
    niveis = sorted({round(f, 1) for f, a, b in baixo
                     if any(a >= v0 - FOLGA and b <= v1 + FOLGA for v0, v1 in vaos)})
    fileiras = _pares(niveis)
    d.madeiras_baixo = len(fileiras)

    # reforços hachurados
    ocupados = []  # (fileira, ini, fim) já contados
    for e in ents:
        if e.dxftype() != "HATCH":
            continue
        for ini, fim_, lado in _caminhos(e, vertical):
            fil = next((f for f in fileiras if f - FOLGA <= lado <= f + LARGURA_MADEIRA + FOLGA),
                       None)
            if fil is None:
                d.conferir.append(f"hachura fora das fileiras ({_mm(fim_ - ini)})")
                continue
            d.reforcos.append(fim_ - ini)
            d.hachurados += 1
            ocupados.append((fil, ini, fim_))

    # reforços sem hachura: linhas curtas de 65 mm (paralelas às madeiras de cima) num vão
    cortes: dict[tuple[float, tuple[float, float]], set[float]] = defaultdict(set)
    for f_x, a, b in cima:
        if abs((b - a) - LARGURA_MADEIRA) > FOLGA:
            continue
        fil = next((f for f in fileiras if abs(a - f) <= FOLGA), None)
        vao = next(((v0, v1) for v0, v1 in vaos if v0 + FOLGA < f_x < v1 - FOLGA), None)
        if fil is None or vao is None:
            continue
        if any(o_f == fil and o_i - FOLGA <= f_x <= o_fim + FOLGA for o_f, o_i, o_fim in ocupados):
            continue  # linha que só fecha uma hachura
        cortes[(fil, vao)].add(round(f_x, 1))
    for (_fil, (v0, v1)), xs in cortes.items():
        xs = sorted(xs)
        if len(xs) == 1:
            # um toco só: encostado na madeira do lado de dentro (mais perto do meio)
            x = xs[0]
            d.reforcos.append(v1 - x if (v0 + v1) / 2 < meio else x - v0)
        elif len(xs) == 2:
            # dois tocos, um encostado em cada madeira; o meio do vão fica vazio
            d.reforcos += [xs[0] - v0, v1 - xs[1]]
        else:
            d.conferir.append(f"vão com {len(xs)} cortes")
    _ajustar_pelas_cotas(d, vertical)
    d.reforcos = _juntar_medidas(d.reforcos)


def _ajustar_pelas_cotas(d: DesenhoDXF, vertical: bool) -> None:
    """Quem manda é a cota, não a escala do desenho (regra do usuário).

    A geometria diz onde estão as peças; a medida vem da maior cota de cada direção. Se o
    desenho não estiver em escala 1:1, as medidas são corrigidas pela proporção da cota e o
    desenho vai para "conferir".
    """
    cotas_cima = d.cotas_v if vertical else d.cotas_h
    cotas_baixo = d.cotas_h if vertical else d.cotas_v
    for nome, cotas in (("cima", cotas_cima), ("baixo", cotas_baixo)):
        atributo = f"comp_madeira_{nome}"
        medido = getattr(d, atributo)
        if not cotas or not medido:
            d.conferir.append(f"madeira de {nome} sem cota")
            continue
        escala = max(cotas) / medido
        if abs(escala - 1) > 0.01:
            d.conferir.append(f"desenho fora de escala ({nome}: cota {max(cotas):g} × "
                              f"desenho {medido:.1f}); medidas corrigidas pela cota")
            if nome == "baixo":  # os reforços ficam ao longo das madeiras de baixo
                d.reforcos = [r * escala for r in d.reforcos]
        setattr(d, atributo, max(cotas))


def _pares(bordas: list[float]) -> list[float]:
    """Bordas de madeira (65 mm entre uma e outra) → posição da primeira borda de cada madeira."""
    def a_65(j: int) -> bool:
        return j + 1 < len(bordas) and abs(bordas[j + 1] - bordas[j] - LARGURA_MADEIRA) <= FOLGA

    madeiras, i = [], 0
    while i < len(bordas) - 1:
        if a_65(i):
            madeiras.append(bordas[i])
            # duas madeiras encostadas (entre pilhas) dividem a linha do meio: 3 linhas a 65
            if a_65(i + 1) and not a_65(i + 2):
                madeiras.append(bordas[i + 1])
                i += 3
                continue
            i += 2
        else:
            i += 1
    return madeiras


def _juntar_medidas(pecas: list[float], tolerancia: float = 0.3) -> list[float]:
    """186,25 desenhado vira 186,2 numa peça e 186,3 noutra: medidas a até 0,3 mm viram uma só."""
    resultado, grupo = [], []
    for p in sorted(pecas):
        if grupo and p - grupo[0] > tolerancia:
            resultado += [round(sum(grupo) / len(grupo), 1)] * len(grupo)
            grupo = []
        grupo.append(p)
    if grupo:
        resultado += [round(sum(grupo) / len(grupo), 1)] * len(grupo)
    return resultado


def _cota(e) -> tuple[float, bool]:
    """Valor da cota e se ela é horizontal."""
    try:
        valor = round(float(e.get_measurement()), 1)
        p2, p3 = e.dxf.defpoint2, e.dxf.defpoint3
    except Exception:
        return 0.0, True
    tipo = e.dxf.dimtype & 0x0F
    if tipo == 0 and e.dxf.hasattr("angle"):  # cota linear: o ângulo diz a direção
        horizontal = round(e.dxf.angle) % 180 == 0
    else:
        horizontal = abs(p3.x - p2.x) >= abs(p3.y - p2.y)
    return valor, horizontal


def _caminhos(hachura, vertical: bool):
    """Cada contorno da hachura → (início, fim) ao longo da fileira e o lado de baixo dela."""
    for caminho in hachura.paths:
        if hasattr(caminho, "vertices"):
            pontos = [(v[0], v[1]) for v in caminho.vertices]
        else:
            pontos = [(a.start[0], a.start[1]) for a in caminho.edges if hasattr(a, "start")]
        if not pontos:
            continue
        xs, ys = [p[0] for p in pontos], [p[1] for p in pontos]
        if vertical:  # madeiras de cima em pé → fileira deitada: comprimento em x
            yield min(xs), max(xs), min(ys)
        else:
            yield min(ys), max(ys), min(xs)


def salvar_csv(desenhos: list[DesenhoDXF], destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "w", newline="", encoding="utf-8-sig") as arq:
        escritor = csv.DictWriter(arq, fieldnames=COLUNAS, delimiter=";")
        escritor.writeheader()
        for d in desenhos:
            escritor.writerow(d.linha_csv())


def main(argv: list[str]) -> int:
    desenhos = ler_dxf(Path(argv[1]))
    salvar_csv(desenhos, Path(argv[2]))
    com = sum(1 for d in desenhos if d.reforcos)
    conferir = sum(1 for d in desenhos if d.conferir)
    print(f"{len(desenhos)} desenhos lidos, {com} com reforço, {conferir} para conferir")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
