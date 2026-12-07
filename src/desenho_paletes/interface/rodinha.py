"""Rodinha girando: mostra que a IA está pensando (pedido do usuário, 2026-12-07)."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget


class Rodinha(QWidget):
    """Um arco que gira enquanto ``girar()`` estiver ligado; ``parar()`` some com ela."""

    def __init__(self, cor: str = "#5fb4ff", tamanho: int = 22, parent=None) -> None:
        super().__init__(parent)
        self.cor = QColor(cor)
        self._angulo = 0
        self.setFixedSize(tamanho, tamanho)
        self._relogio = QTimer(self)
        self._relogio.setInterval(30)
        self._relogio.timeout.connect(self._passo)
        self.hide()

    def girar(self) -> None:
        self.show()
        self._relogio.start()

    def parar(self) -> None:
        self._relogio.stop()
        self.hide()

    def girando(self) -> bool:
        return self._relogio.isActive()

    def _passo(self) -> None:
        self._angulo = (self._angulo + 12) % 360
        self.update()

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        caneta = QPen(self.cor, 3)
        caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(caneta)
        r = QRectF(3, 3, self.width() - 6, self.height() - 6)
        p.drawArc(r, -self._angulo * 16, 270 * 16)  # 3/4 de volta, girando
