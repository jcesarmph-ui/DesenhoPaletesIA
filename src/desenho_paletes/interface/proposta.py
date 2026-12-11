"""Aba "Proposta": a pessoa digita a chapa e o pedido, o programa propõe o palete.

Esquerda: caixa "Pedido" (campos + botão PROPOR PALETE). Direita: "Palete proposto" com o
desenho da vista de cima (madeiras; **todo reforço hachurado**, regra do usuário para a
marcenaria), o resumo e a lista de corte. A conta é do serviço `servicos.proposta`.
"""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QObject, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from desenho_paletes.base.gerador import Pedido
from desenho_paletes.interface.estilo import TEMAS
from desenho_paletes.servicos.proposta import Ajustes, PropostaCompleta, propor

# quem desenhou foi o modelo: "IA" na tabela de revisões e no carimbo; quem aprova é a
# pessoa, que digita o próprio nome (usuário, 2026-12-04)
DESENHISTA = "IA"

CAMPOS = (  # (chave, rótulo, dica dentro do campo, inteiro?)
    ("esp", "Espessura da chapa (mm)", "ex.: 1,50", False),
    ("pedido_kg", "Peso total do pedido (kg)", "ex.: 2500", False),
    ("larg", "Largura da chapa (mm)", "ex.: 1200", False),
    ("comp", "Comprimento da chapa (mm)", "ex.: 2300", False),
    ("paletes", "Quantidade de paletes", "1", True),
    ("pilhas", "Pilhas por palete", "1", True),
)
POSICAO_CAMPO = {"esp": (0, 0), "pedido_kg": (0, 1), "larg": (1, 0), "comp": (1, 1),
                 "paletes": (2, 0), "pilhas": (2, 1)}


def numero_br(texto: str) -> float:
    """Número escrito do jeito brasileiro: '1,50' → 1.5; '1.200' → 1200; '2.500,5' → 2500.5.
    Ponto seguido de exatamente 3 dígitos (sem vírgula) é milhar; senão é decimal ('1.5')."""
    texto = texto.strip().replace(" ", "")
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    elif texto.count(".") >= 1 and all(len(p) == 3 for p in texto.split(".")[1:]):
        texto = texto.replace(".", "")
    return float(texto)


def _mm(v: float) -> str:
    """1350.0 → '1.350'; 246.67 → '246,7' (ponto no milhar, vírgula no decimal)."""
    texto = f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return texto[:-2] if texto.endswith(",0") else texto


class DesenhoPalete(QWidget):
    """Vista de cima do palete, em escala, com as cotas principais."""

    def __init__(self, tema: str):
        super().__init__()
        self.tema = tema
        self.proposta: PropostaCompleta | None = None
        self.setMinimumSize(320, 320)

    def mostrar(self, proposta: PropostaCompleta | None) -> None:
        self.proposta = proposta
        self.update()

    def paintEvent(self, _evento):  # noqa: N802 (nome do Qt)
        t = TEMAS[self.tema]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.proposta:
            p.setPen(QColor(t["dica"]))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       "Preencha o pedido e clique em PROPOR PALETE")
            return
        pr = self.proposta
        margem = 60
        escala = min((self.width() - 2 * margem) / pr.largura,
                     (self.height() - 2 * margem) / pr.comprimento)
        ox = (self.width() - pr.largura * escala) / 2
        oy = (self.height() - pr.comprimento * escala) / 2

        def ret(pc) -> QRectF:
            # y do palete cresce para baixo na tela (ponta de cima = y 0)
            return QRectF(ox + pc.x * escala, oy + pc.y * escala,
                          pc.largura * escala, pc.comprimento * escala)

        linha = QPen(QColor(t["texto"]), 1.4)
        for tipo in ("baixo", "cima", "reforco"):  # de baixo para cima, como é montado
            for pc in (pc for pc in pr.pecas if pc.tipo == tipo):
                p.setPen(linha)
                if tipo == "reforco":
                    p.setBrush(QBrush(QColor(t["destaque"]), Qt.BrushStyle.BDiagPattern))
                else:
                    p.setBrush(QColor(t["caixa"]))
                p.drawRect(ret(pc))
        # cotas: largura em cima, comprimento à esquerda
        p.setPen(QPen(QColor(t["dica"]), 1))
        p.setFont(QFont("Consolas", 10))
        larg_px, comp_px = pr.largura * escala, pr.comprimento * escala
        p.drawLine(int(ox), int(oy - 20), int(ox + larg_px), int(oy - 20))
        p.drawText(QRectF(ox, oy - 44, larg_px, 20), Qt.AlignmentFlag.AlignCenter,
                   _mm(pr.largura))
        p.drawLine(int(ox - 20), int(oy), int(ox - 20), int(oy + comp_px))
        p.save()
        p.translate(ox - 26, oy + comp_px / 2)
        p.rotate(-90)
        p.drawText(QRectF(-60, -20, 120, 20), Qt.AlignmentFlag.AlignCenter,
                   _mm(pr.comprimento))
        p.restore()


class PainelProposta(QWidget):
    def __init__(self, tema: str, pasta_dados: Path | None = None, modelo=None, repo=None,
                 ao_criar_regra=None, cliente_ia=None):
        super().__init__()
        self._cliente_ia = cliente_ia  # Ollama (None = cria um na 1ª mensagem)
        self._conversa: list[tuple[str, str]] = []  # ("pessoa" | "ia", texto)
        self._regra_sugerida: dict | None = None
        self._sinais_ia = _SinaisIA()
        self._sinais_ia.respondeu.connect(self._ia_respondeu)
        self._sinais_ia.falhou.connect(self._ia_falhou)
        self._repo = repo  # manual de regras (lição vira regra)
        self._ao_criar_regra = ao_criar_regra  # a janela recarrega a lista do manual
        self._modelo = modelo
        self._pasta_dados = pasta_dados
        if modelo is None and pasta_dados and (pasta_dados / "modelo_palete.joblib").exists():
            try:
                from desenho_paletes.rede.modelo import carregar

                self._modelo = carregar(pasta_dados / "modelo_palete.joblib")
            except Exception:  # rede antiga ou corrompida: segue só com as regras
                self._modelo = None
        self.proposta: PropostaCompleta | None = None
        self._existente = None  # revisão anterior lida da pasta (servicos.revisao.DesenhoExistente)
        self._pedido: Pedido | None = None
        self.ajustes = Ajustes()  # o que a pessoa mudou na proposta (ciclo de aprendizado)
        self._montar(tema)

    # ---------- montagem ----------
    def _montar(self, tema: str) -> None:
        corpo = QHBoxLayout(self)
        corpo.setContentsMargins(0, 0, 0, 0)
        corpo.setSpacing(12)

        pedido = QGroupBox("Pedido")
        lp = QVBoxLayout(pedido)
        self.campos: dict[str, QLineEdit] = {}
        # duas colunas: sobra lugar para a conversa com a IA
        grade_campos = QGridLayout()
        grade_campos.setHorizontalSpacing(10)
        grade_campos.setVerticalSpacing(2)
        for chave, rotulo, dica, _ in CAMPOS:
            r = QLabel(rotulo.upper())
            r.setObjectName("rotulo")
            campo = QLineEdit()
            campo.setPlaceholderText(dica)
            campo.returnPressed.connect(self.calcular)
            self.campos[chave] = campo
            linha, coluna = POSICAO_CAMPO[chave]
            grade_campos.addWidget(r, linha * 2, coluna)
            grade_campos.addWidget(campo, linha * 2 + 1, coluna)
        lp.addLayout(grade_campos)
        self.campos["paletes"].setText("1")
        self.campos["pilhas"].setText("1")
        lp.addSpacing(8)
        self._montar_conversa(lp)
        self.erro = QLabel()
        self.erro.setObjectName("erro")
        self.erro.setWordWrap(True)
        self.erro.hide()  # só ocupa lugar quando tem texto
        lp.addWidget(self.erro)
        self.botao = QPushButton("PROPOR PALETE")
        self.botao.setObjectName("principal")
        self.botao.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao.clicked.connect(self.calcular)
        lp.addWidget(self.botao)
        self.origem = QLabel()
        self.origem.setObjectName("dica")
        self.origem.setWordWrap(True)
        lp.addWidget(self.origem)
        corpo.addWidget(pedido, 30)

        resultado = QGroupBox("Palete proposto")
        lr = QHBoxLayout(resultado)
        self.desenho = DesenhoPalete(tema)
        self.rodinha_ia.cor = QColor(TEMAS[tema]["destaque"])
        lr.addWidget(self.desenho, 60)
        lado = QVBoxLayout()
        self.resumo = QGridLayout()
        self.resumo.setVerticalSpacing(6)
        self._valores: dict[str, QLabel] = {}
        for i, (chave, rotulo) in enumerate((
            ("tamanho", "Palete"), ("grade", "Pilhas"), ("chapas", "Chapas por pilha"),
            ("altura", "Altura total"), ("peso_palete", "Peso do palete"),
            ("peso_total", "Peso por palete"), ("reforco", "Reforço"),
        )):
            r = QLabel(rotulo.upper())
            r.setObjectName("rotulo")
            v = QLabel("—")
            v.setStyleSheet("font-weight: bold;")
            self.resumo.addWidget(r, i, 0)
            self.resumo.addWidget(v, i, 1)
            self._valores[chave] = v
        lado.addLayout(self.resumo)
        titulo_lista = QLabel("LISTA DE CORTE")
        titulo_lista.setObjectName("rotulo")
        lado.addSpacing(10)
        lado.addWidget(titulo_lista)
        self.lista = QLabel("—")
        self.lista.setStyleSheet("font-weight: bold;")
        self.lista.setWordWrap(True)
        lado.addWidget(self.lista)
        self.aviso = QLabel()
        self.aviso.setObjectName("aviso")
        self.aviso.setWordWrap(True)
        self.aviso.hide()
        lado.addWidget(self.aviso)
        lado.addSpacing(10)
        titulo_ajuste = QLabel("AJUSTAR A PROPOSTA")
        titulo_ajuste.setObjectName("rotulo")
        lado.addWidget(titulo_ajuste)
        grade_ajuste = QGridLayout()
        self._dica_ajuste: dict[str, str] = {}
        self._passo_ajuste: dict[str, tuple[str, int]] = {}
        self.botoes_ajuste: dict[str, QPushButton] = {}
        for i, (chave, texto, dica, campo, passo) in enumerate((
            ("mais_madeira", "+ madeira (longitudinal)", "Precisa de mais apoio: uma madeira "
             "de cima (longitudinal) a mais (por pilha, quando há várias)", "madeiras", 1),
            ("menos_madeira", "− madeira (longitudinal)", "Reforçado demais: uma madeira de "
             "cima (longitudinal) a menos", "madeiras", -1),
            ("mais_madeira_baixo", "+ madeira (transversal)", "Uma madeira de baixo "
             "(transversal) a mais, todas redistribuídas por igual", "madeiras_baixo", 1),
            ("menos_madeira_baixo", "− madeira (transversal)", "Uma madeira de baixo "
             "(transversal) a menos, todas redistribuídas por igual", "madeiras_baixo", -1),
            ("mais_reforco", "+ reforço", "Precisa de mais reforço entre as madeiras",
             "reforco", 1),
            ("menos_reforco", "− reforço", "Reforçado demais: menos reforço (gasta menos "
             "madeira)", "reforco", -1),
        )):
            b = QPushButton(texto)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(dica)
            b.setEnabled(False)
            b.clicked.connect(lambda _=False, c=campo, d=passo: self.ajustar(c, d))
            grade_ajuste.addWidget(b, i // 2, i % 2)
            self.botoes_ajuste[chave] = b
            self._dica_ajuste[chave] = dica
            self._passo_ajuste[chave] = (campo, passo)
        self.botao_juntas = QPushButton("Duas madeiras juntas entre pilhas")
        self.botao_juntas.setCheckable(True)
        self.botao_juntas.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao_juntas.setToolTip("Quando a madeira do meio não aguenta: uma madeira de "
                                     "cada pilha, encostadas")
        self.botao_juntas.toggled.connect(self._trocar_juntas)
        self.botao_juntas.hide()  # só com mais de uma pilha lado a lado
        grade_ajuste.addWidget(self.botao_juntas, 3, 0, 1, 2)
        self.botao_licao = QPushButton("Registrar lição")
        self.botao_licao.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao_licao.setToolTip("Palete que quebrou, fez barriga ou saiu reforçado demais: "
                                    "vira regra no manual e a rede aprende com a correção")
        self.botao_licao.clicked.connect(lambda: self.registrar_licao())
        self.botao_licao.setVisible(self._repo is not None)
        grade_ajuste.addWidget(self.botao_licao, 4, 0, 1, 2)
        self.resultado_licao = QLabel()
        self.resultado_licao.setObjectName("ok")
        self.resultado_licao.setWordWrap(True)
        self.resultado_licao.hide()  # só ocupa lugar quando tem texto
        grade_ajuste.addWidget(self.resultado_licao, 5, 0, 1, 2)
        lado.addLayout(grade_ajuste)
        self.info_ajustes = QLabel()
        self.info_ajustes.setObjectName("dica")
        self.info_ajustes.setWordWrap(True)
        self.info_ajustes.hide()  # só ocupa lugar quando tem texto
        lado.addWidget(self.info_ajustes)
        lado.addStretch(1)
        # carimbo do desenho: quem aprova é quem libera o desenho para a marcenaria
        carimbo = QGridLayout()
        carimbo.setVerticalSpacing(4)
        self.campos_carimbo: dict[str, QLineEdit] = {}
        # REVISÃO DE PALETE: marcar mostra o campo da letra (rev B, C…); sem marcar = rev A
        self.check_revisao = QCheckBox("REVISÃO")
        self.check_revisao.setCursor(Qt.CursorShape.PointingHandCursor)
        self.check_revisao.setToolTip("Marque quando for revisar um palete que já existe: o "
                                      "desenho novo entra na pasta e o anterior vai para OBSOLETO")
        carimbo.addWidget(self.check_revisao, 0, 0, 1, 2)
        self.rotulo_letra = QLabel("LETRA DA REVISÃO")
        self.rotulo_letra.setObjectName("rotulo")
        self.campo_letra = QLineEdit()
        self.campo_letra.setMaxLength(6)
        self.campo_letra.setPlaceholderText("ex.: B (rev B)")
        carimbo.addWidget(self.rotulo_letra, 1, 0)
        carimbo.addWidget(self.campo_letra, 1, 1)
        self.botao_revisoes = QPushButton("Conferir revisões")
        self.botao_revisoes.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao_revisoes.setToolTip("Ver e corrigir a tabela de revisões lida do desenho "
                                       "anterior (a leitura da imagem às vezes junta palavras)")
        self.botao_revisoes.clicked.connect(lambda: self.conferir_revisoes())
        carimbo.addWidget(self.botao_revisoes, 2, 0, 1, 2)
        for w in (self.rotulo_letra, self.campo_letra, self.botao_revisoes):
            w.setVisible(False)  # só aparecem com REVISÃO marcada
        self.check_revisao.toggled.connect(self._trocar_revisao)
        for i, (chave, rotulo, dica) in enumerate((
            ("produto", "Nº do produto", "ex.: 99-811"),
            ("cliente", "Código do cliente", "só se houver, ex.: BLK000060"),
            ("numero", "Nº do desenho", "50- + código do item (sai sozinho)"),
            ("aprovador", "Aprovado por", "nome de quem aprovou a proposta"),
            ("descricao", "Descrição da revisão", "Emissão inicial"),
        )):
            r = QLabel(rotulo.upper())
            r.setObjectName("rotulo")
            campo = QLineEdit()
            campo.setPlaceholderText(dica)
            carimbo.addWidget(r, i + 3, 0)
            carimbo.addWidget(campo, i + 3, 1)
            self.campos_carimbo[chave] = campo
        # nº do desenho = "50-" + código do item (regra do usuário): sai sozinho do produto
        self._numero_automatico = ""
        self.campos_carimbo["produto"].textEdited.connect(self._numero_pelo_produto)
        lado.addLayout(carimbo)
        linha_pdf = QHBoxLayout()
        self.botao_pdf = QPushButton("GERAR DESENHO")
        self.botao_pdf.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao_pdf.setEnabled(False)  # só depois de ter proposta
        self.botao_pdf.clicked.connect(lambda: self.gerar_desenho())
        linha_pdf.addWidget(self.botao_pdf)
        self.resultado_pdf = QLabel()
        self.resultado_pdf.setWordWrap(True)
        self.resultado_pdf.hide()
        linha_pdf.addWidget(self.resultado_pdf, 1)
        lado.addLayout(linha_pdf)
        linha_salvar = QHBoxLayout()
        self.botao_dxf = QPushButton("Salvar DXF para o ZWCAD")
        self.botao_dxf.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao_dxf.setEnabled(False)  # só depois de ter proposta
        self.botao_dxf.clicked.connect(self._escolher_e_salvar)
        linha_salvar.addWidget(self.botao_dxf)
        self.resultado_dxf = QLabel()
        self.resultado_dxf.setWordWrap(True)
        self.resultado_dxf.hide()
        linha_salvar.addWidget(self.resultado_dxf, 1)
        lado.addLayout(linha_salvar)
        lr.addLayout(lado, 40)
        corpo.addWidget(resultado, 70)
        self._mostrar_origem()

    def _montar_conversa(self, lp: QVBoxLayout) -> None:
        """Conversa com a IA local (Ollama): corrige a proposta e sugere regras."""
        titulo = QLabel("CONVERSA COM A IA")
        titulo.setObjectName("rotulo")
        lp.addWidget(titulo)
        # conversa como num aplicativo de mensagens: a pessoa à direita, a IA à esquerda,
        # cada uma com o seu balão; o que o programa fez aparece no meio, em cinza
        self.historico_ia = QScrollArea()
        self.historico_ia.setObjectName("conversa")
        self.historico_ia.setWidgetResizable(True)
        self.historico_ia.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.historico_ia.setMinimumHeight(150)  # a regra sugerida não espreme a conversa
        dentro = QWidget()
        dentro.setObjectName("conversa_dentro")
        self._falas = QVBoxLayout(dentro)
        self._falas.setSpacing(6)
        self._falas.setContentsMargins(8, 8, 8, 8)
        self._vazio_ia = QLabel(
            'Diga o que achou da proposta, do seu jeito. Ex.: "esse palete quebrou com 1,5 t", '
            '"está reforçado demais", "usa duas madeiras juntas no meio".')
        self._vazio_ia.setObjectName("dica")
        self._vazio_ia.setWordWrap(True)
        self._falas.addWidget(self._vazio_ia)
        self._falas.addStretch(1)
        self.historico_ia.setWidget(dentro)
        self._textos_conversa: list[str] = []
        lp.addWidget(self.historico_ia, 1)
        linha = QHBoxLayout()
        self.campo_ia = QLineEdit()
        self.campo_ia.setPlaceholderText("Escreva para a IA e aperte Enter")
        self.campo_ia.returnPressed.connect(lambda: self.enviar_para_ia())
        linha.addWidget(self.campo_ia, 1)
        self.botao_ia = QPushButton("Enviar")
        self.botao_ia.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao_ia.clicked.connect(lambda: self.enviar_para_ia())
        linha.addWidget(self.botao_ia)
        lp.addLayout(linha)
        # rodinha girando + texto enquanto a IA pensa (pedido do usuário, 2026-12-07)
        from desenho_paletes.interface.rodinha import Rodinha

        linha_status = QHBoxLayout()
        self.rodinha_ia = Rodinha()  # cor de destaque do tema (aplicar_tema)
        linha_status.addWidget(self.rodinha_ia, 0, Qt.AlignmentFlag.AlignTop)
        self.status_ia = QLabel()
        self.status_ia.setObjectName("dica")
        self.status_ia.setWordWrap(True)
        self.status_ia.hide()  # só ocupa lugar quando tem texto
        linha_status.addWidget(self.status_ia, 1)
        lp.addLayout(linha_status)
        # regra que a IA sugeriu: só entra no manual se a pessoa aprovar
        self.caixa_regra = QWidget()
        lr = QVBoxLayout(self.caixa_regra)
        lr.setContentsMargins(0, 0, 0, 0)
        self.texto_regra = QLabel()
        self.texto_regra.setObjectName("aviso")
        self.texto_regra.setWordWrap(True)
        lr.addWidget(self.texto_regra)
        botoes = QHBoxLayout()
        self.botao_aprovar_regra = QPushButton("Aprovar e pôr no manual")
        self.botao_aprovar_regra.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao_aprovar_regra.clicked.connect(self.aprovar_regra_sugerida)
        self.botao_descartar_regra = QPushButton("Descartar")
        self.botao_descartar_regra.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao_descartar_regra.clicked.connect(self._descartar_regra)
        botoes.addWidget(self.botao_aprovar_regra, 1)
        botoes.addWidget(self.botao_descartar_regra)
        lr.addLayout(botoes)
        self.caixa_regra.hide()
        lp.addWidget(self.caixa_regra)  # embaixo da conversa (a coluna da direita já é cheia)

    def _mostrar_origem(self) -> None:
        self.origem.setText(
            "Proposta pelas regras do manual + rede neural treinada com os desenhos."
            if self._modelo else
            "Rede neural ainda não treinada: proposta só pelas regras do manual.")

    def aplicar_tema(self, tema: str) -> None:
        self.rodinha_ia.cor = QColor(TEMAS[tema]["destaque"])
        self.desenho.tema = tema
        self.desenho.update()

    # ---------- ação ----------
    def _ler(self) -> Pedido:
        valores = {}
        for chave, rotulo, _, inteiro in CAMPOS:
            texto = self.campos[chave].text().strip()
            try:
                valor = int(texto) if inteiro else numero_br(texto)
            except ValueError:
                raise ValueError(f"{rotulo}: digite um número.") from None
            if valor <= 0:
                raise ValueError(f"{rotulo}: precisa ser maior que zero.")
            valores[chave] = valor
        return Pedido(**valores)

    def calcular(self) -> None:
        """PROPOR PALETE: proposta nova, sem ajustes."""
        try:
            pedido = self._ler()
        except ValueError as erro:
            self.erro.setText(str(erro))
            self.erro.show()
            return
        self._pedido = pedido
        self.ajustes = Ajustes()
        self.botao_juntas.blockSignals(True)
        self.botao_juntas.setChecked(False)
        self.botao_juntas.blockSignals(False)
        self._propor()

    def ajustar(self, campo: str, passo: int) -> None:
        """+/− madeira ou reforço: a pessoa corrige e o programa propõe de novo."""
        if not self._pedido:
            return
        novo = self._ajuste_somado(campo, passo)
        if self._mesmo_palete(novo):
            return  # já no limite (ex.: reforço em todos os vãos): nada muda
        self.ajustes = novo
        self._propor()

    def _ajuste_somado(self, campo: str, passo: int) -> Ajustes:
        atual = getattr(self.ajustes, campo)
        return Ajustes(**{**self.ajustes.__dict__, campo: atual + passo})

    def _mesmo_palete(self, ajustes: Ajustes) -> bool:
        """O palete com esses ajustes é igual ao da tela? (então o botão não faz nada)"""
        if not self.proposta or not self._pedido:
            return True
        try:
            outro = propor(self._pedido, self._modelo, ajustes)
        except ValueError:
            return True
        return outro.lista == self.proposta.lista and outro.pecas == self.proposta.pecas

    def _travar_ajustes(self) -> None:
        """Botão que não mudaria nada fica desligado (ex.: + reforço com todos os vãos já
        preenchidos — pedido do usuário), com a dica dizendo por quê."""
        limites = {"mais_madeira": "Já está no máximo de madeiras",
                   "menos_madeira": "Já está no mínimo de madeiras (2)",
                   "mais_madeira_baixo": "Já está no máximo de madeiras de baixo",
                   "menos_madeira_baixo": "Já está no mínimo de madeiras de baixo (2)",
                   "mais_reforco": "Já está no máximo de reforço: todos os vãos preenchidos",
                   "menos_reforco": "Já está sem reforço"}
        for chave, b in self.botoes_ajuste.items():
            campo, passo = self._passo_ajuste[chave]
            parado = self._mesmo_palete(self._ajuste_somado(campo, passo))
            b.setEnabled(not parado)
            b.setToolTip(limites[chave] if parado else self._dica_ajuste[chave])

    def _trocar_juntas(self, marcado: bool) -> None:
        if self._pedido:
            self.ajustes = Ajustes(**{**self.ajustes.__dict__, "juntas": marcado})
            self._propor()

    def _propor(self) -> None:
        try:
            self.proposta = propor(self._pedido, self._modelo, self.ajustes)
        except ValueError as erro:
            self.erro.setText(str(erro))
            self.erro.show()
            return
        self.erro.hide()
        pr = self.proposta
        v = self._valores
        v["tamanho"].setText(f"{_mm(pr.largura)} × {_mm(pr.comprimento)} mm")
        v["grade"].setText(f"{pr.grade[0] * pr.grade[1]} ({pr.grade[0]} na largura × "
                           f"{pr.grade[1]} no comprimento)")
        v["chapas"].setText(str(pr.chapas_por_pilha))
        v["altura"].setText(f"{_mm(pr.altura_total)} mm")
        v["peso_palete"].setText(f"{_mm(pr.peso_palete_kg)} kg")
        v["peso_total"].setText(f"{_mm(pr.peso_por_palete_kg)} kg")
        tem_reforco = any(t == "reforco" for _, _, t in pr.lista)
        if self.ajustes.reforco:
            v["reforco"].setText("sim — ajustado" if tem_reforco else "não — ajustado")
        elif pr.chance_reforco is None:
            v["reforco"].setText("sem rede (as regras não pedem)")
        elif pr.padrao_reforco:
            v["reforco"].setText(f"sim — chance {pr.chance_reforco:.0%}")
        else:
            v["reforco"].setText(f"não — chance {pr.chance_reforco:.0%}")
        nomes = {"cima": "madeira de cima", "baixo": "madeira de baixo", "reforco": "reforço"}
        self.lista.setText("\n".join(f"{q} × {_mm(c)} mm — {nomes[t]}" for q, c, t in pr.lista))
        if pr.avisos:
            self.aviso.setText("\n".join(pr.avisos))
            self.aviso.show()
        else:
            self.aviso.hide()
        self.desenho.mostrar(pr)
        self._travar_ajustes()
        self.botao_juntas.setVisible(pr.colunas > 1)
        texto = pr.ajustes.texto()
        self.info_ajustes.setText(f"Ajustes feitos: {texto}. Ao gerar o desenho, a rede "
                                  "aprende com eles." if texto else "")
        self.info_ajustes.setVisible(bool(texto))
        self.botao_dxf.setEnabled(True)
        self.resultado_dxf.hide()
        self.botao_pdf.setEnabled(True)
        self.resultado_pdf.hide()

    # ---------- DXF ----------
    def _pasta_desenhos(self) -> Path:
        return (self._pasta_dados or Path.cwd()) / "desenhos_gerados"

    def _escolher_e_salvar(self) -> None:
        pr = self.proposta
        if not pr:
            return
        sugestao = self._pasta_desenhos() / (
            f"palete_{pr.largura:.0f}x{pr.comprimento:.0f}_{pr.pedido.pedido_kg:.0f}kg.dxf")
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Salvar desenho do palete", str(sugestao), "Desenho DXF (*.dxf)")
        if caminho:
            self.salvar_dxf(Path(caminho))

    def salvar_dxf(self, caminho: Path) -> bool:
        """Grava o DXF e mostra ✔ verde (salvou) ou ✖ vermelho (não salvou) ao lado do botão."""
        try:
            from desenho_paletes.desenho.gerar_dxf import gerar_dxf

            gerar_dxf(self.proposta, caminho)
        except Exception as erro:  # disco cheio, pasta sem permissão, arquivo aberto…
            self.resultado_dxf.setObjectName("erro")
            self.resultado_dxf.setText(f"✖ Não salvou: {erro}")
            ok = False
        else:
            self.resultado_dxf.setObjectName("ok")
            self.resultado_dxf.setText(f"✔ Salvo: {caminho.name}")
            self.resultado_dxf.setToolTip(str(caminho))
            ok = True
        _mostrar_resultado(self.resultado_dxf)
        return ok

    # ---------- REVISÃO DE PALETE ----------
    def _trocar_revisao(self, ligada: bool) -> None:
        for w in (self.rotulo_letra, self.campo_letra, self.botao_revisoes):
            w.setVisible(ligada)
        if ligada:
            self.campo_letra.setFocus()
        else:
            self.campo_letra.clear()
            self._existente = None
            self.campos_carimbo["descricao"].clear()

    def letra_da_revisao(self) -> str:
        """A letra digitada ('B', 'rev b' → 'B'); sem REVISÃO marcada, 'A'. Letra inválida
        (vazia, 'A', mais de uma letra) levanta ValueError."""
        if not self.check_revisao.isChecked():
            return "A"
        m = re.fullmatch(r"(?:rev\.?\s*)?([A-Za-z])", self.campo_letra.text().strip(), re.I)
        letra = m.group(1).upper() if m else ""
        if letra in ("", "A"):
            raise ValueError("Digite a letra da revisão (B, C, D…): a A é a emissão inicial.")
        return letra

    def _anterior(self, onde: Path, numero: str, letra: str):
        """Lê o desenho da revisão anterior na pasta do cliente (tabela de revisões, por OCR).
        Reaproveita a leitura já feita (e corrigida pela pessoa). Sem anterior: None."""
        from PySide6.QtWidgets import QApplication

        from desenho_paletes.servicos import pasta_marcenaria as marcenaria
        from desenho_paletes.servicos.revisao import abrir_existente

        arquivo = marcenaria.revisao_anterior(onde, numero, letra)
        if arquivo is None:
            return None
        if self._existente is not None and self._existente.arquivo == arquivo:
            return self._existente
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)  # o OCR leva uns segundos
        try:
            self._existente = abrir_existente(arquivo)
        except Exception:  # não leu: segue sem a tabela antiga
            self._existente = None
        finally:
            QApplication.restoreOverrideCursor()
        return self._existente

    def _pasta_do_desenho(self, numero: str, pasta: Path | None = None) -> Path:
        from desenho_paletes.servicos import pasta_marcenaria as marcenaria

        return pasta or marcenaria.pasta_do_cliente(
            marcenaria.raiz(self._pasta_dados or Path.cwd()), numero)

    def conferir_revisoes(self, abrir: bool = True, pasta: Path | None = None):
        """Abre a tabela de revisões lida do desenho anterior para a pessoa corrigir (OCR)."""
        from desenho_paletes.interface.revisoes import JanelaRevisoes

        numero = self.campos_carimbo["numero"].text().strip()
        try:
            letra = self.letra_da_revisao()
        except ValueError as erro:
            self.resultado_pdf.setObjectName("erro")
            self.resultado_pdf.setText(f"✖ {erro}")
            _mostrar_resultado(self.resultado_pdf)
            return None
        ex = None
        if numero:
            ex = self._anterior(self._pasta_do_desenho(numero, pasta), numero, letra)
        if ex is None:
            self.resultado_pdf.setObjectName("erro")
            self.resultado_pdf.setText("✖ Não achei na pasta o desenho anterior desse número.")
            _mostrar_resultado(self.resultado_pdf)
            return None
        janela = JanelaRevisoes(self, ex.revisoes)
        if abrir and janela.exec():
            ex.revisoes = janela.revisoes
        return janela

    # ---------- PDF (GERAR DESENHO) ----------
    def _numero_pelo_produto(self, texto: str) -> None:
        from desenho_paletes.servicos.pasta_marcenaria import numero_do_desenho

        campo = self.campos_carimbo["numero"]
        if campo.text().strip() not in ("", self._numero_automatico):
            return  # a pessoa escreveu outro número: respeita
        self._numero_automatico = numero_do_desenho(texto) or ""
        campo.setText(self._numero_automatico)

    def gerar_desenho(self, pasta: Path | None = None, confirmar=None) -> Path | None:
        """GERAR DESENHO: monta o PDF, **mostra a prévia** e só salva na pasta da marcenaria
        se a pessoa clicar em SALVAR NA PASTA (pedido do usuário, 2026-12-07). Então a revisão
        anterior vai para OBSOLETO e a rede aprende. ``confirmar(pdf, destino) -> bool``
        troca a janela de prévia (testes)."""
        import shutil
        import tempfile

        from desenho_paletes.desenho.gerar_pdf import Carimbo, gerar_pdf
        from desenho_paletes.servicos import embalagem as fechamento
        from desenho_paletes.servicos import pasta_marcenaria as marcenaria
        from desenho_paletes.servicos.revisao import nome_do_arquivo

        if not self.proposta:
            return None
        dados = {k: c.text().strip() for k, c in self.campos_carimbo.items()}
        faltando = [n for k, n in (("numero", "Nº do desenho"), ("aprovador", "Aprovado por"))
                    if not dados[k]]
        if faltando:
            self.resultado_pdf.setObjectName("erro")
            self.resultado_pdf.setText("✖ Falta preencher: " + ", ".join(faltando))
            _mostrar_resultado(self.resultado_pdf)
            return None
        destino = None
        try:
            letra = self.letra_da_revisao()
            revisando = self.check_revisao.isChecked()
            # pasta do cliente na pasta da marcenaria (em teste: cópia em dados/)
            onde = self._pasta_do_desenho(dados["numero"], pasta)
            ex = self._anterior(onde, dados["numero"], letra) if revisando else None
            descricao = dados["descricao"] or (
                "Adequado conforme novas dimensões" if revisando else "Emissão inicial")
            cb = Carimbo(numero=dados["numero"], produto=dados["produto"], cliente=dados["cliente"],
                         desenhista=DESENHISTA, aprovador=dados["aprovador"],
                         revisao=letra, descricao_revisao=descricao,
                         anteriores=list(ex.revisoes) if ex else [])
            raiz = self._pasta_dados or Path.cwd()
            pr = self.proposta
            # palete fechado: sempre desenhado a partir da proposta (usuário, 2026-12-11: o exemplo
            # copiado do ZWCAD saía com 6 a 8 pilhas quando o pedido era de 1); do banco de
            # embalagens só vêm as quantidades (fitas, cantoneiras, protetores)
            madeiras = fechamento.madeiras_do_palete(
                sum(p.tipo == "cima" for p in pr.pecas), sum(p.tipo == "baixo" for p in pr.pecas),
                pr.comprimento, pr.largura)
            sug = fechamento.sugerir(raiz, pr.comprimento, pr.largura, madeiras)
            final = onde / nome_do_arquivo(dados["numero"], letra)
            previa = gerar_pdf(pr, Path(tempfile.mkdtemp(prefix="previa_palete_")) / final.name,
                               cb, raiz / "logo_mg_escuro.png", None, sug.embalagem)
            if not (confirmar or self._ver_previa)(previa, final):
                self.resultado_pdf.setObjectName("dica")
                self.resultado_pdf.setText("Desenho não salvo: voltou para corrigir.")
                _mostrar_resultado(self.resultado_pdf)
                return None
            onde.mkdir(parents=True, exist_ok=True)
            # a revisão anterior vai para OBSOLETO, como nas pastas da empresa
            movidos = marcenaria.mover_anteriores(onde, dados["numero"], letra)
            destino = Path(shutil.copy2(previa, final))
            # aprovado: a embalagem dele entra no "banco" para os próximos
            fechamento.registrar_aprovada(raiz, pr.comprimento, pr.largura, sug, destino.stem)
        except Exception as erro:  # pasta sem permissão, PDF aberto no leitor…
            self.resultado_pdf.setObjectName("erro")
            self.resultado_pdf.setText(f"✖ Não salvou: {erro}")
            destino = None
        else:
            self.resultado_pdf.setObjectName("ok")
            self.resultado_pdf.setText(
                f"✔ Salvo em: {destino}"
                + (f" (a revisão anterior foi para {marcenaria.OBSOLETO})" if movidos else "")
                + self._aprender(destino.stem))
            self.resultado_pdf.setToolTip(str(destino))
        _mostrar_resultado(self.resultado_pdf)
        return destino

    def _ver_previa(self, pdf: Path, destino: Path) -> bool:
        from desenho_paletes.interface.previa import JanelaPrevia

        janela = JanelaPrevia(pdf, destino, self)
        janela.setWindowState(Qt.WindowState.WindowMaximized)
        return bool(janela.exec())

    # ---------- conversa com a IA (Ollama) ----------
    def _cliente(self):
        if self._cliente_ia is None:
            from desenho_paletes.servicos.conversa import MODELO_PADRAO, ClienteOllama

            arquivo = (self._pasta_dados or Path.cwd()) / "ia_modelo.txt"  # trocar o modelo
            nome = arquivo.read_text(encoding="utf-8").strip() if arquivo.exists() else ""
            self._cliente_ia = ClienteOllama(nome or MODELO_PADRAO)
        return self._cliente_ia

    def _escrever(self, quem: str, texto: str) -> None:
        """Uma fala na conversa: Você = balão à direita; IA = balão à esquerda."""
        from PySide6.QtCore import QTimer

        self._vazio_ia.hide()
        self._textos_conversa.append(f"{quem}: {texto}")
        bloco = QVBoxLayout()
        bloco.setSpacing(1)
        if quem == "Programa":
            fala = QLabel(f"Programa: {texto}")
            fala.setObjectName("fala_programa")
            fala.setWordWrap(True)
            fala.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bloco.addWidget(fala)
        else:
            pessoa = quem == "Você"
            lado = Qt.AlignmentFlag.AlignRight if pessoa else Qt.AlignmentFlag.AlignLeft
            nome = QLabel(quem)
            nome.setObjectName("quem")
            bloco.addWidget(nome, 0, lado)
            balao = QLabel(texto)
            balao.setObjectName("balao_pessoa" if pessoa else "balao_ia")
            balao.setWordWrap(True)
            balao.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            linha = QHBoxLayout()
            if pessoa:  # quem escreve fica à direita, como nos aplicativos de mensagem
                linha.addStretch(1)
            linha.addWidget(balao, 4)
            if not pessoa:
                linha.addStretch(1)
            bloco.addLayout(linha)
        self._falas.insertLayout(self._falas.count() - 1, bloco)  # antes do espaço do fim
        barra = self.historico_ia.verticalScrollBar()
        QTimer.singleShot(0, lambda: barra.setValue(barra.maximum()))  # rola até a última

    def texto_da_conversa(self) -> str:
        """A conversa toda em texto (para conferir nos testes)."""
        return "\n".join(self._textos_conversa)

    def enviar_para_ia(self, texto: str | None = None, em_segundo_plano: bool = True) -> None:
        """Manda a frase para a IA. Em segundo plano a tela não congela enquanto ela pensa."""
        texto = (texto if texto is not None else self.campo_ia.text()).strip()
        if not texto or not self.botao_ia.isEnabled():
            return
        from desenho_paletes.servicos.conversa import montar_mensagens

        self.campo_ia.clear()
        self._conversa.append(("pessoa", texto))
        self._escrever("Você", texto)
        regras = self._repo.listar() if self._repo is not None else []
        mensagens = montar_mensagens(self._conversa, self.proposta, regras)
        cliente = self._cliente()
        self.botao_ia.setEnabled(False)
        self.status_ia.setObjectName("dica")
        self.status_ia.setText("A IA está pensando")
        _mostrar_resultado(self.status_ia)
        self.rodinha_ia.girar()

        def trabalhar():
            try:
                self._sinais_ia.respondeu.emit(cliente.conversar(mensagens))
            except Exception as erro:  # Ollama fora do ar, modelo não baixado, demorou demais
                self._sinais_ia.falhou.emit(str(erro))

        if em_segundo_plano:
            import threading

            threading.Thread(target=trabalhar, daemon=True).start()
        else:
            trabalhar()

    def _retrato(self):
        """O palete da tela (para saber se a resposta da IA mudou alguma coisa)."""
        pr = self.proposta
        return None if pr is None else (pr.largura, pr.comprimento, pr.lista, pr.pecas)

    def aquecer_ia(self) -> None:
        """Ao abrir o programa, carrega a IA em segundo plano: a 1ª pergunta não espera o
        modelo subir para a memória (~1 min neste PC). Sem Ollama, não faz nada."""
        import threading

        regras = self._repo.listar() if self._repo is not None else []
        cliente = self._cliente()

        def trabalhar():
            try:
                cliente.aquecer(regras)
            except Exception:  # Ollama fora do ar: a conversa avisa quando a pessoa usar
                pass

        threading.Thread(target=trabalhar, daemon=True).start()

    def _ia_falhou(self, erro: str) -> None:
        self.rodinha_ia.parar()
        self.botao_ia.setEnabled(True)
        self._conversa.pop()  # a pergunta não teve resposta: pode mandar de novo
        self.status_ia.setObjectName("erro")
        self.status_ia.setText(f"✖ {erro}")
        _mostrar_resultado(self.status_ia)

    def _ia_respondeu(self, resposta) -> None:
        self.rodinha_ia.parar()
        self.botao_ia.setEnabled(True)
        self.status_ia.hide()
        self._conversa.append(("ia", resposta.texto))
        self._escrever("IA", resposta.texto)
        antes = self._retrato()
        feito = []
        # 1º as medidas que a pessoa pediu para trocar ("comprimento de 1300 para 1200")
        nomes = {chave: rotulo.split(" (")[0].lower() for chave, rotulo, _, _ in CAMPOS}
        for campo, valor in resposta.medidas.items():
            atual = self.campos[campo].text().strip()
            try:
                igual = numero_br(atual) == valor
            except ValueError:
                igual = False
            if not igual:
                self.campos[campo].setText(str(valor) if isinstance(valor, int) else _mm(valor))
                feito.append(f"{nomes[campo]} {atual or '(vazio)'} → {self.campos[campo].text()}")
        if feito:
            try:
                self._pedido = self._ler()
            except ValueError as erro:
                self._escrever("Programa", f"não deu para refazer: {erro}")
                return
        # 2º os ajustes (+/− madeira, +/− reforço, juntas), somados aos que já havia
        if resposta.madeiras or resposta.reforco or resposta.juntas is not None:
            a = self.ajustes
            self.ajustes = Ajustes(
                a.madeiras + resposta.madeiras, a.reforco + resposta.reforco,
                a.juntas if resposta.juntas is None else resposta.juntas,
                a.madeiras_baixo)
            self.botao_juntas.blockSignals(True)
            self.botao_juntas.setChecked(self.ajustes.juntas)
            self.botao_juntas.blockSignals(False)
            feitos = Ajustes(resposta.madeiras, resposta.reforco, bool(resposta.juntas))
            feito.append(feitos.texto() or "uma madeira no meio entre pilhas")
        if feito and self._pedido is not None:
            self._propor()
        # a linha do programa diz o que mudou DE VERDADE (a IA às vezes diz que fez e não fez)
        if self._pedido is not None and self._retrato() != antes:
            self._escrever("Programa", f"proposta refeita ({'; '.join(feito)}).")
        elif feito or resposta.tem_ajuste():
            self._escrever("Programa", "nada mudou no palete (já estava assim ou no limite).")
        if resposta.regra:
            self._regra_sugerida = resposta.regra
            r = resposta.regra
            # o "por quê" fica na dica do mouse (a coluna da direita é curta); vai inteiro
            # para o manual quando a pessoa aprova
            self.texto_regra.setText(f"Regra sugerida pela IA: {r['titulo']}\n{r['regra']}")
            self.texto_regra.setToolTip(f"Por quê: {r['motivo']}" if r["motivo"] else "")
            self.botao_aprovar_regra.setEnabled(self._repo is not None)
            self.caixa_regra.show()

    def aprovar_regra_sugerida(self) -> None:
        """A pessoa aprovou: a regra entra no manual (a IA nunca grava sozinha)."""
        import getpass
        from datetime import datetime

        r = self._regra_sugerida
        if not r or self._repo is None:
            return
        quem = getpass.getuser()
        conversa = " / ".join(t for q, t in self._conversa if q == "pessoa")
        try:
            regra = self._repo.criar(
                quem, r["titulo"], r["regra"], motivo=r["motivo"],
                exemplo=f'Da conversa: "{conversa}"',
                origem=f"Conversa com a IA, aprovada por {quem} em {datetime.now():%d/%m/%Y}"
                       + (f" — {r['tipo']}" if r["tipo"] else ""))
        except Exception as erro:  # banco ocupado…
            self.status_ia.setObjectName("erro")
            self.status_ia.setText(f"✖ Não salvou a regra: {erro}")
            _mostrar_resultado(self.status_ia)
            return
        self._descartar_regra()
        self._escrever("Programa", f"regra nº {regra.id} salva no manual.")
        if self._ao_criar_regra:
            self._ao_criar_regra()

    def _descartar_regra(self) -> None:
        self._regra_sugerida = None
        self.caixa_regra.hide()

    # ---------- lição ----------
    def registrar_licao(self, abrir: bool = True):
        """Abre a janela "Registrar lição" (abrir=False devolve a janela sem mostrar: testes)."""
        from desenho_paletes.interface.licao import JanelaLicao

        janela = JanelaLicao(self, self.proposta, self._gravar_licao)
        if not abrir:
            return janela
        if janela.exec() and janela.mensagem:
            self.mostrar_licao_salva(janela.mensagem)
        return janela

    def mostrar_licao_salva(self, texto: str) -> None:
        self.resultado_licao.setText(texto)
        _mostrar_resultado(self.resultado_licao)

    def _gravar_licao(self, licao, corrigir: bool) -> str:
        import getpass

        from desenho_paletes.servicos.licao import registrar_licao

        original = None
        if corrigir:
            original = propor(self._pedido, self._modelo)  # o que o programa tinha proposto
        regra = registrar_licao(self._repo, self._pasta_dados or Path.cwd(), licao,
                                getpass.getuser(), self.proposta if corrigir else None, original)
        if self._ao_criar_regra:
            self._ao_criar_regra()
        texto = f"✔ Lição salva como regra nº {regra.id} no manual"
        return texto + (self._retreinar() if corrigir else ".")

    def _retreinar(self) -> str:
        from PySide6.QtWidgets import QApplication

        from desenho_paletes.rede.modelo import carregar
        from desenho_paletes.servicos import aprendizado

        pasta = self._pasta_dados or Path.cwd()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            desenhos, aprovados = aprendizado.retreinar(pasta)
            self._modelo = carregar(pasta / aprendizado.MODELO)
        except Exception as erro:
            return f" — guardado como exemplo; a rede não retreinou: {erro}"
        finally:
            QApplication.restoreOverrideCursor()
        self._mostrar_origem()
        return (f" — guardado como exemplo; rede retreinada com {desenhos} desenhos + "
                f"{aprovados} aprovados.")

    def _aprender(self, arquivo: str) -> str:
        """Palete aprovado vira exemplo e a rede é retreinada (segundos). Devolve o texto
        que vai junto do ✔; um erro aqui nunca desfaz o desenho já gerado."""
        import getpass

        from desenho_paletes.servicos import aprendizado

        try:
            aprendizado.registrar(self._pasta_dados or Path.cwd(), self.proposta, arquivo,
                                  getpass.getuser())
        except Exception as erro:  # aprovados.csv aberto no Excel…
            return f" — ✖ não guardou como exemplo: {erro}"
        return self._retreinar()

class _SinaisIA(QObject):
    """Leva a resposta da IA (que chega noutra thread) de volta para a tela."""

    respondeu = Signal(object)
    falhou = Signal(str)


def _mostrar_resultado(rotulo: QLabel) -> None:
    rotulo.style().unpolish(rotulo)
    rotulo.style().polish(rotulo)
    rotulo.show()
