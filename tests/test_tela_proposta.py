import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from desenho_paletes.interface.proposta import PainelProposta, numero_br  # noqa: E402


@pytest.fixture
def painel(tmp_path):
    app = QApplication.instance() or QApplication([])
    p = PainelProposta("escuro", tmp_path)  # pasta sem rede treinada: só regras
    yield p
    p.close()
    del app


def test_numero_br():
    assert numero_br("1,50") == 1.5
    assert numero_br("1.200") == 1200
    assert numero_br("2.500,5") == 2500.5
    assert numero_br("1.5") == 1.5
    with pytest.raises(ValueError):
        numero_br("abc")


def _preencher(painel, **valores):
    for chave, valor in valores.items():
        painel.campos[chave].setText(valor)


def test_proposta_aparece_na_tela(painel):
    _preencher(painel, esp="1,0", larg="1.000", comp="2000", pedido_kg="1000")
    painel.calcular()
    assert painel.erro.isHidden()
    assert painel._valores["tamanho"].text() == "1.000 × 2.000 mm"
    assert painel._valores["chapas"].text() == "64"
    assert "3 × 2.000 mm — madeira de cima" in painel.lista.text()
    assert "só pelas regras" in painel.origem.text()


def test_erro_de_digitacao_aparece_em_vermelho(painel):
    _preencher(painel, esp="", larg="1000", comp="2000", pedido_kg="1000")
    painel.calcular()
    assert not painel.erro.isHidden()
    assert "Espessura" in painel.erro.text()
    assert painel.proposta is None
