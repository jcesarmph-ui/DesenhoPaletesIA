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
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pymupdf

from desenho_paletes.leitura.cargas_fechadas import LARGURA_LETRA, PERTO_TEXTO, SETA_MIN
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
    cliente: str = ""  # código do cliente: sai "63-014 (BLK000060)"; vazio: só "99-811"
    # aumento da letra de Aprov., Des., Data e Peso (pedido de 2026-12-11: de 25% a 50%)
    aumento_letra: float = 1.4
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


TAM_COTA = 12.0  # número da cota grande, como nos desenhos reais
PASSO_COTA = 21.0  # distância entre duas linhas de cota paralelas


def topo_da_vista(area: pymupdf.Rect, pr: PropostaCompleta) -> float:
    """Onde começa o palete na vista de cima (abaixo das cotas da horizontal)."""
    n_cima = len([p for p in pr.pecas if p.tipo == "cima"])
    return area.y0 + PASSO_COTA * max(n_cima - 1, 1) + 12


def _cota_h(pg, x0, x1, y_ref, y_linha, valor):
    for x in (x0, x1):
        pg.draw_line((x, y_ref - 2), (x, y_linha - 3), color=PRETO, width=0.3)
    pg.draw_line((x0, y_linha), (x1, y_linha), color=PRETO, width=0.3)
    _seta(pg, (x0, y_linha), (x1, y_linha))
    _seta(pg, (x1, y_linha), (x0, y_linha))
    _texto(pg, (x0 + x1) / 2, y_linha - 2.5, _mm(valor), TAM_COTA, alinhar="centro")


def _cota_v(pg, y0, y1, x_ref, x_linha, valor):
    for y in (y0, y1):
        pg.draw_line((x_ref - 2, y), (x_linha - 3, y), color=PRETO, width=0.3)
    pg.draw_line((x_linha, y0), (x_linha, y1), color=PRETO, width=0.3)
    _seta(pg, (x_linha, y0), (x_linha, y1))
    _seta(pg, (x_linha, y1), (x_linha, y0))
    _texto(pg, x_linha - 2.5, (y0 + y1) / 2, _mm(valor), TAM_COTA, alinhar="centro",
          girar=90)


def _hachura(pg, r: pymupdf.Rect, passo=3.0):
    """Linhas a 45° dentro do retângulo (como a ANSI31 do ZWCAD)."""
    # retas x + y = k (de baixo-esquerda para cima-direita), recortadas no retângulo
    k = r.x0 + r.y0 + passo
    while k < r.x1 + r.y1:
        xa, xb = max(r.x0, k - r.y1), min(r.x1, k - r.y0)
        if xb > xa:
            pg.draw_line((xa, k - xa), (xb, k - xb), color=PRETO, width=0.25)
        k += passo


def _hachura_poligono(pg, pontos, passo=3.0):
    """A mesma hachura da vista de cima (retas a 45° na folha, a cada ``passo``), recortada
    num polígono convexo — a face de cima do reforço no 3D."""
    lados = list(zip(pontos, pontos[1:] + pontos[:1], strict=False))
    somas = [p.x + p.y for p in pontos]
    k = min(somas) + passo / 2
    while k < max(somas):
        cortes = []
        for p, q in lados:  # onde a reta x + y = k cruza cada lado
            sp, sq = p.x + p.y, q.x + q.y
            if (sp - k) * (sq - k) <= 0 and sp != sq:
                t = (k - sp) / (sq - sp)
                cortes.append(p + (q - p) * t)
        if len(cortes) >= 2:
            cortes.sort(key=lambda c: c.x)
            pg.draw_line(cortes[0], cortes[-1], color=PRETO, width=0.25)
        k += passo


# ---------------------------------------------------------------- vistas
def _vista_de_cima(pg, pr: PropostaCompleta, area: pymupdf.Rect) -> float:
    cima = sorted((p for p in pr.pecas if p.tipo == "cima"), key=lambda p: p.x)
    baixo = sorted((p for p in pr.pecas if p.tipo == "baixo"), key=lambda p: p.y)
    reforcos = [p for p in pr.pecas if p.tipo == "reforco"]
    topo = topo_da_vista(area, pr)
    # à esquerda, uma coluna de cotas por madeira de baixo (+ a do comprimento)
    margem = 12 + PASSO_COTA * max(len(baixo), 2)
    esc = min((area.width - margem - 5) / pr.largura, (area.y1 - topo) / pr.comprimento)
    x0 = area.x0 + margem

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
        _cota_h(pg, x0, x0 + (p.x + MADEIRA) * esc, topo, area.y0 + 12 + PASSO_COTA * i,
                p.x + MADEIRA)
    # vertical, como nos reais (350 | 804 | 1542 | 2242): da ponta até a 1ª madeira de baixo
    # (corrente) e, do começo da 1ª, até o FIM de cada uma das outras (como as horizontais:
    # começa no começo de uma e termina no fim da outra — usuário, 2026-12-07); por fora, o total
    base = topo + pr.comprimento * esc
    coluna = 1
    if baixo:
        primeira = baixo[0].y
        _cota_v(pg, topo, topo + primeira * esc, x0, x0 - PASSO_COTA, primeira)
        for k, p in enumerate(baixo[1:]):
            coluna = k + 1
            fim = p.y + MADEIRA
            _cota_v(pg, topo + primeira * esc, topo + fim * esc, x0,
                    x0 - PASSO_COTA * coluna, fim - primeira)
    _cota_v(pg, topo, base, x0, x0 - PASSO_COTA * (coluna + 1), pr.comprimento)
    return esc


CAVA_PROFUNDIDADE, CAVA_LARGURA = 10.0, 30.0  # corte da madeira (Cálculo de Paletes)


def _vista_lateral(pg, pr: PropostaCompleta, x: float, topo: float, esc: float):
    """Madeira de cima vista de lado, com as de baixo (65×65) encostadas por baixo."""
    m = MADEIRA * esc
    pg.draw_rect(pymupdf.Rect(x, topo, x + m, topo + pr.comprimento * esc), color=PRETO,
                 width=0.6)
    fundo, prof, larg = x + 2 * m, CAVA_PROFUNDIDADE * esc, CAVA_LARGURA * esc
    for p in (q for q in pr.pecas if q.tipo == "baixo"):
        # ponta da madeira de baixo (65×65) com a cava (10×30) no meio da face do chão,
        # como nos desenhos reais
        y = topo + p.y * esc
        meio = y + m / 2
        pg.draw_polyline([(x + m, y), (fundo, y), (fundo, meio - larg / 2),
                          (fundo - prof, meio - larg / 2), (fundo - prof, meio + larg / 2),
                          (fundo, meio + larg / 2), (fundo, y + m), (x + m, y + m),
                          (x + m, y)], color=PRETO, width=0.6)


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
        faces = _faces(c, pt)
        for f in faces:
            pg.draw_polyline(f + [f[0]], color=PRETO, fill=BRANCO, width=0.5)
        if c.tipo == "reforco":  # hachura na face de cima, igual à da vista de cima
            _hachura_poligono(pg, faces[0])
    return _pontos_das_setas(caixas, vaos, reforcos, pt)


def _faces(c: _Caixa, pt) -> list[list]:
    """As 3 faces à vista de uma peça na isométrica (cima, frente, lado), com a cava na
    ponta das madeiras."""
    faces = [
        [pt(c.x0, c.y0, c.z1), pt(c.x1, c.y0, c.z1), pt(c.x1, c.y1, c.z1),
         pt(c.x0, c.y1, c.z1)],  # cima
        [pt(c.x0, c.y1, c.z0), pt(c.x1, c.y1, c.z0), pt(c.x1, c.y1, c.z1),
         pt(c.x0, c.y1, c.z1)],  # frente (y maior)
        [pt(c.x1, c.y0, c.z0), pt(c.x1, c.y1, c.z0), pt(c.x1, c.y1, c.z1),
         pt(c.x1, c.y0, c.z1)],  # lado (x maior)
    ]
    # ponta da madeira com a cava (10×30 no meio da face de baixo), como nos reais
    meia, prof = CAVA_LARGURA / 2, CAVA_PROFUNDIDADE
    if c.tipo == "cima":  # ponta = face da frente
        m = (c.x0 + c.x1) / 2
        faces[1] = [pt(c.x0, c.y1, c.z0), pt(m - meia, c.y1, c.z0),
                    pt(m - meia, c.y1, c.z0 + prof), pt(m + meia, c.y1, c.z0 + prof),
                    pt(m + meia, c.y1, c.z0), pt(c.x1, c.y1, c.z0), pt(c.x1, c.y1, c.z1),
                    pt(c.x0, c.y1, c.z1)]
    elif c.tipo == "baixo":  # ponta = face do lado
        m = (c.y0 + c.y1) / 2
        faces[2] = [pt(c.x1, c.y0, c.z0), pt(c.x1, m - meia, c.z0),
                    pt(c.x1, m - meia, c.z0 + prof), pt(c.x1, m + meia, c.z0 + prof),
                    pt(c.x1, m + meia, c.z0), pt(c.x1, c.y1, c.z0), pt(c.x1, c.y1, c.z1),
                    pt(c.x1, c.y0, c.z1)]
    return faces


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
        _texto(pg, x, y + i * 21, linha, 12, ITALICO)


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
        """Caixa do carimbo; o valor fica centrado na horizontal e na vertical (pedido de
        2026-12-11) e diminui sozinho se não couber."""
        pg.draw_rect(pymupdf.Rect(x0, y0, x1, y1), color=PRETO, width=0.6)
        _texto(pg, x0 + 2, y0 + 8, titulo, 6.5)
        if valor:
            while tam > 6 and pymupdf.get_text_length(valor, fontname=FONTE,
                                                      fontsize=tam) > (x1 - x0) - 6:
                tam -= 0.5
            _texto(pg, (x0 + x1) / 2, (y0 + y1) / 2 + tam * 0.35 + 2, valor, tam,
                   alinhar="centro")

    g = 10 * cb.aumento_letra
    produto = f"{cb.produto} ({cb.cliente})" if cb.cliente and cb.produto else cb.produto

    y = [r.y0 + i * h for i in range(6)]
    caixa(r.x0, y[0], col[2], y[1], "Material:", cb.material)
    caixa(col[2], y[0], col[3], y[1], "Tolerancia geral: ±30", "")
    _texto(pg, col[2] + 2, y[1] - 4, "Tolerancia angular: -", 6.5)
    caixa(col[3], y[0], r.x1, y[1], "", "A3", 14)
    caixa(r.x0, y[1], col[0], y[2], "Aprov.:", cb.aprovador, g)
    caixa(r.x0, y[2], col[0], y[3], "Des.:", cb.desenhista, g)
    caixa(col[0], y[1], col[1], y[3], "Escala:", "S/esc.", 11)
    caixa(col[1], y[1], r.x1, y[3], "")
    if logo and Path(logo).exists():
        pg.insert_image(pymupdf.Rect(col[1] + 40, y[1] + 6, r.x1 - 40, y[3] - 6),
                        filename=str(logo), keep_proportion=True)
    caixa(r.x0, y[3], col[0], y[4], "Data:", quando, g)
    esp, larg, comp = pr.pedido.esp, pr.pedido.larg, pr.pedido.comp
    denom = pymupdf.Rect(col[0], y[3], col[2] + 40, y[4])
    caixa(*denom, "Denom.  Prod.:")
    _texto(pg, denom.x0 + denom.width / 2, y[3] + h / 2 - 1, "Palete de madeira para chapa", 9,
           alinhar="centro")
    _texto(pg, denom.x0 + denom.width / 2, y[3] + h / 2 + 10,
           f"{_br(esp)} x {_mm(larg)} x {_mm(comp)}", 9, alinhar="centro")
    caixa(col[2] + 40, y[3], r.x1, y[4], "N/No.", cb.numero, 17)
    caixa(r.x0, y[4], col[0], y[5], "")
    _diedro(pg, pymupdf.Rect(r.x0, y[4], col[0], y[5]))
    caixa(col[0], y[4], r.x1 - 60, y[5], "No Produto:", produto, 10)
    caixa(r.x1 - 60, y[4], r.x1, y[5], "Peso calc. (kg)", _mm(round(pr.peso_palete_kg)), g)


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
_MEDIDA_FITA = re.compile(r"\d{3,5}(\s*mm)")


def texto_da_carga(texto: str, tipo: str, contas: Contas) -> str:
    """Texto do exemplo com o comprimento das fitas trocado pelo da conta (o resto — as
    quantidades, as quebras de linha, o traço do lado da seta — fica como o desenhista fez)."""
    if tipo == "transversal":
        return _MEDIDA_FITA.sub(lambda m: f"{round(contas.fita_transversal)}{m.group(1)}", texto,
                                count=1)
    if tipo == "longitudinal":
        return _MEDIDA_FITA.sub(lambda m: f"{round(contas.fita_longitudinal)}{m.group(1)}",
                                texto, count=1)
    return texto


def _ponta_da_seta(linhas: list, t: dict) -> tuple[float, float] | None:
    """Onde a seta do texto termina no desenho do ZWCAD: a ponta de traço mais perto do
    fim da 1ª linha (texto "… -") ou do começo (texto "-…")."""
    primeira = t["texto"].split("\n")[0].rstrip()
    if primeira.endswith("-"):
        alvo = (t["x"] + LARGURA_LETRA * t["altura"] * len(primeira), t["y"] - t["altura"] / 2)
    elif t["texto"].startswith("-"):
        alvo = (t["x"], t["y"] - t["altura"] / 2)
    else:
        return None
    pontas = [(x, y) for a, b, c, d in linhas if math.hypot(c - a, d - b) >= SETA_MIN
              for x, y in ((a, b), (c, d))]
    perto = min(pontas, key=lambda q: math.hypot(q[0] - alvo[0], q[1] - alvo[1]), default=None)
    if perto is None or math.hypot(perto[0] - alvo[0], perto[1] - alvo[1]) > PERTO_TEXTO:
        return None
    return perto


def _vista_embalada(pg, pr: PropostaCompleta, carga: dict, area: pymupdf.Rect,
                    limite: pymupdf.Rect, tam: float = 9.0):
    """Palete fechado: o desenho de um exemplo de carga fechada do arquivo de regras do ZWCAD
    (o que mais se encaixa — servicos/embalagem.py), copiado traço a traço, com os textos no
    mesmo lugar (letra legível, sem escala) e o comprimento das fitas da conta."""
    contas = calcular_embalagem(pr)
    # o tamanho vem dos traços (as setas já chegam até onde ficam os textos)
    xs = [v for a, _, c, _ in carga["linhas"] for v in (a, c)]
    ys = [v for _, b, _, d in carga["linhas"] for v in (b, d)]
    esc = min(area.width / (max(xs) - min(xs)), area.height / (max(ys) - min(ys)))
    ox = area.x0 + (area.width - (max(xs) - min(xs)) * esc) / 2
    oy = area.y0 + (area.height - (max(ys) - min(ys)) * esc) / 2

    def pt(x, y):  # DXF (y para cima) → folha (y para baixo)
        return pymupdf.Point(ox + (x - min(xs)) * esc, oy + (max(ys) - y) * esc)

    forma = pg.new_shape()
    for a, b, c, d in carga["linhas"]:
        forma.draw_line(pt(a, b), pt(c, d))
    forma.finish(color=PRETO, width=0.35)
    forma.commit()
    for t in carga["textos"]:
        linhas = texto_da_carga(t["texto"], t["tipo"], contas).split("\n")
        larg = max(pymupdf.get_text_length(lin, fontname=ITALICO, fontsize=tam) for lin in linhas)
        alto = len(linhas) * tam * 1.25
        col, lin = (t["anexo"] - 1) % 3, (t["anexo"] - 1) // 3
        p = pt(t["x"], t["y"])
        x0 = p.x - larg * col / 2  # ponto do texto: esquerda, centro ou direita
        y0 = p.y - alto * lin / 2  # em cima, no meio ou embaixo
        # a letra do PDF não tem a largura da do ZWCAD: o texto encosta na ponta da sua seta
        ponta = _ponta_da_seta(carga["linhas"], t)
        if ponta is not None:
            q = pt(*ponta)
            y0 = q.y - tam * 0.6
            if linhas[0].rstrip().endswith("-"):  # a seta sai do fim da 1ª linha
                x0 = q.x - pymupdf.get_text_length(linhas[0].rstrip(), fontname=ITALICO,
                                                   fontsize=tam) - 1
            else:  # a seta sai do começo ("-Cantoneira…")
                x0 = q.x + 1
        x0 = min(max(x0, limite.x0), limite.x1 - larg)  # nunca para fora da folha
        y0 = min(max(y0, limite.y0), limite.y1 - alto)
        for k, linha in enumerate(linhas):
            _texto(pg, x0, y0 + tam * (0.9 + 1.25 * k), linha, tam, ITALICO)


def _escolher_centros(centros: list[float], n: int) -> list[float]:
    """n posições de fita entre as madeiras disponíveis, espalhadas por igual (a fita sempre
    fica no centro de uma madeira, onde está a cava)."""
    if not centros or n < 1:
        return []
    n = min(n, len(centros))
    if n == 1:
        return [centros[len(centros) // 2]]
    return [centros[round(i * (len(centros) - 1) / (n - 1))] for i in range(n)]


def _vista_embalada_gerada(pg, pr: PropostaCompleta, emb, area: pymupdf.Rect,
                           limite: pymupdf.Rect, tam: float = 9.0):
    """Palete fechado desenhado a partir da PROPOSTA (as mesmas madeiras do palete), quando
    nenhum exemplo do ZWCAD tem essas madeiras (usuário, 2026-12-07: "se não tiver, é só
    gerar, mas que fique com as quantidades de madeiras corretas; a escala não importa").

    Isométrica igual à das peças: o palete, a carga em cima (dividida por pilha), as fitas
    (transversais no lado menor, descendo até o chão; longitudinais no maior, até o palete),
    cantoneiras onde a fita dobra na quina de cima e os protetores nos 4 cantos de cima.
    """
    contas = calcular_embalagem(pr)
    caixas = _caixas(pr)
    # tamanho real do palete desenhado (x = lado menor, y = lado maior)
    L, C = max(c.x1 for c in caixas), max(c.y1 for c in caixas)
    base = 2 * MADEIRA
    # altura da carga exagerada quando é baixa (só visualização: senão vira uma folha)
    h = max(contas.altura_pilha, 0.15 * min(L, C))
    Z = base + h
    # largura da fita (exagerada para aparecer, mas cabendo na cava de 30 mm)
    w = min(0.02 * max(L, C), CAVA_LARGURA - 4)
    b = min(0.06 * min(L, C), 24.0)  # lado do protetor (não passa da fita da madeira da ponta)
    t = max(0.015 * min(L, C), 4.0)  # espessura da chapa do protetor (exagerada)

    # Protetor de canto = cantoneira em "L" que abraça a quina de cima: uma aba em cima da
    # carga e uma aba descendo em cada face de fora. Só as abas que aparecem são desenhadas
    # (a câmera vê as faces x = L e y = C); do fundo para a frente (usuário, 2026-12-11:
    # antes eram cubos iguais soltos nos cantos, uma ilusão de ótica errada).
    def aba(x0, y0, z0, x1, y1, z1):
        return _Caixa(x0, y0, z0, x1, y1, z1, "protetor")

    protetores = [
        aba(0, 0, Z, b, b, Z + t),  # canto de trás: só aparece a aba de cima
        aba(L - b, 0, Z, L, b, Z + t), aba(L, 0, Z - b, L + t, b, Z + t),
        aba(0, C - b, Z, b, C, Z + t), aba(0, C, Z - b, b + t, C + t, Z + t),
        aba(L - b, C - b, Z, L, C, Z + t), aba(L, C - b, Z - b, L + t, C + t, Z + t),
        aba(L - b, C, Z - b, L, C + t, Z + t),
    ]

    def proj(x, y, z):
        return (x - y) * COS30, (x + y) * SEN30 - z

    cantos = [proj(x, y, z) for c in caixas + protetores for x in (c.x0, c.x1)
              for y in (c.y0, c.y1) for z in (c.z0, c.z1)]
    xs, ys = [u for u, _ in cantos], [v for _, v in cantos]
    dentro = pymupdf.Rect(area.x0 + 10, area.y0 + 40, area.x1 - 10, area.y1 - 40)
    esc = min(dentro.width / (max(xs) - min(xs)), dentro.height / (max(ys) - min(ys)))
    ox = dentro.x0 + (dentro.width - (max(xs) - min(xs)) * esc) / 2 - min(xs) * esc
    oy = dentro.y0 + (dentro.height - (max(ys) - min(ys)) * esc) / 2 - min(ys) * esc

    def pt(x, y, z):
        u, v = proj(x, y, z)
        return pymupdf.Point(ox + u * esc, oy + v * esc)

    def poligono(pontos, largura=0.5):
        pg.draw_polyline(pontos + [pontos[0]], color=PRETO, fill=BRANCO, width=largura)

    # palete (as mesmas peças da isométrica) e a carga em cima
    for c in caixas:
        for f in _faces(c, pt):
            poligono(f)
    for f in _faces(_Caixa(0, 0, base, L, C, Z, "carga"), pt):
        poligono(f, 0.6)
    nx, ny = pr.grade  # divisas entre as pilhas na face de cima
    for i in range(1, nx):
        pg.draw_line(pt(L * i / nx, 0, Z), pt(L * i / nx, C, Z), color=PRETO, width=0.3)
    for j in range(1, ny):
        pg.draw_line(pt(0, C * j / ny, Z), pt(L, C * j / ny, Z), color=PRETO, width=0.3)

    # fitas: a transversal abraça o lado menor e desce até o chão (a conta soma o palete);
    # a longitudinal corre no lado maior e desce só até o palete
    alvos = {}
    a = 2.2 * w  # cantoneira: um pedaço maior que a fita, dobrado na quina
    m = w * 0.4  # quanto a cantoneira passa da fita de cada lado

    def fita_em_x(yc, z_fim, tipo):  # corre ao longo de x, na posição y = yc
        y0, y1 = yc - w / 2, yc + w / 2
        poligono([pt(0, y0, Z), pt(L, y0, Z), pt(L, y1, Z), pt(0, y1, Z)], 0.4)
        poligono([pt(L, y0, Z), pt(L, y1, Z), pt(L, y1, z_fim), pt(L, y0, z_fim)], 0.4)
        for borda in (0.0, L - a):  # cantoneiras nas duas quinas de cima
            poligono([pt(borda, y0 - m, Z), pt(borda + a, y0 - m, Z),
                      pt(borda + a, y1 + m, Z), pt(borda, y1 + m, Z)], 0.4)
        poligono([pt(L, y0 - m, Z), pt(L, y1 + m, Z), pt(L, y1 + m, Z - a),
                  pt(L, y0 - m, Z - a)], 0.4)
        alvos.setdefault(tipo, pt(L, yc, (Z + z_fim) / 2))
        alvos.setdefault("cantoneira", pt(L, yc, Z - a / 2))

    def fita_em_y(xc, z_fim, tipo):  # corre ao longo de y, na posição x = xc
        x0, x1 = xc - w / 2, xc + w / 2
        poligono([pt(x0, 0, Z), pt(x1, 0, Z), pt(x1, C, Z), pt(x0, C, Z)], 0.4)
        poligono([pt(x0, C, Z), pt(x1, C, Z), pt(x1, C, z_fim), pt(x0, C, z_fim)], 0.4)
        for borda in (0.0, C - a):
            poligono([pt(x0 - m, borda, Z), pt(x1 + m, borda, Z),
                      pt(x1 + m, borda + a, Z), pt(x0 - m, borda + a, Z)], 0.4)
        poligono([pt(x0 - m, C, Z), pt(x1 + m, C, Z), pt(x1 + m, C, Z - a),
                  pt(x0 - m, C, Z - a)], 0.4)
        alvos.setdefault(tipo, pt(xc, C, (Z + z_fim) / 2))
        alvos.setdefault("cantoneira_esq", pt(xc, C, Z - a / 2))

    # A fita passa pela CAVA da madeira (a cava existe para isso — usuário, 2026-12-11): fica
    # centrada numa madeira e desce até a abertura. A transversal corre no lado menor e desce
    # na face de lado (x = L), centrada numa madeira de baixo, até a cava dela no chão; a
    # longitudinal desce na face da frente (y = C), centrada numa madeira de cima, até a
    # cava dela.
    cava = CAVA_PROFUNDIDADE
    centros_y = sorted((c.y0 + c.y1) / 2 for c in caixas if c.tipo == "baixo")
    centros_x = sorted((c.x0 + c.x1) / 2 for c in caixas if c.tipo == "cima")
    for yc in _escolher_centros(centros_y, emb.transversais):
        fita_em_x(yc, cava, "transversal")
    for xc in _escolher_centros(centros_x, emb.longitudinais):
        fita_em_y(xc, MADEIRA + cava, "longitudinal")
    for c in protetores:  # os de trás primeiro (os da frente cobrem)
        for f in _faces(c, pt):
            poligono(f, 0.5)
    # cada texto aponta para uma peça do seu lado (as setas não cruzam o desenho)
    alvos["protetor"] = pt(L + t, b / 2, Z - b / 2)  # protetor do canto da direita
    alvos["cantoneira"] = alvos.get("cantoneira_esq", alvos.get("cantoneira"))

    # textos com seta, como nos exemplos do ZWCAD: dois em cima, dois embaixo
    textos = [
        ("cantoneira", f"Cantoneira Polionda ({emb.cantoneiras}x)", "cima", "esq"),
        ("protetor", f"Protetor de canto Polionda ({emb.protetores}x)", "cima", "dir"),
        ("longitudinal", "Fita para arqueamento longitudinal - "
                         f"{round(contas.fita_longitudinal)}mm ({emb.longitudinais}x)",
         "baixo", "esq"),
        ("transversal", "Fita para arqueamento transversal - "
                        f"{round(contas.fita_transversal)}mm ({emb.transversais}x)",
         "baixo", "dir"),
    ]
    for tipo, texto, onde, lado in textos:
        larg = pymupdf.get_text_length(texto, fontname=ITALICO, fontsize=tam)
        y = area.y0 + 14 if onde == "cima" else area.y1 - 6
        if tipo == "longitudinal":
            y -= 14  # mais alto que a transversal: as setas não se cruzam
        x = max(limite.x0, area.x0) if lado == "esq" else min(limite.x1, area.x1) - larg
        _texto(pg, x, y, texto, tam, ITALICO)
        ponta = pymupdf.Point(x + larg / 2, y + (4 if onde == "cima" else -tam - 2))
        alvo = alvos.get(tipo)
        if alvo is not None:
            pg.draw_line(ponta, alvo, color=PRETO, width=0.35)
            _seta(pg, alvo, ponta, 4.0)


# ---------------------------------------------------------------- folha
def gerar_pdf(proposta: PropostaCompleta, destino: Path, carimbo: Carimbo | None = None,
              logo: Path | None = None, carga: dict | None = None,
              embalagem=None) -> Path:
    """``carga``: o exemplo de carga fechada a copiar (servicos/embalagem.sugerir, já com as
    mesmas madeiras do palete). Sem ele, com ``embalagem`` (quantidades), o palete fechado é
    desenhado a partir da proposta; sem os dois, a folha sai sem a vista do palete fechado."""
    cb = carimbo or Carimbo()
    quando = (cb.data or date.today()).strftime("%d/%m/%y")
    doc = pymupdf.open()
    pg = doc.new_page(width=A3.width, height=A3.height)
    moldura = pymupdf.Rect(57, 14, A3.width - 14, A3.height - 14)
    pg.draw_rect(moldura, color=PRETO, width=1.2)

    # vista de cima (alto à esquerda) e lateral ao lado
    # folha cheia, sem sobras (pedido do usuário): vistas grandes e cada bloco no seu canto
    area_cima = pymupdf.Rect(moldura.x0 + 30, moldura.y0 + 18, moldura.x0 + 470,
                             moldura.y0 + 515)
    esc = _vista_de_cima(pg, proposta, area_cima)
    topo = topo_da_vista(area_cima, proposta)
    n_baixo = len([p for p in proposta.pecas if p.tipo == "baixo"])
    margem = 12 + PASSO_COTA * max(n_baixo, 2)
    x_lateral = area_cima.x0 + margem + proposta.largura * esc + 60
    _vista_lateral(pg, proposta, x_lateral, topo, esc)

    # isométrica com as setas das peças (embaixo à esquerda)
    area_iso = pymupdf.Rect(moldura.x0 + 25, moldura.y0 + 540, moldura.x0 + 545,
                            moldura.y1 - 15)
    pontos = _isometrica(pg, proposta, area_iso)
    # textos das peças: o último acaba acima do carimbo (lista maior começa mais alto)
    passo, topo_carimbo = 34, moldura.y1 - 170
    y_textos = min(area_iso.y0 + 30, topo_carimbo - 12 - passo * (len(proposta.lista) - 1))
    _setas_das_pecas(pg, proposta, pontos, area_iso.x1 + 45, y_textos, passo)

    # palete fechado (alto à direita) e o texto da embalagem embaixo dele
    if carga or embalagem:  # começa abaixo do canto da tabela de revisões (revisao.CANTO)
        # e à direita da vista lateral (os textos não podem cair em cima dela)
        fim_lateral = x_lateral + ALTURA_PALETE * esc + 12
        x_textos = max(moldura.x0 + 470, fim_lateral)
        area = pymupdf.Rect(max(moldura.x0 + 560, x_textos + 60), moldura.y0 + 140,
                            moldura.x1 - 40, moldura.y0 + 445)
        limite = pymupdf.Rect(x_textos, moldura.y0 + 128, moldura.x1 - 6, moldura.y0 + 460)
        if carga:
            _vista_embalada(pg, proposta, carga, area, limite)
        else:
            _vista_embalada_gerada(pg, proposta, embalagem, area, limite)
    _embalagem(pg, proposta, moldura.x1 - 300, moldura.y0 + 480)
    _revisoes(pg, cb, quando, moldura.x1, moldura.y0)
    _carimbo(pg, proposta, cb, quando,
             pymupdf.Rect(moldura.x1 - 470, moldura.y1 - 170, moldura.x1, moldura.y1), logo)

    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    doc.save(destino)
    doc.close()
    return destino
