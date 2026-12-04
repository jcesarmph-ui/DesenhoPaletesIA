"""Janela "Conferir revisões": a tabela de revisões lida do desenho antigo, para corrigir.

Nos desenhos feitos no ZWCAD a tabela de revisões é traço, não texto: o programa lê por OCR e
às vezes junta palavras ("empilhadeiradocliente") ou erra uma letra. Antes de gerar a próxima
revisão, a pessoa confere aqui e corrige o que for preciso — o que sair daqui vai para o PDF.
"""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from desenho_paletes.servicos.revisao import Revisao

COLUNAS = (("letra", "Rev.", 1), ("descricao", "Descrição", 8), ("data", "Data", 2),
           ("desenhista", "Des.", 2), ("aprovador", "Aprov.", 2))


class JanelaRevisoes(QDialog):
    def __init__(self, parent=None, revisoes: list[Revisao] | None = None):
        super().__init__(parent)
        self.setWindowTitle("Conferir revisões lidas do desenho")
        self.setMinimumWidth(900)
        self.revisoes = [replace(r) for r in (revisoes or [])]  # cópia: Voltar não muda nada
        lay = QVBoxLayout(self)
        dica = QLabel("O programa leu esta tabela da imagem do desenho. Confira e corrija o que "
                      "estiver errado (palavras juntas, letras trocadas): é assim que ela vai "
                      "aparecer no desenho novo.")
        dica.setObjectName("dica")
        dica.setWordWrap(True)
        lay.addWidget(dica)

        grade = QGridLayout()
        grade.setHorizontalSpacing(6)
        for col, (_, titulo, peso) in enumerate(COLUNAS):
            r = QLabel(titulo.upper())
            r.setObjectName("rotulo")
            grade.addWidget(r, 0, col)
            grade.setColumnStretch(col, peso)
        self.campos: list[dict[str, QLineEdit]] = []
        for i, rev in enumerate(self.revisoes, start=1):
            linha = {}
            for col, (chave, titulo, _) in enumerate(COLUNAS):
                c = QLineEdit(getattr(rev, chave))
                c.setPlaceholderText(titulo)
                grade.addWidget(c, i, col)
                linha[chave] = c
            self.campos.append(linha)
        if not self.revisoes:
            grade.addWidget(QLabel("Nenhuma revisão lida neste desenho."), 1, 0, 1, len(COLUNAS))
        lay.addLayout(grade)

        botoes = QHBoxLayout()
        botoes.addStretch(1)
        voltar = QPushButton("Voltar")
        voltar.clicked.connect(self.reject)
        usar = QPushButton("Usar estas revisões")
        usar.setObjectName("principal")
        usar.clicked.connect(self.usar)
        for b in (voltar, usar):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            botoes.addWidget(b)
        lay.addLayout(botoes)

    def usar(self) -> None:
        for rev, linha in zip(self.revisoes, self.campos, strict=True):
            for chave, c in linha.items():
                setattr(rev, chave, " ".join(c.text().split()))  # sem espaços sobrando
        self.accept()
