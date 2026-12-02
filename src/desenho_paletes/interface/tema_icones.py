"""Pinta os ícones SVG (guardados pretos) na cor do tema."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

PASTA = Path(__file__).parent / "icones"


def icone(nome: str, cor: str, tamanho: int = 24) -> QIcon:
    svg = (PASTA / f"{nome}.svg").read_text(encoding="utf-8")
    svg = svg.replace("<path ", f'<path fill="{QColor(cor).name()}" ')
    pix = QPixmap(tamanho, tamanho)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    QSvgRenderer(QByteArray(svg.encode("utf-8"))).render(p)
    p.end()
    return QIcon(pix)
