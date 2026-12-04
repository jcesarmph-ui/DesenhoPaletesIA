"""Visual "Prancheta azul": Consolas, cantos quase retos, azul de projeto (escuro e claro).

Vermelho só no botão principal e nos erros; amarelo em todo aviso; verde no que está certo.
"""

from __future__ import annotations

TEMAS = {
    "escuro": {
        "fundo": "#0b1a2b", "caixa": "#10253c", "campo": "#0b1a2b", "borda": "#2f5b8a",
        "texto": "#dbeafe", "destaque": "#5fb4ff", "selecao": "#1b3a5c", "dica": "#8fa8c4",
        "aviso_texto": "#000000", "erro": "#ef5350", "ok": "#43a047",
        "balao_pessoa": "#1b3a5c", "balao_ia": "#123d33", "balao_ia_borda": "#2e8a6e",
    },
    "claro": {
        "fundo": "#e8eef5", "caixa": "#f7fafd", "campo": "#ffffff", "borda": "#2b4a6b",
        "texto": "#0d2238", "destaque": "#1769aa", "selecao": "#cfe0f1", "dica": "#4a6580",
        "aviso_texto": "#000000", "erro": "#c62828", "ok": "#2e7d32",
        "balao_pessoa": "#cfe0f1", "balao_ia": "#d7efe6", "balao_ia_borda": "#2e8a6e",
    },
}

AVISO_FUNDO = "#ffd54f"
BOTAO_PRINCIPAL = "#c62828"
BOTAO_PRINCIPAL_HOVER = "#e53935"


def folha_de_estilo(tema: str) -> str:
    t = TEMAS[tema]
    return f"""
* {{ font-family: Consolas, monospace; font-size: 13pt; }}
QMainWindow, QWidget#raiz, QDialog, QMessageBox {{ background: {t['fundo']}; color: {t['texto']}; }}
QLabel {{ color: {t['texto']}; background: transparent; }}
QLabel#titulo {{ font-size: 22pt; font-weight: bold; letter-spacing: 2px; }}
QLabel#versao {{ color: {t['dica']}; font-size: 11pt; }}
QLabel#modo {{ background: #000000; color: #ffffff; font-size: 10pt; padding: 2px 8px; }}
QLabel#rotulo {{ font-size: 10pt; color: {t['dica']}; letter-spacing: 1px; }}
QLabel#dica {{ color: {t['dica']}; font-style: italic; font-size: 11pt; }}
QLabel#aviso {{ background: {AVISO_FUNDO}; color: {t['aviso_texto']}; padding: 6px 10px;
  border-radius: 2px; }}
QLabel#erro {{ color: {t['erro']}; }}
QLabel#ok {{ color: {t['ok']}; font-weight: bold; }}
QGroupBox {{ background: {t['caixa']}; border: 1px solid {t['borda']}; border-radius: 2px;
  margin-top: 14px; padding: 10px; font-weight: bold; color: {t['destaque']}; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 6px; }}
QLineEdit, QPlainTextEdit {{ background: {t['campo']}; color: {t['texto']};
  border: 1px solid {t['borda']}; border-radius: 2px; padding: 6px;
  selection-background-color: {t['selecao']}; selection-color: {t['texto']}; }}
QLineEdit:focus, QPlainTextEdit:focus {{ border: 1px solid {t['destaque']}; }}
QLineEdit:read-only, QPlainTextEdit:read-only {{ color: {t['dica']}; }}
QScrollArea#conversa {{ background: {t['campo']}; border: 1px solid {t['borda']};
  border-radius: 2px; }}
QWidget#conversa_dentro {{ background: {t['campo']}; }}
QLabel#balao_pessoa {{ background: {t['balao_pessoa']}; color: {t['texto']};
  border: 1px solid {t['borda']}; border-radius: 10px; border-top-left-radius: 2px;
  padding: 7px 11px; }}
QLabel#balao_ia {{ background: {t['balao_ia']}; color: {t['texto']};
  border: 1px solid {t['balao_ia_borda']}; border-radius: 10px; border-top-right-radius: 2px;
  padding: 7px 11px; }}
QLabel#quem {{ color: {t['dica']}; font-size: 9pt; }}
QLabel#fala_programa {{ color: {t['dica']}; font-style: italic; font-size: 10pt; }}
QListWidget {{ background: {t['caixa']}; border: none; outline: 0; }}
QListWidget::item {{ padding: 8px 10px; margin-bottom: 6px; border: 1px solid transparent;
  border-radius: 2px; color: {t['texto']}; }}
QListWidget::item:hover {{ background: {t['campo']}; border: 1px solid {t['destaque']}; }}
QListWidget::item:selected {{ background: {t['selecao']}; border: 1px solid {t['destaque']};
  color: {t['texto']}; }}
QPushButton {{ background: transparent; color: {t['texto']}; border: 1px solid {t['borda']};
  border-radius: 2px; padding: 8px 14px; }}
QPushButton:hover {{ border: 1px solid {t['destaque']}; background: {t['selecao']}; }}
QPushButton:pressed {{ padding-top: 10px; padding-bottom: 6px; }}
QPushButton:checked {{ background: {t['selecao']}; color: {t['destaque']};
  border: 2px solid {t['destaque']}; font-weight: bold; }}
QPushButton:disabled {{ color: {t['dica']}; border: 1px solid {t['dica']}; }}
QPushButton#principal {{ background: {BOTAO_PRINCIPAL}; color: #ffffff; border: none;
  font-size: 16pt; font-weight: bold; padding: 10px 22px; }}
QPushButton#principal:hover {{ background: {BOTAO_PRINCIPAL_HOVER}; }}
QPushButton#principal:disabled {{ background: {t['dica']}; color: {t['fundo']}; }}
QTabWidget::pane {{ border: none; top: -1px; }}
QTabBar::tab {{ background: transparent; color: {t['dica']}; border: 1px solid {t['borda']};
  border-bottom: none; padding: 8px 22px; margin-right: 4px; border-radius: 2px; }}
QTabBar::tab:selected {{ background: {t['caixa']}; color: {t['destaque']}; font-weight: bold; }}
QTabBar::tab:hover {{ color: {t['texto']}; border: 1px solid {t['destaque']};
  border-bottom: none; }}
QCheckBox {{ color: {t['texto']}; spacing: 8px; }}
QToolTip {{ background: {t['caixa']}; color: {t['texto']}; border: 1px solid {t['destaque']}; }}
QScrollBar:vertical {{ background: {t['caixa']}; width: 12px; }}
QScrollBar::handle:vertical {{ background: {t['borda']}; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
"""
