import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from desenho_paletes.dados.repositorio import RepositorioRegras  # noqa: E402
from desenho_paletes.interface.janela import JanelaManual  # noqa: E402


@pytest.fixture
def janela(tmp_path):
    app = QApplication.instance() or QApplication([])
    repo = RepositorioRegras(tmp_path / "regras.db")
    j = JanelaManual(repo, tmp_path, usuario="teste")
    j._config.clear()
    yield j
    j.close()
    repo.fechar()
    del app


def test_salvar_regra_nova_aparece_na_lista(janela):
    janela._titulo.setText("Regra fictícia")
    janela._regra.setPlainText("Texto fictício")
    janela._salvar()
    assert janela._lista.count() == 1
    assert janela._aberta is not None and janela._aberta.versao == 1


def test_salvar_sem_titulo_avisa(janela):
    janela._salvar()
    assert not janela._aviso.isHidden()
    assert janela._lista.count() == 0


def test_lixeira_e_restaurar(janela):
    janela._titulo.setText("T")
    janela._regra.setPlainText("R")
    janela._salvar()
    janela._excluir()
    assert janela._lista.count() == 0
    janela._alternar_lixeira()
    assert janela._lista.count() == 1
    janela._clicou(janela._lista.item(0))
    janela._restaurar()
    assert janela._lista.count() == 0


def test_trocar_tema(janela):
    antes = janela._tema
    janela.trocar_tema()
    assert janela._tema != antes
