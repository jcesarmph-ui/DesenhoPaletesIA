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


def test_salvar_dxf_mostra_ok_e_erro(painel, tmp_path):
    assert not painel.botao_dxf.isEnabled()  # sem proposta, nada para salvar
    _preencher(painel, esp="1,0", larg="1000", comp="2000", pedido_kg="1000")
    painel.calcular()
    assert painel.botao_dxf.isEnabled()
    destino = tmp_path / "saida" / "palete.dxf"
    assert painel.salvar_dxf(destino) and destino.exists()
    assert painel.resultado_dxf.text().startswith("✔")
    assert not painel.salvar_dxf(tmp_path)  # uma pasta não é arquivo: não salva
    assert painel.resultado_dxf.text().startswith("✖")


def test_gerar_desenho_pdf(painel, tmp_path):
    import pymupdf

    for k, v in dict(esp="1,90", larg="1200", comp="2242", pedido_kg="1000").items():
        painel.campos[k].setText(v)
    painel.calcular()
    assert painel.gerar_desenho(tmp_path) is None  # sem nº do desenho e sem aprovador
    assert painel.resultado_pdf.objectName() == "erro"
    assert "Nº do desenho" in painel.resultado_pdf.text()
    painel.campos_carimbo["numero"].setText("50-99-0001")
    painel.campos_carimbo["aprovador"].setText("Fulano")
    destino = painel.gerar_desenho(tmp_path)
    assert destino == tmp_path / "50-99-0001.pdf" and painel.resultado_pdf.objectName() == "ok"
    texto = pymupdf.open(destino)[0].get_text()
    for esperado in ("50-99-0001", "Fulano", "3 PEÇAS COM 2242mm", "1,90 x 1200 x 2242",
                     "Madeira - Pinus 65 x 65 com cava", "Embalagem:"):
        assert esperado in texto


def test_corrigir_palete_existente(painel, tmp_path):
    from desenho_paletes.base.gerador import Pedido
    from desenho_paletes.desenho.gerar_pdf import Carimbo, gerar_pdf
    from desenho_paletes.servicos.proposta import propor

    antigo = gerar_pdf(propor(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000)),
                       tmp_path / "50-99-0002.pdf", Carimbo(numero="50-99-0002"))
    assert painel.abrir_para_corrigir(antigo)
    assert numero_br(painel.campos["comp"].text()) == 2000  # aparece "2.000"
    assert painel.campos_carimbo["numero"].text() == "50-99-0002"
    assert "rev B" in painel.info_revisao.text()
    painel.campos["comp"].setText("2150")  # a dimensão do item mudou
    painel.campos["pedido_kg"].setText("1000")
    painel.calcular()
    painel.campos_carimbo["aprovador"].setText("Beltrano")
    destino = painel.gerar_desenho(tmp_path / "saida")
    assert destino.name == "50-99-0002 rev B.pdf"
    painel.palete_novo()
    assert painel.info_revisao.isHidden() and painel.campos_carimbo["numero"].text() == ""


def test_botoes_de_ajuste(painel):
    assert not painel.botoes_ajuste["mais_madeira"].isEnabled()  # sem proposta
    _preencher(painel, esp="1,0", larg="400", comp="500", pedido_kg="800", pilhas="4")
    painel.calcular()
    assert not painel.botao_juntas.isHidden()  # 2 colunas de pilhas
    assert "3 × 1.000 mm — madeira de cima" in painel.lista.text()  # uma no meio
    painel.botao_juntas.setChecked(True)
    assert "4 × 1.000 mm — madeira de cima" in painel.lista.text()
    painel.botoes_ajuste["mais_reforco"].click()
    assert "reforço" in painel.lista.text()
    assert "duas juntas" in painel.info_ajustes.text()
    painel.botoes_ajuste["menos_reforco"].click()
    assert "reforço —" not in painel.lista.text()
    painel.calcular()  # PROPOR PALETE de novo: começa sem ajustes
    assert painel.info_ajustes.isHidden() and not painel.botao_juntas.isChecked()


def test_gerar_desenho_guarda_o_aprovado(painel, tmp_path):
    from desenho_paletes.servicos.aprendizado import ler_aprovados

    _preencher(painel, esp="1,0", larg="1000", comp="2000", pedido_kg="1000")
    painel.calcular()
    painel.botoes_ajuste["mais_madeira"].click()
    painel.campos_carimbo["numero"].setText("50-99-0003")
    painel.campos_carimbo["aprovador"].setText("Fulano")
    assert painel.gerar_desenho(tmp_path / "saida")
    assert "guardado como exemplo" in painel.resultado_pdf.text()
    [linha] = ler_aprovados(tmp_path)
    assert linha["arquivo"] == "50-99-0003" and linha["ajustes"] == "madeiras +1"
