"""Abre o Manual de regras: python -m desenho_paletes.app [pasta de dados]

A pasta de dados (padrão: dados/ na pasta do projeto) guarda o banco, o logo e as fotos.
Fica fora do Git.
"""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from desenho_paletes.dados.repositorio import RepositorioRegras
from desenho_paletes.interface.janela import FiltroRodaDoMouse, JanelaManual


def pasta_de_dados(argv: list[str]) -> Path:
    """Onde ficam banco, rede treinada, logo e desenhos gerados.

    1. a pasta passada no comando; 2. a que o lançador da rede avisa (DESENHO_PALETES_DADOS:
    o programa roda numa cópia no PC, mas os dados são os da REDE, iguais para todos);
    3. ``dados`` ao lado do .exe; 4. ``dados`` do projeto (desenvolvimento).
    """
    import os

    if len(argv) > 1:
        return Path(argv[1])
    if os.environ.get("DESENHO_PALETES_DADOS"):
        return Path(os.environ["DESENHO_PALETES_DADOS"])
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / "dados"
    return Path(__file__).resolve().parents[2] / "dados"


def _garantir_tela_cheia(janela) -> None:
    """Se o Windows não maximizou de verdade, tira e põe de novo."""
    tela = janela.screen().availableGeometry()
    if janela.width() < tela.width() - 20 or janela.height() < tela.height() - 60:
        janela.showNormal()
        janela.setGeometry(tela)
        janela.showMaximized()


def main(argv: list[str]) -> int:
    pasta = pasta_de_dados(argv)
    pasta.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":  # a barra de tarefas não mostra o ícone do Python
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("mg.desenhopaletesia")
    app = QApplication(argv)
    filtro = FiltroRodaDoMouse()
    app.installEventFilter(filtro)
    icone = pasta / "icone_mg.png"
    if icone.exists():
        app.setWindowIcon(QIcon(str(icone)))
    repo = RepositorioRegras(pasta / "regras.db")
    janela = JanelaManual(repo, pasta)
    # sempre em tela cheia. Medido em 2026-12-07: com setWindowState antes de mostrar, a
    # janela dizia "maximizada" mas ficava com 1079×817. Pôr o tamanho da tela antes e
    # conferir depois de abrir resolve.
    janela.setGeometry(app.primaryScreen().availableGeometry())
    janela.showMaximized()
    QTimer.singleShot(300, lambda: _garantir_tela_cheia(janela))
    QTimer.singleShot(500, janela._proposta.aquecer_ia)  # IA pronta antes da 1ª pergunta
    codigo = app.exec()
    repo.fechar()
    return codigo


if __name__ == "__main__":
    sys.exit(main(sys.argv))
