"""Abre o Manual de regras: python -m desenho_paletes.app [pasta de dados]

A pasta de dados (padrão: dados/ na pasta do projeto) guarda o banco, o logo e as fotos.
Fica fora do Git.
"""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from desenho_paletes.dados.repositorio import RepositorioRegras
from desenho_paletes.interface.janela import FiltroRodaDoMouse, JanelaManual


def main(argv: list[str]) -> int:
    pasta = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parents[2] / "dados"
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
    janela.showMaximized()
    codigo = app.exec()
    repo.fechar()
    return codigo


if __name__ == "__main__":
    sys.exit(main(sys.argv))
