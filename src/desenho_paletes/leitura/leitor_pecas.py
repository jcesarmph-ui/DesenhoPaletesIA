"""Lê a lista "N PEÇAS COM X mm" dos desenhos de palete.

No PDF essa lista é desenhada em linhas (não é texto), então é lida por OCR local e gratuito
(RapidOCR; nada sai do computador, ADR 0001). A lista diz quantas madeiras de cada comprimento
o palete tem: as peças curtas (cerca de 120 a 240 mm) são os **reforços**, que não aparecem na
vista de cima, só na isométrica (regra do usuário, 2026-12-02).

A regra (`interpretar_pecas`) não conhece o OCR: recebe os textos lidos. Assim os testes usam
textos inventados e o adaptador (`ler_pecas`) é a única parte que depende do OCR.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

# "4 PEÇAS COM 1052mm"; o OCR perde a cedilha e às vezes o número do começo
_LINHA = re.compile(r"(?:(\d{1,3})\s*)?PE[CÇ]AS?\s*COM\s*(\d{2,5})", re.IGNORECASE)
ROTACOES = (0, 90, 270)  # o texto sai em pé ou deitado conforme o desenho


@dataclass(frozen=True)
class Peca:
    quantidade: int | None  # None: o OCR não leu o número
    comprimento_mm: int


def _sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()


def interpretar_pecas(textos: list[str]) -> list[Peca]:
    """Junta as linhas "N PEÇAS COM X mm" de uma ou mais leituras do mesmo desenho.

    Se o mesmo comprimento aparece com e sem quantidade, vale a que tem quantidade.
    Ordem: da maior peça para a menor.
    """
    por_comprimento: dict[int, int | None] = {}
    for texto in textos:
        for m in _LINHA.finditer(_sem_acento(texto)):
            qtd = int(m.group(1)) if m.group(1) else None
            comp = int(m.group(2))
            if por_comprimento.get(comp) is None:
                por_comprimento[comp] = qtd
    return [Peca(q, c) for c, q in sorted(por_comprimento.items(), reverse=True)]


def ler_pecas(pdf: Path, ocr=None) -> list[Peca]:
    """Lê o desenho por OCR; tenta outras rotações enquanto faltar quantidade."""
    import numpy as np
    import pymupdf

    if ocr is None:
        from rapidocr_onnxruntime import RapidOCR

        ocr = RapidOCR()
    pagina = pymupdf.open(pdf)[0]
    textos: list[str] = []
    pecas: list[Peca] = []
    for rotacao in ROTACOES:
        pagina.set_rotation(rotacao)
        pix = pagina.get_pixmap(dpi=200)
        img = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3]
        resultado, _ = ocr(img)
        textos += [r[1] for r in (resultado or [])]
        pecas = interpretar_pecas(textos)
        if len(pecas) >= 2 and all(p.quantidade is not None for p in pecas):
            break
    return pecas
