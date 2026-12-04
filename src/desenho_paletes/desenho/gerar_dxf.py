"""Gera o desenho da proposta em DXF, para abrir no ZWCAD (Etapa 5).

Segue o jeito dos desenhos da empresa (arquivo do ZWCAD lido na Etapa 1/3):
- vista de cima; madeiras de cima inteiras e madeiras de baixo aparecendo entre elas
  (camada DESENHO);
- **todo reforço hachurado** (ANSI31, camada COTA) — regra do usuário, para a marcenaria saber
  na hora que é reforço;
- cotas encadeadas a partir da borda esquerda (posição de cada madeira de cima) e, na vertical,
  comprimento, distância da corrente e vão entre as madeiras de baixo (camada COTA);
- rótulo "código - peso kg  Palete p/ N kg" e lista "N PEÇAS COM X mm" (camada 0).

Feito com a ezdxf (a mesma biblioteca que lê o DXF): desenhar é conta, não precisa de IA.
"""

from __future__ import annotations

from pathlib import Path

import ezdxf

from desenho_paletes.servicos.proposta import Peca, PropostaCompleta

LARGURA_MADEIRA = 65.0
ALTURA_TEXTO = 40.0
ESTILO_COTA = {"dimtxt": 30, "dimasz": 20, "dimexe": 10, "dimexo": 5, "dimdec": 1,
               "dimlfac": 1,  # o estilo pronto da ezdxf multiplica por 100 (feito p/ cm)
               "dimdsep": ord(","), "dimtad": 1}


def _mm(v: float) -> str:
    v = round(v, 1)
    return (str(int(v)) if v == int(v) else f"{v:.1f}").replace(".", ",")


def _retangulo(msp, x0: float, y0: float, x1: float, y1: float, camada: str = "DESENHO"):
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)),
                 ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        msp.add_line(a, b, dxfattribs={"layer": camada})


def _no_papel(pc: Peca, comprimento: float) -> tuple[float, float, float, float]:
    """Peça da proposta (y cresce para baixo, ponta de cima = 0) → retângulo no DXF (y para
    cima, ponta de cima = comprimento)."""
    y_topo = comprimento - pc.y
    return pc.x, y_topo - pc.comprimento, pc.x + pc.largura, y_topo


def gerar_dxf(proposta: PropostaCompleta, destino: Path, codigo: str = "06-XXX") -> Path:
    pr = proposta
    doc = ezdxf.new("R2018", setup=True)
    doc.header["$INSUNITS"] = 4  # milímetros
    for nome, cor in (("DESENHO", 7), ("COTA", 3)):
        if nome not in doc.layers:
            doc.layers.add(nome, color=cor)
    msp = doc.modelspace()
    comp = pr.comprimento
    cima = sorted((pc for pc in pr.pecas if pc.tipo == "cima"), key=lambda p: p.x)
    baixo = sorted((pc for pc in pr.pecas if pc.tipo == "baixo"), key=lambda p: p.y)
    reforcos = [pc for pc in pr.pecas if pc.tipo == "reforco"]

    # madeiras de cima: retângulos inteiros
    for pc in cima:
        _retangulo(msp, *_no_papel(pc, comp))
    # madeiras de baixo: só as bordas, entre as madeiras de cima (ficam por baixo delas)
    # (duas madeiras juntas entre pilhas não deixam vão: nada a desenhar ali)
    vaos = [(cima[i].x + LARGURA_MADEIRA, cima[i + 1].x) for i in range(len(cima) - 1)
            if cima[i + 1].x - cima[i].x - LARGURA_MADEIRA > 1]
    for pc in baixo:
        _, y0, _, y1 = _no_papel(pc, comp)
        for v0, v1 in vaos:
            msp.add_line((v0, y0), (v1, y0), dxfattribs={"layer": "DESENHO"})
            msp.add_line((v0, y1), (v1, y1), dxfattribs={"layer": "DESENHO"})
    # reforços: contorno + hachura (todos hachurados)
    for pc in reforcos:
        x0, y0, x1, y1 = _no_papel(pc, comp)
        for x in (x0, x1):  # as pontas do reforço (linha curta de 65 mm)
            if all(abs(x - c.x) > 0.5 and abs(x - c.x - LARGURA_MADEIRA) > 0.5 for c in cima):
                msp.add_line((x, y0), (x, y1), dxfattribs={"layer": "DESENHO"})
        hachura = msp.add_hatch(dxfattribs={"layer": "COTA"})
        hachura.set_pattern_fill("ANSI31", scale=8)
        hachura.paths.add_polyline_path([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])

    # cotas na horizontal: da borda esquerda até a borda direita de cada madeira de cima
    for i, pc in enumerate(cima[1:]):
        msp.add_linear_dim(
            base=(0, comp + 80 + i * 70), p1=(0, comp), p2=(pc.x + LARGURA_MADEIRA, comp),
            dimstyle="EZDXF", override=ESTILO_COTA, dxfattribs={"layer": "COTA"}).render()
    # cotas na vertical: comprimento, corrente (ponta → 1ª madeira de baixo) e vão entre fileiras
    verticais = [(0, comp, -250)]
    if baixo:
        primeira = comp - baixo[0].y
        verticais.append((primeira, comp, -100))
        if len(baixo) > 1:
            verticais.append((comp - baixo[-1].y, primeira, -175))
    for y0, y1, x_base in verticais:
        msp.add_linear_dim(
            base=(x_base, 0), p1=(0, y0), p2=(0, y1), angle=90,
            dimstyle="EZDXF", override=ESTILO_COTA, dxfattribs={"layer": "COTA"}).render()

    # rótulo e lista de peças
    rotulo = f"{codigo} - {pr.peso_palete_kg:.0f}kg\\PPalete p/ {pr.pedido.pedido_kg:.0f} kg"
    msp.add_mtext(rotulo, dxfattribs={"layer": "0", "char_height": ALTURA_TEXTO * 1.5,
                                      "insert": (0, comp + 80 + len(cima) * 70 + 200)})
    nomes = {"cima": "", "baixo": "", "reforco": " (REFORÇO - hachurado)"}
    linhas = [f"{q} PEÇA{'S' if q > 1 else ''} COM {_mm(c)}mm{nomes[t]}" for q, c, t in pr.lista]
    linhas.append(f"Peso calculado do palete: {_mm(pr.peso_palete_kg)} kg")
    msp.add_mtext("\\P".join(linhas), dxfattribs={
        "layer": "0", "char_height": ALTURA_TEXTO, "insert": (pr.largura + 300, comp)})

    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(destino)
    return destino
