"""Janela do Manual de regras: lista à esquerda (34%) e ficha da regra à direita."""

from __future__ import annotations

import getpass
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QSettings, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from desenho_paletes import __version__
from desenho_paletes.dados.repositorio import ConflitoDeEdicao, Regra, RepositorioRegras
from desenho_paletes.interface.estilo import TEMAS, folha_de_estilo
from desenho_paletes.interface.proposta import PainelProposta
from desenho_paletes.interface.tema_icones import icone

ATUALIZAR_A_CADA_MS = 30_000


class FiltroRodaDoMouse(QObject):
    """A roda do mouse só rola a tela: nunca muda lista, número ou aba."""

    def eventFilter(self, obj, evento):  # noqa: N802 (nome do Qt)
        if evento.type() == QEvent.Type.Wheel and obj.metaObject().className() in (
            "QComboBox", "QSpinBox", "QDoubleSpinBox", "QDateEdit", "QTabBar",
        ):
            return True
        return False


class Quadriculado(QWidget):
    """Fundo de desenho técnico: quadriculado de 28 px, bem suave."""

    def __init__(self, tema: str):
        super().__init__()
        self.tema = tema

    def paintEvent(self, _evento):  # noqa: N802
        p = QPainter(self)
        cor = QColor(TEMAS[self.tema]["borda"])
        cor.setAlpha(45)
        p.setPen(QPen(cor, 1))
        for x in range(0, self.width(), 28):
            p.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 28):
            p.drawLine(0, y, self.width(), y)


def _quando(iso: str) -> str:
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M")


class JanelaManual(QMainWindow):
    def __init__(self, repo: RepositorioRegras, pasta_dados: Path, usuario: str | None = None):
        super().__init__()
        self._repo = repo
        self._pasta_dados = pasta_dados
        self._usuario = usuario or getpass.getuser()
        self._config = QSettings("MG Centro de Serviços", "DesenhoPaletesIA")
        self._tema = str(self._config.value(f"tema/{self._usuario}", "escuro"))
        self._lixeira = False
        self._aberta: Regra | None = None  # None = regra nova ainda não salva
        self.setWindowTitle(f"DESENHO DE PALETES IA — v{__version__}")
        self._montar()
        self._aplicar_tema()
        self.recarregar()
        self._nova()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.recarregar)
        self._timer.start(ATUALIZAR_A_CADA_MS)

    # ---------- montagem ----------
    def _montar(self) -> None:
        self._fundo = Quadriculado(self._tema)
        self._fundo.setObjectName("raiz")
        self.setCentralWidget(self._fundo)
        raiz = QVBoxLayout(self._fundo)
        raiz.setContentsMargins(12, 8, 12, 12)
        raiz.setSpacing(10)

        # Cabeçalho: logo | título centralizado | modo, sol/lua e versão
        cab = QHBoxLayout()
        self._logo = QLabel()
        cab.addWidget(self._logo, 1, Qt.AlignmentFlag.AlignLeft)
        titulo = QLabel("DESENHO DE PALETES IA")
        titulo.setObjectName("titulo")
        cab.addWidget(titulo, 0, Qt.AlignmentFlag.AlignCenter)
        dir_ = QHBoxLayout()
        dir_.setSpacing(10)
        self._btn_tema = QPushButton()
        self._btn_tema.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_tema.clicked.connect(self.trocar_tema)
        versao = QLabel(f"v{__version__}")
        versao.setObjectName("versao")
        for w in (self._btn_tema, versao):
            dir_.addWidget(w)
        cab.addLayout(dir_, 1)
        cab.setAlignment(dir_, Qt.AlignmentFlag.AlignRight)
        raiz.addLayout(cab)

        # Abas: Proposta (o programa propõe o palete) e Manual de regras
        self._abas = QTabWidget()
        self._abas.setCursor(Qt.CursorShape.PointingHandCursor)
        raiz.addWidget(self._abas, 1)
        self._proposta = PainelProposta(self._tema, self._pasta_dados, repo=self._repo,
                                        ao_criar_regra=self.recarregar)
        self._abas.addTab(self._proposta, "Proposta")
        pagina_manual = QWidget()
        self._abas.addTab(pagina_manual, "Manual de regras")
        corpo = QHBoxLayout(pagina_manual)
        corpo.setContentsMargins(0, 0, 0, 0)
        corpo.setSpacing(12)

        # Esquerda: busca + lista
        esq = QGroupBox("Regras")
        le = QVBoxLayout(esq)
        self._busca = QLineEdit()
        self._busca.setPlaceholderText("Buscar regra (título, texto ou motivo)")
        self._busca.textChanged.connect(self.recarregar)
        le.addWidget(self._busca)
        self._lista = QListWidget()
        self._lista.itemClicked.connect(self._clicou)  # clique, não seleção: sempre abre
        self._lista.setCursor(Qt.CursorShape.PointingHandCursor)
        le.addWidget(self._lista, 1)
        botoes = QHBoxLayout()
        self._btn_nova = QPushButton("Nova regra")
        self._btn_nova.clicked.connect(self._nova)
        self._btn_lixeira = QPushButton("Ver Lixeira")
        self._btn_lixeira.clicked.connect(self._alternar_lixeira)
        botoes.addWidget(self._btn_nova)
        botoes.addWidget(self._btn_lixeira)
        le.addLayout(botoes)
        corpo.addWidget(esq, 34)

        # Direita: ficha
        self._ficha = QGroupBox("Ficha da regra")
        lf = QVBoxLayout(self._ficha)
        self._titulo = QLineEdit()
        self._regra = QPlainTextEdit()
        self._motivo = QPlainTextEdit()
        self._exemplo = QPlainTextEdit()
        self._origem = QLineEdit()
        self._origem.setPlaceholderText("Ex.: desenho 50-00-001, conversa, problema apontado")
        for rotulo, campo, peso in (
            ("Título", self._titulo, 0), ("Regra (o quê)", self._regra, 2),
            ("Por quê", self._motivo, 2), ("Exemplo", self._exemplo, 1),
            ("Origem", self._origem, 0),
        ):
            r = QLabel(rotulo.upper())
            r.setObjectName("rotulo")
            lf.addWidget(r)
            lf.addWidget(campo, peso)
        self._ativa = QCheckBox("Regra ativa (desmarque para desligar sem apagar)")
        lf.addWidget(self._ativa)
        self._aviso = QLabel()
        self._aviso.setObjectName("aviso")
        self._aviso.setWordWrap(True)
        self._aviso.hide()  # só ocupa lugar quando tem texto
        lf.addWidget(self._aviso)
        self._info = QLabel()
        self._info.setObjectName("dica")
        self._info.hide()
        lf.addWidget(self._info)
        linha = QHBoxLayout()
        self._btn_salvar = QPushButton("SALVAR REGRA")
        self._btn_salvar.setObjectName("principal")
        self._btn_salvar.clicked.connect(self._salvar)
        self._btn_excluir = QPushButton("Mandar para a Lixeira")
        self._btn_excluir.clicked.connect(self._excluir)
        self._btn_restaurar = QPushButton("Restaurar")
        self._btn_restaurar.clicked.connect(self._restaurar)
        self._btn_de_vez = QPushButton("Excluir de vez")
        self._btn_de_vez.clicked.connect(self._excluir_de_vez)
        for b in (self._btn_salvar, self._btn_excluir, self._btn_restaurar, self._btn_de_vez):
            linha.addWidget(b)
        linha.addStretch(1)
        lf.addLayout(linha)
        corpo.addWidget(self._ficha, 66)

    # ---------- tema ----------
    def _aplicar_tema(self) -> None:
        self.setStyleSheet(folha_de_estilo(self._tema))
        self._fundo.tema = self._tema
        self._fundo.update()
        nome = "light_mode" if self._tema == "escuro" else "dark_mode"
        self._btn_tema.setIcon(icone(nome, TEMAS[self._tema]["texto"]))
        self._btn_tema.setToolTip(
            "Mudar para modo claro" if self._tema == "escuro" else "Mudar para modo escuro"
        )
        self._logo.setPixmap(self._logo_do_tema())
        if hasattr(self, "_proposta"):
            self._proposta.aplicar_tema(self._tema)

    def trocar_tema(self) -> None:
        self._tema = "claro" if self._tema == "escuro" else "escuro"
        self._config.setValue(f"tema/{self._usuario}", self._tema)
        self._aplicar_tema()

    def _logo_do_tema(self) -> QPixmap:
        arquivo = self._pasta_dados / "logo_mg.png"
        if not arquivo.exists():
            return QPixmap()
        img = QImage(str(arquivo)).convertToFormat(QImage.Format.Format_ARGB32)
        img = img.scaledToHeight(44, Qt.TransformationMode.SmoothTransformation)
        if self._tema == "claro":  # logo tem letra branca: no claro, só o que é branco vira preto
            for y in range(img.height()):
                for x in range(img.width()):
                    c = img.pixelColor(x, y)
                    if c.alpha() and min(c.red(), c.green(), c.blue()) > 200:
                        img.setPixelColor(x, y, QColor(13, 34, 56, c.alpha()))
        return QPixmap.fromImage(img)

    # ---------- lista ----------
    def recarregar(self) -> None:
        """Atualiza a lista (também roda sozinha a cada 30 s), mantendo a regra aberta."""
        aberta = self._aberta.id if self._aberta else None
        self._lista.clear()
        for r in self._repo.listar(lixeira=self._lixeira, busca=self._busca.text()):
            situacao = "" if r.ativa else "  [desligada]"
            item = QListWidgetItem(
                f"{r.titulo}{situacao}\nv{r.versao} · {r.salva_por} · {_quando(r.salva_em)}"
            )
            item.setData(Qt.ItemDataRole.UserRole, r.id)
            self._lista.addItem(item)
            if r.id == aberta:
                self._lista.setCurrentItem(item)
        self._avisar_se_mudou()

    def _avisar_se_mudou(self) -> None:
        """Se outra pessoa salvou a regra aberta, avisa (sem tirar o que está sendo digitado)."""
        if not self._aberta:
            return
        try:
            atual = self._repo.obter(self._aberta.id)
        except KeyError:
            return
        if atual.versao != self._aberta.versao:
            self._mostrar_aviso(
                f"{atual.salva_por} salvou uma versão mais nova desta regra "
                f"(v{atual.versao}). Ao salvar, você poderá ver o que mudou."
            )

    def _clicou(self, item: QListWidgetItem) -> None:
        self._abrir(self._repo.obter(item.data(Qt.ItemDataRole.UserRole)))

    def _alternar_lixeira(self) -> None:
        self._lixeira = not self._lixeira
        self._btn_lixeira.setText("Ver regras" if self._lixeira else "Ver Lixeira")
        self._ficha.setTitle("Ficha da regra (na Lixeira)" if self._lixeira else "Ficha da regra")
        self._nova()
        self.recarregar()

    # ---------- ficha ----------
    def _campos(self):
        return (self._titulo, self._regra, self._motivo, self._exemplo, self._origem)

    def _mostrar_aviso(self, texto: str) -> None:
        self._aviso.setText(texto)
        self._aviso.setVisible(bool(texto))

    def _estado_botoes(self) -> None:
        existe = self._aberta is not None
        self._btn_salvar.setVisible(not self._lixeira)
        self._btn_excluir.setVisible(existe and not self._lixeira)
        self._btn_restaurar.setVisible(existe and self._lixeira)
        self._btn_de_vez.setVisible(existe and self._lixeira)
        for c in self._campos():
            c.setReadOnly(self._lixeira)
        self._ativa.setEnabled(not self._lixeira)

    def _nova(self) -> None:
        self._aberta = None
        for c in self._campos():
            c.clear()
        self._ativa.setChecked(True)
        self._lista.clearSelection()
        self._mostrar_aviso("")
        self._info.hide()
        self._estado_botoes()
        self._titulo.setFocus()

    def _abrir(self, r: Regra) -> None:
        self._aberta = r
        self._titulo.setText(r.titulo)
        self._regra.setPlainText(r.regra)
        self._motivo.setPlainText(r.motivo)
        self._exemplo.setPlainText(r.exemplo)
        self._origem.setText(r.origem)
        self._ativa.setChecked(r.ativa)
        self._mostrar_aviso("")
        self._info.setText(
            f"Criada por {r.criada_por} em {_quando(r.criada_em)} · "
            f"v{r.versao} salva por {r.salva_por} em {_quando(r.salva_em)}"
        )
        self._info.show()
        self._estado_botoes()

    def _valores(self) -> dict:
        return dict(
            titulo=self._titulo.text(), regra=self._regra.toPlainText(),
            motivo=self._motivo.toPlainText(), exemplo=self._exemplo.toPlainText(),
            origem=self._origem.text(), ativa=self._ativa.isChecked(),
        )

    def _salvar(self) -> None:
        v = self._valores()
        if not v["titulo"].strip() or not v["regra"].strip():
            self._mostrar_aviso("Preencha o título e o texto da regra para salvar.")
            return
        try:
            if self._aberta is None:
                nova = self._repo.criar(
                    self._usuario, v["titulo"], v["regra"], v["motivo"], v["exemplo"], v["origem"]
                )
                if not v["ativa"]:
                    nova = self._repo.salvar(self._usuario, nova.id, nova.versao, ativa=False)
            else:
                nova = self._repo.salvar(self._usuario, self._aberta.id, self._aberta.versao, **v)
        except ConflitoDeEdicao as conflito:
            self._resolver_conflito(conflito.atual, v)
            return
        self._abrir(nova)
        self.recarregar()

    def _resolver_conflito(self, atual: Regra, v: dict) -> None:
        caixa = QMessageBox(self)
        caixa.setWindowTitle("Regra alterada por outra pessoa")
        caixa.setText(
            f"{atual.salva_por} salvou esta regra em {_quando(atual.salva_em)} (v{atual.versao}), "
            "depois de você abri-la.\n\nO que fazer?"
        )
        ver = caixa.addButton("Ver o que foi salvo", QMessageBox.ButtonRole.AcceptRole)
        por_cima = caixa.addButton("Salvar o meu por cima", QMessageBox.ButtonRole.DestructiveRole)
        caixa.addButton("Voltar", QMessageBox.ButtonRole.RejectRole)
        caixa.exec()
        clicado = caixa.clickedButton()
        if clicado is por_cima:
            nova = self._repo.salvar(self._usuario, atual.id, atual.versao, por_cima=True, **v)
            self._abrir(nova)
            self.recarregar()
        elif clicado is ver:
            self._abrir(atual)
            self._mostrar_aviso(
                "Esta é a versão salva pela outra pessoa. O seu texto foi descartado."
            )
            self.recarregar()

    def _excluir(self) -> None:
        if self._aberta is None:
            return
        self._repo.excluir(self._usuario, self._aberta.id)
        self._nova()
        self.recarregar()

    def _restaurar(self) -> None:
        if self._aberta is None:
            return
        self._repo.restaurar(self._usuario, self._aberta.id)
        self._nova()
        self.recarregar()

    def _excluir_de_vez(self) -> None:
        if self._aberta is None:
            return
        resp = QMessageBox.question(
            self, "Excluir de vez", f"Excluir “{self._aberta.titulo}” para sempre?\n"
            "Não dá para desfazer.",
        )
        if resp == QMessageBox.StandardButton.Yes:
            self._repo.excluir_de_vez(self._aberta.id)
            self._nova()
            self.recarregar()

