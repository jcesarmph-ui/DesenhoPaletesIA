"""Janela "Registrar lição": o palete que deu problema vira regra no manual (e exemplo).

Abre por cima da aba Proposta. O que aconteceu = botões de escolha (um só marcado); a regra
precisa de título e do que aprendemos. Se há proposta na tela, a pessoa pode dizer que ela
(com os ajustes) é a correção: aí a rede aprende com ela. O erro que impede salvar aparece ao
lado do botão SALVAR LIÇÃO, com ✔ verde / ✖ vermelho (regra do usuário).
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from desenho_paletes.servicos.licao import TIPOS, Licao, descrever_palete

DICAS_TIPO = {
    "Quebrou": "O palete não aguentou o peso",
    "Fez barriga": "A chapa ou a madeira cedeu entre os apoios",
    "Reforçado demais": "Gastou madeira além do necessário",
    "Outro problema": "Garfo, corrente, medida, cliente…",
}


class JanelaLicao(QDialog):
    def __init__(self, parent=None, proposta=None, gravar=None):
        super().__init__(parent)
        self.setWindowTitle("Registrar lição")
        self.setMinimumWidth(760)
        self.proposta = proposta
        self._gravar = gravar  # gravar(licao, corrigir) → texto do resultado; erro = exceção
        self.mensagem = ""
        self.licao: Licao | None = None  # preenchida quando a pessoa salva
        lay = QVBoxLayout(self)
        lay.setSpacing(8)

        rotulo = QLabel("O QUE ACONTECEU COM O PALETE")
        rotulo.setObjectName("rotulo")
        lay.addWidget(rotulo)
        linha_tipo = QHBoxLayout()
        self.grupo_tipo = QButtonGroup(self)
        self.botoes_tipo: dict[str, QPushButton] = {}
        for tipo in TIPOS:
            b = QPushButton(tipo)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(DICAS_TIPO[tipo])
            self.grupo_tipo.addButton(b)
            linha_tipo.addWidget(b, 1)
            self.botoes_tipo[tipo] = b
        lay.addLayout(linha_tipo)

        grade = QGridLayout()
        grade.setVerticalSpacing(6)
        self.desenho = QLineEdit()
        self.desenho.setPlaceholderText("ex.: 50-06-0026 (deixe vazio se não tem)")
        self.titulo = QLineEdit()
        self.titulo.setPlaceholderText("ex.: Chapa grossa em palete largo leva reforço")
        self.regra = QPlainTextEdit()
        self.regra.setPlaceholderText("O que fazer daqui para frente. ex.: acima de 1,5 t em "
                                      "palete de 1200, pôr vão inteiro no meio.")
        self.motivo = QPlainTextEdit()
        self.motivo.setPlaceholderText("O que aconteceu e por quê. ex.: o palete 06-026 "
                                       "quebrou ao levantar com a empilhadeira.")
        for w in (self.regra, self.motivo):
            w.setTabChangesFocus(True)
            w.setFixedHeight(90)
        for i, (texto, campo) in enumerate((
            ("Nº do desenho com problema", self.desenho), ("Título da regra", self.titulo),
            ("O que aprendemos", self.regra), ("Por quê", self.motivo),
        )):
            r = QLabel(texto.upper())
            r.setObjectName("rotulo")
            grade.addWidget(r, i, 0, Qt.AlignmentFlag.AlignTop)
            grade.addWidget(campo, i, 1)
        lay.addLayout(grade)

        self.usar_correcao = QCheckBox()
        self.usar_correcao.setCursor(Qt.CursorShape.PointingHandCursor)
        if proposta is not None:
            self.usar_correcao.setText("O palete da tela é a correção: a rede aprende com ele")
            self.usar_correcao.setChecked(bool(proposta.ajustes.texto()))
            resumo = QLabel(f"Palete da tela: {descrever_palete(proposta)}"
                            + (f" — ajustes: {proposta.ajustes.texto()}"
                               if proposta.ajustes.texto() else " — sem ajustes"))
            resumo.setObjectName("dica")
            resumo.setWordWrap(True)
            lay.addWidget(self.usar_correcao)
            lay.addWidget(resumo)
        else:
            self.usar_correcao.hide()
            sem = QLabel("Sem proposta na tela: a lição vira só regra no manual. Para a rede "
                         "aprender, proponha o palete, ajuste até ficar certo e registre.")
            sem.setObjectName("dica")
            sem.setWordWrap(True)
            lay.addWidget(sem)

        rodape = QHBoxLayout()
        self.resultado = QLabel()
        self.resultado.setObjectName("erro")
        self.resultado.setWordWrap(True)
        self.resultado.hide()  # só ocupa lugar quando tem texto
        rodape.addWidget(self.resultado, 1)
        voltar = QPushButton("Voltar")
        voltar.setCursor(Qt.CursorShape.PointingHandCursor)
        voltar.clicked.connect(self.reject)
        rodape.addWidget(voltar)
        self.botao_salvar = QPushButton("SALVAR LIÇÃO")
        self.botao_salvar.setObjectName("principal")
        self.botao_salvar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao_salvar.clicked.connect(self.salvar)
        rodape.addWidget(self.botao_salvar)
        lay.addLayout(rodape)

    def tipo(self) -> str:
        marcado = self.grupo_tipo.checkedButton()
        return marcado.text() if marcado else ""

    def mostrar_erro(self, texto: str) -> None:
        self.resultado.setText(f"✖ {texto}")
        self.resultado.show()

    def salvar(self) -> None:
        """Confere o que falta e grava; deu certo → fecha. Erro fica ao lado do botão."""
        faltando = [nome for nome, vazio in (
            ("o que aconteceu", not self.tipo()),
            ("título", not self.titulo.text().strip()),
            ("o que aprendemos", not self.regra.toPlainText().strip()),
        ) if vazio]
        if faltando:
            self.mostrar_erro("Falta preencher: " + ", ".join(faltando))
            return
        if self.corrigir() and not self.proposta.ajustes.texto():
            self.mostrar_erro("O palete da tela está igual ao que o programa propôs. Ajuste "
                              "(+ madeira, + reforço…) para mostrar a correção, ou desmarque.")
            return
        self.licao = Licao(self.tipo(), self.titulo.text().strip(),
                           self.regra.toPlainText().strip(),
                           self.motivo.toPlainText().strip(), self.desenho.text().strip())
        if self._gravar is not None:
            try:
                self.mensagem = self._gravar(self.licao, self.corrigir())
            except Exception as erro:  # banco ocupado, aprovados.csv aberto no Excel…
                self.mostrar_erro(f"Não salvou: {erro}")
                return
        self.accept()

    def corrigir(self) -> bool:
        return self.proposta is not None and self.usar_correcao.isChecked()
