"""Revisão de palete: corrigir um desenho existente quando a dimensão do item muda.

Pedidos (principalmente IGP) chegam com correções de dimensão; o palete é refeito com as
medidas novas e ganha a **próxima revisão** (A → B → C…), mantendo a tabela de revisões.

- número e revisão vêm do **nome do arquivo** ("50-06-0052 rev C.pdf"; sem "rev" = A);
- a medida antiga da chapa vem do leitor de PDF (Etapa 1);
- a tabela de revisões: nos desenhos do ZWCAD ela é traço, não texto → lida por **OCR local**
  (RapidOCR, ADR 0001); nos desenhos gerados pelo programa ela é texto e é lida direto.
  O OCR pode errar (ex.: "Atualizadoconformepedido"): a tela deixa a pessoa corrigir.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

_ARQUIVO = re.compile(r"(\d{2}-\d{2}-\d{3,4})(?:\s*rev\.?\s*([A-Z]))?", re.IGNORECASE)
_DATA = re.compile(r"^\d{2}[:/.]\d{2}[:/.]\d{2,4}$")
_CABECALHO = {"rev.", "rev", "descrição", "descricao", "data", "des.", "aprov."}
CANTO = (0.68, 0.0, 1.0, 0.15)  # região da tabela de revisões (fração da folha)


@dataclass
class Revisao:
    letra: str
    descricao: str = ""
    data: str = ""
    desenhista: str = ""
    aprovador: str = ""


@dataclass
class DesenhoExistente:
    arquivo: Path
    numero: str
    revisao: str  # letra atual
    item: tuple[float, float, float] | None  # esp, larg, comp (antes da correção)
    pedido_kg: int | None = None
    revisoes: list[Revisao] = field(default_factory=list)

    @property
    def proxima(self) -> str:
        return proxima_letra(self.revisao)


def numero_e_revisao(nome: str) -> tuple[str, str]:
    """'50-06-0052 rev C.pdf' → ('50-06-0052', 'C'); sem 'rev' → revisão 'A'."""
    m = _ARQUIVO.search(nome)
    if not m:
        raise ValueError(f"Não achei o número do desenho (50-XX-NNNN) em '{nome}'.")
    return m.group(1), (m.group(2) or "A").upper()


def proxima_letra(letra: str) -> str:
    if not re.fullmatch(r"[A-Y]", letra):
        raise ValueError(f"Revisão '{letra}' não tem próxima letra.")
    return chr(ord(letra) + 1)


def nome_do_arquivo(numero: str, letra: str) -> str:
    """Como os desenhos são guardados: a emissão (A) sem 'rev'; as outras 'rev B'…"""
    return f"{numero}.pdf" if letra == "A" else f"{numero} rev {letra}.pdf"


def montar_tabela(palavras: list[tuple[float, float, str]], ultima: str) -> list[Revisao]:
    """Palavras da região da tabela (x, y em fração da região; texto) → linhas da tabela.

    Cada linha é achada pelas palavras à direita da coluna de data (data, desenhista,
    aprovador); a descrição de cada palavra vai para a linha mais próxima na altura. Letra que
    o OCR não leu é deduzida pela ordem, terminando na revisão do arquivo.
    """
    # o OCR às vezes junta colunas ("27:08:26| Rodrigo Fernando"): separa, mantendo a ordem
    separadas = [(x + i * 1e-4, y, parte) for x, y, t in palavras
                 for i, parte in enumerate(re.split(r"[\s|]+", t)) if parte]
    uteis = [(x, y, t) for x, y, t in separadas if t.lower() not in _CABECALHO]
    direita = sorted((p for p in uteis if p[0] >= 0.58), key=lambda p: p[1])
    linhas: list[list[tuple[float, float, str]]] = []
    for p in direita:
        if linhas and abs(p[1] - linhas[-1][0][1]) < 0.08:
            linhas[-1].append(p)
        else:
            linhas.append([p])
    if not linhas:
        return []
    centros = [sum(p[1] for p in li) / len(li) for li in linhas]
    revs = []
    for li in linhas:
        li.sort()
        data = next((t.replace(":", "/").replace(".", "/") for _, _, t in li if _DATA.match(t)),
                    "")
        nomes = [t for _, _, t in li if not _DATA.match(t)]
        revs.append(Revisao("", "", data, nomes[0] if nomes else "",
                            nomes[-1] if len(nomes) > 1 else ""))
    descricoes: list[list[tuple[float, float, str]]] = [[] for _ in revs]
    for x, y, t in uteis:
        if x >= 0.58:
            continue
        i = min(range(len(centros)), key=lambda k: abs(centros[k] - y))
        if abs(centros[i] - y) > 0.11:  # longe da tabela (ex.: texto da isométrica embaixo)
            continue
        if re.fullmatch(r"[A-Z]", t) and x < 0.3:
            revs[i].letra = t
        else:
            descricoes[i].append((y, x, t))
    for r, partes in zip(revs, descricoes, strict=True):
        # linha por linha (alturas parecidas = mesma linha), da esquerda para a direita
        r.descricao = " ".join(t for *_, t in sorted((round(y / 0.05), x, t)
                                                      for y, x, t in partes))
    # letras: o OCR às vezes não lê; a última linha é a revisão do arquivo
    for i, r in enumerate(revs):
        esperada = chr(ord(ultima) - (len(revs) - 1 - i))
        if not r.letra and "A" <= esperada <= "Z":
            r.letra = esperada
    return revs


def _palavras_do_canto(pdf: Path, ocr=None) -> list[tuple[float, float, str]]:
    import pymupdf

    with pymupdf.open(pdf) as doc:
        pg = doc[0]
        w, h = pg.rect.width, pg.rect.height
        regiao = pymupdf.Rect(w * CANTO[0], h * CANTO[1], w * CANTO[2], h * CANTO[3])
        texto = [(x0, y0, y1, t) for x0, y0, _, y1, t, *_ in pg.get_text("words", clip=regiao)]
        if texto:  # desenho gerado pelo programa: a tabela é texto
            return [((x - regiao.x0) / regiao.width, ((y0 + y1) / 2 - regiao.y0) / regiao.height,
                     t) for x, y0, y1, t in texto]
        import numpy as np

        pix = pg.get_pixmap(dpi=300, clip=regiao)
        img = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, pix.n)
    if ocr is None:
        from rapidocr_onnxruntime import RapidOCR

        ocr = RapidOCR()
    resultado, _ = ocr(img)
    return [(caixa[0][0] / pix.w, (caixa[0][1] + caixa[2][1]) / 2 / pix.h, t)
            for caixa, t, _ in resultado or []]


def abrir_existente(pdf: Path, ocr=None) -> DesenhoExistente:
    from desenho_paletes.leitura.leitor_pdf import ler_pdf

    pdf = Path(pdf)
    numero, letra = numero_e_revisao(pdf.name)
    lido = ler_pdf(pdf)
    try:
        revisoes = montar_tabela(_palavras_do_canto(pdf, ocr), letra)
    except Exception:  # OCR indisponível: segue sem a tabela antiga (a pessoa completa)
        revisoes = []
    return DesenhoExistente(pdf, numero, letra, lido.item, lido.pedido_kg, revisoes)
