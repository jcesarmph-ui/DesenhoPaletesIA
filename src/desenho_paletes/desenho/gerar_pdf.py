"""Gera o desenho da proposta em PDF, igual aos desenhos da empresa (botão GERAR DESENHO).

Folha A3 deitada, com moldura (modelo: os desenhos reais lidos na Etapa 1):
- **vista de cima** em escala, com cotas encadeadas (posição de cada madeira de cima) e, na
  vertical, comprimento, distância da corrente e vão entre as madeiras de baixo;
- **vista lateral** (madeira de cima de lado, com as de baixo por baixo);
- **isométrica** do palete com setas "N PEÇAS COM X mm"; **todo reforço hachurado**;
- texto da **embalagem** (pilhas, chapas, altura, peso máximo);
- **tabela de revisões** e **carimbo** (material, tolerância, A3, desenhista, aprovador, data,
  denominação, número do desenho, produto, peso calculado, logo da MG).

Feito com o PyMuPDF (o mesmo que lê os PDFs): o desenho é vetor, como o plotado do ZWCAD.
Nada aqui conhece a tela.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pymupdf

from desenho_paletes.servicos.embalagem import PADRAO, Embalagem
from desenho_paletes.servicos.proposta import Peca, PropostaCompleta

A3 = pymupdf.paper_rect("a3-l")  # 1190,6 × 841,9 pt
MADEIRA = 65.0
PRETO = (0, 0, 0)
BRANCO = (1, 1, 1)
FONTE, ITALICO = "helv", "heit"
COS30, SEN30 = math.cos(math.radians(30)), 0.5


def _mm(v: float) -> str:
    v = round(v, 1)
    return (str(int(v)) if v == int(v) else f"{v:.1f}").replace(".", ",")


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


@dataclass
class Carimbo:
    """O que vai no carimbo e na tabela de revisões."""

    numero: str = "50-XX-NNNN"
    produto: str = ""
    desenhista: str = ""
    aprovador: str = ""
    data: date | None = None
    revisao: str = "A"
    descricao_revisao: str = "Emissão inicial"
    material: str = "Madeira - Pinus 65 x 65 com cava"
    # revisões que já existiam (desenho corrigido): objetos com letra, descricao, data,
    # desenhista, aprovador — ver servicos/revisao.py
    anteriores: list = field(default_factory=list)


# ---------------------------------------------------------------- ajudantes de desenho
def _texto(pg, x, y, texto, tam=9.0, fonte=FONTE, alinhar="esq", girar=0):
    """Texto com a linha de base em (x, y); alinhar: esq, centro, dir."""
    largura = pymupdf.get_text_length(texto, fontname=fonte, fontsize=tam)
    desloc = {"esq": 0, "centro": largura / 2, "dir": largura}[alinhar]
    if girar == 90:  # de baixo para cima (cota vertical)
        pg.insert_text((x, y + desloc), texto, fontname=fonte, fontsize=tam, rotate=90)
    else:
        pg.insert_text((x - desloc, y), texto, fontname=fonte, fontsize=tam)


def _seta(pg, ponta, de, tam=5.0):
    ang = math.atan2(ponta[1] - de[1], ponta[0] - de[0])
    a = (ponta[0] - tam * math.cos(ang - 0.3), ponta[1] - tam * math.sin(ang - 0.3))
    b = (ponta[0] - tam * math.cos(ang + 0.3), ponta[1] - tam * math.sin(ang + 0.3))
    pg.draw_polyline([ponta, a, b, ponta], color=PRETO, fill=PRETO, width=0.3)


def _cota_h(pg, x0, x1, y_ref, y_linha, valor):
    for x in (x0, x1):
        pg.draw_line((x, y_ref - 2), (x, y_linha - 3), color=PRETO, width=0.3)
    pg.draw_line((x0, y_linha), (x1, y_linha), color=PRETO, width=0.3)
    _seta(pg, (x0, y_linha), (x1, y_linha))
    _seta(pg, (x1, y_linha), (x0, y_linha))
    _texto(pg, (x0 + x1) / 2, y_linha - 2.5, _mm(valor), 9, alinhar="centro")


def _cota_v(pg, y0, y1, x_ref, x_linha, valor):
    for y in (y0, y1):
        pg.draw_line((x_ref - 2, y), (x_linha - 3, y), color=PRETO, width=0.3)
    pg.draw_line((x_linha, y0), (x_linha, y1), color=PRETO, width=0.3)
    _seta(pg, (x_linha, y0), (x_linha, y1))
    _seta(pg, (x_linha, y1), (x_linha, y0))
    _texto(pg, x_linha - 2.5, (y0 + y1) / 2, _mm(valor), 9, alinhar="centro", girar=90)


def _hachura(pg, r: pymupdf.Rect, passo=3.0):
    """Linhas a 45° dentro do retângulo (como a ANSI31 do ZWCAD)."""
    # retas x + y = k (de baixo-esquerda para cima-direita), recortadas no retângulo
    k = r.x0 + r.y0 + passo
    while k < r.x1 + r.y1:
        xa, xb = max(r.x0, k - r.y1), min(r.x1, k - r.y0)
        if xb > xa:
            pg.draw_line((xa, k - xa), (xb, k - xb), color=PRETO, width=0.25)
        k += passo


# ---------------------------------------------------------------- vistas
def _vista_de_cima(pg, pr: PropostaCompleta, area: pymupdf.Rect) -> float:
    cima = sorted((p for p in pr.pecas if p.tipo == "cima"), key=lambda p: p.x)
    baixo = sorted((p for p in pr.pecas if p.tipo == "baixo"), key=lambda p: p.y)
    reforcos = [p for p in pr.pecas if p.tipo == "reforco"]
    n_cotas_h = max(len(cima) - 1, 1)
    topo = area.y0 + 16 * n_cotas_h + 10
    esc = min((area.width - 90) / pr.largura, (area.y1 - topo) / pr.comprimento)
    x0 = area.x0 + 85

    def ret(p: Peca) -> pymupdf.Rect:
        return pymupdf.Rect(x0 + p.x * esc, topo + p.y * esc,
                            x0 + (p.x + p.largura) * esc, topo + (p.y + p.comprimento) * esc)

    for p in cima:
        pg.draw_rect(ret(p), color=PRETO, width=0.6)
    vaos = [(cima[i].x + MADEIRA, cima[i + 1].x) for i in range(len(cima) - 1)
            if cima[i + 1].x - cima[i].x - MADEIRA > 1]
    for p in baixo:  # madeira de baixo aparece só entre as de cima
        r = ret(p)
        for v0, v1 in vaos:
            for y in (r.y0, r.y1):
                pg.draw_line((x0 + v0 * esc, y), (x0 + v1 * esc, y), color=PRETO, width=0.6)
    for p in reforcos:
        r = ret(p)
        pg.draw_rect(r, color=PRETO, width=0.6)
        _hachura(pg, r)

    # cotas: da borda esquerda até a borda direita de cada madeira de cima (a maior em cima)
    for i, p in enumerate(reversed(cima[1:])):
        _cota_h(pg, x0, x0 + (p.x + MADEIRA) * esc, topo, area.y0 + 10 + 16 * i,
                p.x + MADEIRA)
    base = topo + pr.comprimento * esc
    _cota_v(pg, topo, base, x0, x0 - 60, pr.comprimento)
    if baixo:
        primeira = baixo[0].y
        _cota_v(pg, topo, topo + primeira * esc, x0, x0 - 20, primeira)
        if len(baixo) > 1:
            _cota_v(pg, topo + primeira * esc, topo + baixo[-1].y * esc, x0, x0 - 40,
                    baixo[-1].y - primeira)
    return esc


def _vista_lateral(pg, pr: PropostaCompleta, x: float, topo: float, esc: float):
    """Madeira de cima vista de lado, com as de baixo (65×65) encostadas por baixo."""
    m = MADEIRA * esc
    pg.draw_rect(pymupdf.Rect(x, topo, x + m, topo + pr.comprimento * esc), color=PRETO,
                 width=0.6)
    for p in (q for q in pr.pecas if q.tipo == "baixo"):
        y = topo + p.y * esc
        pg.draw_rect(pymupdf.Rect(x + m, y, x + 2 * m, y + m), color=PRETO, width=0.6)


@dataclass
class _Caixa:
    x0: float
    y0: float
    z0: float
    x1: float
    y1: float
    z1: float
    tipo: str


def _caixas(pr: PropostaCompleta) -> list[_Caixa]:
    caixas = []
    for p in pr.pecas:
        z0 = 0.0 if p.tipo == "baixo" else MADEIRA
        caixas.append(_Caixa(p.x, p.y, z0, p.x + p.largura, p.y + p.comprimento, z0 + MADEIRA,
                             p.tipo))
    # ordem do pintor: camada de baixo primeiro; na mesma camada, quem está atrás primeiro.
    # Só compara peças que se cruzam na folha: comparar peças longe uma da outra criava
    # ciclos (A atrás de B atrás de C atrás de A) e um reforço era pintado por cima da
    # madeira da frente, parecendo estar em cima dela (ilusão de ótica).
    def faixa_u(c: _Caixa) -> tuple[float, float]:  # posição na horizontal da folha
        return c.x0 - c.y1, c.x1 - c.y0

    def faixa_v(c: _Caixa) -> tuple[float, float]:  # posição na vertical da folha
        return c.x0 + c.y0, c.x1 + c.y1

    def se_cruzam(o: _Caixa, c: _Caixa) -> bool:
        (a0, a1), (b0, b1) = faixa_u(o), faixa_u(c)
        (e0, e1), (f0, f1) = faixa_v(o), faixa_v(c)
        return a0 < b1 - 0.01 and b0 < a1 - 0.01 and e0 < f1 - 0.01 and f0 < e1 - 0.01

    def atras(o: _Caixa, c: _Caixa) -> bool:  # o fica atrás de c (pinta antes)
        if not se_cruzam(o, c):
            return False
        if o.x1 <= c.x0 + 0.01:
            return True
        if c.x1 <= o.x0 + 0.01:
            return False
        return o.y1 <= c.y0 + 0.01

    ordem: list[_Caixa] = []
    for camada in (0.0, MADEIRA):
        resto = [c for c in caixas if c.z0 == camada]
        while resto:
            c = next((c for c in resto if not any(o is not c and atras(o, c) for o in resto)),
                     resto[0])
            ordem.append(c)
            resto.remove(c)
    return ordem


def _isometrica(pg, pr: PropostaCompleta, area: pymupdf.Rect):
    caixas = _caixas(pr)

    def proj(x, y, z):
        return (x - y) * COS30, (x + y) * SEN30 - z

    cantos = [proj(x, y, z) for c in caixas for x in (c.x0, c.x1) for y in (c.y0, c.y1)
              for z in (c.z0, c.z1)]
    xs, ys = [u for u, _ in cantos], [v for _, v in cantos]
    esc = min(area.width / (max(xs) - min(xs)), area.height / (max(ys) - min(ys)))
    ox = area.x0 - min(xs) * esc
    oy = area.y0 - min(ys) * esc

    def pt(x, y, z):
        u, v = proj(x, y, z)
        return pymupdf.Point(ox + u * esc, oy + v * esc)

    tops = sorted((c.x0, c.x1) for c in caixas if c.tipo == "cima")
    vaos = [(a1, b0) for (_, a1), (b0, _) in zip(tops, tops[1:], strict=False) if b0 - a1 > 1]
    reforcos = [c for c in caixas if c.tipo == "reforco"]
    for c in caixas:
        faces = [
            [pt(c.x0, c.y0, c.z1), pt(c.x1, c.y0, c.z1), pt(c.x1, c.y1, c.z1),
             pt(c.x0, c.y1, c.z1)],  # cima
            [pt(c.x0, c.y1, c.z0), pt(c.x1, c.y1, c.z0), pt(c.x1, c.y1, c.z1),
             pt(c.x0, c.y1, c.z1)],  # frente (y maior)
            [pt(c.x1, c.y0, c.z0), pt(c.x1, c.y1, c.z0), pt(c.x1, c.y1, c.z1),
             pt(c.x1, c.y0, c.z1)],  # lado (x maior)
        ]
        for f in faces:
            pg.draw_polyline(f + [f[0]], color=PRETO, fill=BRANCO, width=0.5)
        if c.tipo == "reforco":  # hachura na face de cima
            a, b, _, d = faces[0]
            for t in (0.2, 0.4, 0.6, 0.8):
                p1 = a + (b - a) * t
                p2 = d + (b - a) * min(t + 0.25, 1)
                pg.draw_line(p1, p2, color=PRETO, width=0.3)
    return _pontos_das_setas(caixas, vaos, reforcos, pt)


def _pontos_das_setas(caixas, vaos, reforcos, pt) -> dict[str, list]:
    """Onde cada seta pode encostar, por tipo de peça: pontos que ficam à vista.

    Madeira de cima: alguns pontos ao longo da face de cima. Reforço: o meio da face de cima.
    Madeira de baixo: só aparece nos vãos entre as de cima (e onde não há reforço por cima).
    """
    pontos: dict[str, list] = {"cima": [], "baixo": [], "reforco": []}
    for c in caixas:
        xm, ym = (c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2
        if c.tipo == "cima":
            pontos["cima"] += [pt(xm, c.y0 + (c.y1 - c.y0) * t, c.z1) for t in (0.1, 0.5, 0.9)]
        elif c.tipo == "reforco":
            pontos["reforco"].append(pt(xm, ym, c.z1))
        else:
            livres = [(a, b) for a, b in vaos  # vão sem reforço nenhum por cima: bem à vista
                      if not any(r.x1 > a and r.x0 < b and r.y0 <= ym <= r.y1 for r in reforcos)]
            for a, b in livres or vaos:
                pontos["baixo"].append(pt((a + b) / 2, ym, c.z1))
    return pontos


DISTANCIA_SETAS = 45.0  # pt: pontas das setas pelo menos isso longe uma da outra


def escolher_alvos(tipos: list[str], pontos: dict) -> list:
    """Um ponto por texto, como no desenho real: cada seta na sua peça, espalhadas.

    O desenho é dividido em faixas de cima para baixo na folha, uma por texto: cada seta mira
    a sua faixa (a 1ª lá atrás, a última na frente), fica longe das outras pontas e, entre
    os pontos parecidos, prefere o mais à direita (mais perto do texto).
    """
    todos = [q for t in tipos for q in pontos.get(t) or []]
    if not todos:
        return [None] * len(tipos)
    topo, fundo = min(q.y for q in todos), max(q.y for q in todos)
    alvos: list = []
    for i, t in enumerate(tipos):
        opcoes = pontos.get(t) or []
        if not opcoes:
            alvos.append(None)
            continue
        mira = topo + (fundo - topo) * (i + 0.5) / len(tipos)
        longe = [q for q in opcoes
                 if all(a is None or abs(q - a) >= DISTANCIA_SETAS for a in alvos)] or opcoes
        alvos.append(max(longe, key=lambda q: 0.4 * q.x - abs(q.y - mira)))
    return alvos


def _setas_das_pecas(pg, pr: PropostaCompleta, pontos: dict, x_texto: float, y0: float,
                     passo: float):
    alvos = escolher_alvos([t for _, _, t in pr.lista], pontos)
    for i, (q, c, t) in enumerate(pr.lista):
        y = y0 + i * passo
        texto = f"{q} PEÇA{'S' if q > 1 else ''} COM {_mm(c)}mm"
        if t == "reforco":
            texto += " (REFORÇO)"
        _texto(pg, x_texto, y, texto, 15, ITALICO)
        alvo = alvos[i]
        if alvo is not None:
            pg.draw_line((x_texto - 6, y - 5), (x_texto - 30, y - 5), color=PRETO, width=0.4)
            pg.draw_line((x_texto - 30, y - 5), alvo, color=PRETO, width=0.4)
            _seta(pg, (alvo.x, alvo.y), (x_texto - 30, y - 5), 7)


LARGURA_FILME = 1600.0  # mm: o rolo já vem com 1600 de largura, não se corta (usuário);
# palete mais largo que isso: vale a conta do Cálculo de Paletes (largura + altura da pilha)
FOLGA_FITA = 100.0  # mm somados à fita (Cálculo de Paletes, valores_fixos.folga_fita)
ALTURA_PALETE = 2 * MADEIRA  # madeira de baixo + madeira de cima


@dataclass(frozen=True)
class Contas:
    """Contas da embalagem, as mesmas do Cálculo de Paletes (regras/calculos.py)."""

    altura_pilha: float
    filme_largura: float
    filme_comprimento: float
    fita_transversal: float
    fita_longitudinal: float
    largura_necessaria: float  # largura do palete + altura da pilha (conta do Cálculo)

    @property
    def filme_pela_conta(self) -> bool:
        """O rolo de 1600 não cobre: a largura do filme sai da conta."""
        return self.largura_necessaria > LARGURA_FILME


def calcular_embalagem(pr: PropostaCompleta) -> Contas:
    altura = math.ceil(pr.chapas_por_pilha * pr.pedido.esp)
    return Contas(
        altura_pilha=altura,
        filme_largura=max(LARGURA_FILME, pr.largura + altura),
        filme_comprimento=pr.comprimento * 2 + altura * 2,
        fita_transversal=(altura + ALTURA_PALETE + pr.largura) * 2 + FOLGA_FITA,
        fita_longitudinal=(altura + pr.comprimento) * 2 + FOLGA_FITA,
        largura_necessaria=pr.largura + altura,
    )


def _embalagem(pg, pr: PropostaCompleta, x: float, y: float):
    pilhas = pr.grade[0] * pr.grade[1]
    emb = calcular_embalagem(pr)
    linhas = [
        "Embalagem:",
        f"  -  {pilhas} Pilha{'s' if pilhas > 1 else ''} de {pr.chapas_por_pilha} chapas. "
        f"Altura: {_mm(emb.altura_pilha)}mm",
        "  -  Filme plástico:",
        f"Largura: {_mm(emb.filme_largura)}mm x Comprimento: {_mm(emb.filme_comprimento)}mm",
        f"  -  Peso máximo da embalagem completa: {math.ceil(pr.peso_por_palete_kg)} kg",
    ]
    for i, linha in enumerate(linhas):
        _texto(pg, x, y + i * 24, linha, 13, ITALICO)


def _revisoes(pg, cb: Carimbo, quando: str, direita: float, topo: float):
    """Tabela de revisões: as que já existiam (desenho corrigido) e a desta emissão."""
    larguras = (28, 150, 48, 45, 50)
    x = direita - sum(larguras)
    linhas = [(("Rev.", "Descrição", "Data", "Des.", "Aprov."), FONTE, 9)]
    linhas += [((r.letra, r.descricao, r.data, r.desenhista, r.aprovador), ITALICO, 7.5)
               for r in cb.anteriores]
    linhas.append(((cb.revisao, cb.descricao_revisao, quando, cb.desenhista, cb.aprovador),
                   ITALICO, 7.5))
    for i, (textos, fonte, tam) in enumerate(linhas):
        cx = x
        for w, t in zip(larguras, textos, strict=True):
            r = pymupdf.Rect(cx, topo + i * 16, cx + w, topo + (i + 1) * 16)
            pg.draw_rect(r, color=PRETO, width=0.6)
            caber = tam  # texto comprido diminui para caber na célula
            while caber > 4.5 and pymupdf.get_text_length(t, fontname=fonte,
                                                          fontsize=caber) > w - 4:
                caber -= 0.5
            _texto(pg, r.x0 + w / 2, r.y1 - 4.5, t, caber, fonte, "centro")
            cx += w


def _carimbo(pg, pr: PropostaCompleta, cb: Carimbo, quando: str, r: pymupdf.Rect,
             logo: Path | None):
    """Carimbo no canto de baixo à direita, no formato dos desenhos da empresa."""
    pg.draw_rect(r, color=PRETO, width=1)
    h = r.height / 5  # 5 faixas
    col = (r.x0 + 85, r.x0 + 150, r.x1 - 190, r.x1 - 45)

    def caixa(x0, y0, x1, y1, titulo, valor="", tam=10, centro=True):
        pg.draw_rect(pymupdf.Rect(x0, y0, x1, y1), color=PRETO, width=0.6)
        _texto(pg, x0 + 2, y0 + 8, titulo, 6.5)
        if valor:
            if centro:
                _texto(pg, (x0 + x1) / 2, y1 - 5, valor, tam, alinhar="centro")
            else:
                _texto(pg, x0 + 4, y1 - 5, valor, tam)

    y = [r.y0 + i * h for i in range(6)]
    caixa(r.x0, y[0], col[2], y[1], "Material:", cb.material)
    caixa(col[2], y[0], col[3], y[1], "Tolerancia geral: ±30", "")
    _texto(pg, col[2] + 2, y[1] - 4, "Tolerancia angular: -", 6.5)
    caixa(col[3], y[0], r.x1, y[1], "", "A3", 14)
    caixa(r.x0, y[1], col[0], y[2], "Aprov.:", cb.aprovador, centro=False)
    caixa(r.x0, y[2], col[0], y[3], "Des.:", cb.desenhista, centro=False)
    caixa(col[0], y[1], col[1], y[3], "Escala:", "S/esc.", 11)
    caixa(col[1], y[1], r.x1, y[3], "")
    if logo and Path(logo).exists():
        pg.insert_image(pymupdf.Rect(col[1] + 40, y[1] + 6, r.x1 - 40, y[3] - 6),
                        filename=str(logo), keep_proportion=True)
    caixa(r.x0, y[3], col[0], y[4], "Data:", quando, centro=False)
    esp, larg, comp = pr.pedido.esp, pr.pedido.larg, pr.pedido.comp
    denom = pymupdf.Rect(col[0], y[3], col[2] + 40, y[4])
    caixa(*denom, "Denom.  Prod.:")
    _texto(pg, denom.x0 + denom.width / 2, y[3] + 19, "Palete de madeira para chapa", 9,
           alinhar="centro")
    _texto(pg, denom.x0 + denom.width / 2, y[4] - 3,
           f"{_br(esp)} x {_mm(larg)} x {_mm(comp)}", 9, alinhar="centro")
    caixa(col[2] + 40, y[3], r.x1, y[4], "N/No.", cb.numero, 17)
    caixa(r.x0, y[4], col[0], y[5], "")
    _diedro(pg, pymupdf.Rect(r.x0, y[4], col[0], y[5]))
    caixa(col[0], y[4], r.x1 - 60, y[5], "No Produto:", cb.produto, 10)
    caixa(r.x1 - 60, y[4], r.x1, y[5], "Peso calc. (kg)", _mm(round(pr.peso_palete_kg)), 10)


def _diedro(pg, r: pymupdf.Rect):
    """Símbolo do 1º diedro (tronco de cone + círculos), como no carimbo real."""
    cx, cy = r.x0 + r.width * 0.32, r.y0 + r.height / 2
    pg.draw_polyline([(cx - 14, cy - 4), (cx + 6, cy - 8), (cx + 6, cy + 8), (cx - 14, cy + 4),
                      (cx - 14, cy - 4)], color=PRETO, width=0.5)
    c2 = (r.x0 + r.width * 0.7, cy)
    pg.draw_circle(c2, 8, color=PRETO, width=0.5)
    pg.draw_circle(c2, 4, color=PRETO, width=0.5)
    pg.draw_line((c2[0] - 11, cy), (c2[0] + 11, cy), color=PRETO, width=0.3)
    pg.draw_line((c2[0], cy - 11), (c2[0], cy + 11), color=PRETO, width=0.3)



# ---------------------------------------------------------------- palete embalado
def _caixa_iso(pg, c: _Caixa, pt, largura=0.5):
    """Uma caixa em isométrica: só as 3 faces que aparecem (cima, frente, lado)."""
    faces = [
        [pt(c.x0, c.y0, c.z1), pt(c.x1, c.y0, c.z1), pt(c.x1, c.y1, c.z1), pt(c.x0, c.y1, c.z1)],
        [pt(c.x0, c.y1, c.z0), pt(c.x1, c.y1, c.z0), pt(c.x1, c.y1, c.z1), pt(c.x0, c.y1, c.z1)],
        [pt(c.x1, c.y0, c.z0), pt(c.x1, c.y1, c.z0), pt(c.x1, c.y1, c.z1), pt(c.x1, c.y0, c.z1)],
    ]
    for f in faces:
        pg.draw_polyline(f + [f[0]], color=PRETO, fill=BRANCO, width=largura)


def _vista_embalada(pg, pr: PropostaCompleta, emb: Embalagem, area: pymupdf.Rect):
    """Palete fechado (só para visualizar, sem escala): carga em cima do palete, fitas
    transversais e longitudinais, cantoneiras onde a fita passa na quina e protetores de
    canto — como os exemplos de carga fechada do arquivo de regras do ZWCAD."""
    larg, comp = pr.largura, pr.comprimento
    contas = calcular_embalagem(pr)
    z0 = 2 * MADEIRA
    alto = max(contas.altura_pilha, 0.05 * max(larg, comp))  # fina demais não aparece
    z1 = z0 + alto
    palete = _caixas(pr)
    carga = _Caixa(0, 0, z0, larg, comp, z1, "carga")
    cantos = [(x, y, z) for x in (0, larg) for y in (0, comp) for z in (0, z1)]

    def proj(x, y, z):
        return (x - y) * COS30, (x + y) * SEN30 - z

    us = [proj(*c)[0] for c in cantos]
    vs = [proj(*c)[1] for c in cantos]
    esc = min(area.width / (max(us) - min(us)), area.height / (max(vs) - min(vs)))
    ox = area.x0 + (area.width - (max(us) - min(us)) * esc) / 2 - min(us) * esc
    oy = area.y0 + (area.height - (max(vs) - min(vs)) * esc) / 2 - min(vs) * esc

    def pt(x, y, z):
        u, v = proj(x, y, z)
        return pymupdf.Point(ox + u * esc, oy + v * esc)

    for c in palete:
        _caixa_iso(pg, c, pt, 0.4)
    _caixa_iso(pg, carga, pt, 0.6)
    # divisa das pilhas (grade) na face de cima
    cols, lins = pr.grade if larg <= comp else pr.grade[::-1]
    for i in range(1, cols):
        x = larg * i / cols
        pg.draw_line(pt(x, 0, z1), pt(x, comp, z1), color=PRETO, width=0.3)
    for j in range(1, lins):
        y = comp * j / lins
        pg.draw_line(pt(0, y, z1), pt(larg, y, z1), color=PRETO, width=0.3)

    fita = 18.0  # largura da fita no desenho (mm)
    ys = [comp * (i + 0.5) / emb.transversais for i in range(emb.transversais)]
    xs = [larg * (j + 0.5) / emb.longitudinais for j in range(emb.longitudinais)]
    for y in ys:  # transversal: por cima e descendo pelo lado da direita
        for d in (-fita / 2, fita / 2):
            pg.draw_polyline([pt(0, y + d, z1), pt(larg, y + d, z1), pt(larg, y + d, 0)],
                             color=PRETO, width=0.4)
    for x in xs:  # longitudinal: por cima e descendo pela frente
        for d in (-fita / 2, fita / 2):
            pg.draw_polyline([pt(x + d, 0, z1), pt(x + d, comp, z1), pt(x + d, comp, 0)],
                             color=PRETO, width=0.4)

    tam = 0.025 * max(larg, comp)  # cantoneira e protetor: pequenos, sem escala
    cant = [(larg - tam, y - tam / 2, larg, y + tam / 2) for y in ys]
    cant += [(0, y - tam / 2, tam, y + tam / 2) for y in ys]
    cant += [(x - tam / 2, comp - tam, x + tam / 2, comp) for x in xs]
    cant += [(x - tam / 2, 0, x + tam / 2, tam) for x in xs]
    for x0, y0, x1, y1 in cant:  # cantoneira: dobra na quina, um pouco acima da carga
        _caixa_iso(pg, _Caixa(x0, y0, z1 - tam * 0.6, x1, y1, z1 + tam * 0.15, "c"), pt, 0.4)
    prot = [(x, y) for x in (0, larg - tam * 1.4) for y in (0, comp - tam * 1.4)]
    for x, y in prot:  # protetor de canto: capa nos 4 cantos de cima
        _caixa_iso(pg, _Caixa(x, y, z1 - tam * 0.8, x + tam * 1.4, y + tam * 1.4,
                              z1 + tam * 0.3, "p"), pt, 0.5)

    # textos com setas, como nos desenhos reais
    alvo_prot = pt(larg - tam * 0.7, tam * 0.7, z1 + tam * 0.3)
    alvo_cant = pt(xs[0], 0 + tam / 2, z1 + tam * 0.15)
    alvo_long = pt(xs[-1], comp, z1 * 0.45)
    alvo_trans = pt(larg, ys[-1], z1 * 0.45)
    topo, baixo = area.y0 - 6, area.y1 + 16
    itens = [
        (f"Protetor de canto Polionda ({emb.protetores}x)", area.x1 - 150, topo, alvo_prot),
        (f"Cantoneira Polionda ({emb.cantoneiras}x)", area.x0 - 10, topo + 22, alvo_cant),
        (f"Fita para arqueamento longitudinal - {_mm(round(contas.fita_longitudinal))}mm "
         f"({emb.longitudinais}x)", area.x0 - 40, baixo, alvo_long),
        (f"Fita para arqueamento transversal - {_mm(round(contas.fita_transversal))}mm "
         f"({emb.transversais}x)", area.x1 - 150, baixo + 22, alvo_trans),
    ]
    for texto, x, y, alvo in itens:
        _texto(pg, x, y, texto, 9.5, ITALICO)
        fim = x + pymupdf.get_text_length(texto, fontname=ITALICO, fontsize=9.5)
        # a linha sai da borda do texto (em cima ou embaixo) mais perto da peça, nunca por
        # cima das letras
        de = pymupdf.Point(min(max(alvo.x, x + 10), fim - 10), y - 12 if alvo.y < y else y + 3)
        pg.draw_line(de, alvo, color=PRETO, width=0.4)
        _seta(pg, (alvo.x, alvo.y), (de.x, de.y), 6)


# ---------------------------------------------------------------- folha
def gerar_pdf(proposta: PropostaCompleta, destino: Path, carimbo: Carimbo | None = None,
              logo: Path | None = None, embalagem: Embalagem | None = None) -> Path:
    cb = carimbo or Carimbo()
    quando = (cb.data or date.today()).strftime("%d/%m/%y")
    doc = pymupdf.open()
    pg = doc.new_page(width=A3.width, height=A3.height)
    moldura = pymupdf.Rect(57, 14, A3.width - 14, A3.height - 14)
    pg.draw_rect(moldura, color=PRETO, width=1.2)

    # vista de cima (alto à esquerda) e lateral ao lado
    area_cima = pymupdf.Rect(moldura.x0 + 50, moldura.y0 + 20, moldura.x0 + 500,
                             moldura.y0 + 470)
    esc = _vista_de_cima(pg, proposta, area_cima)
    n_cotas = max(len([p for p in proposta.pecas if p.tipo == "cima"]) - 1, 1)
    topo = area_cima.y0 + 16 * n_cotas + 10
    x_lateral = area_cima.x0 + 85 + proposta.largura * esc + 60
    _vista_lateral(pg, proposta, x_lateral, topo, esc)

    # isométrica com as setas das peças (embaixo à esquerda)
    area_iso = pymupdf.Rect(moldura.x0 + 60, moldura.y0 + 505, moldura.x0 + 420,
                            moldura.y1 - 25)
    pontos = _isometrica(pg, proposta, area_iso)
    # textos das peças: o último acaba acima do carimbo (lista maior começa mais alto)
    passo, topo_carimbo = 42, moldura.y1 - 170
    y_textos = min(area_iso.y0 + 20, topo_carimbo - 14 - passo * (len(proposta.lista) - 1))
    _setas_das_pecas(pg, proposta, pontos, area_iso.x1 + 70, y_textos, passo)

    # palete fechado (alto à direita) e o texto da embalagem embaixo dele
    _vista_embalada(pg, proposta, embalagem or PADRAO,
                    # começa abaixo do canto da tabela de revisões (servicos/revisao.CANTO)
                    pymupdf.Rect(moldura.x0 + 760, moldura.y0 + 128, moldura.x1 - 70,
                                 moldura.y0 + 300))
    _embalagem(pg, proposta, moldura.x0 + 700, moldura.y0 + 366)
    _revisoes(pg, cb, quando, moldura.x1, moldura.y0)
    _carimbo(pg, proposta, cb, quando,
             pymupdf.Rect(moldura.x1 - 470, moldura.y1 - 170, moldura.x1, moldura.y1), logo)

    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    doc.save(destino)
    doc.close()
    return destino
