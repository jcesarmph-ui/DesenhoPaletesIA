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
    # sem nº do desenho e sem aprovador
    assert painel.gerar_desenho(tmp_path, confirmar=lambda *_: True) is None
    assert painel.resultado_pdf.objectName() == "erro"
    assert "Nº do desenho" in painel.resultado_pdf.text()
    painel.campos_carimbo["numero"].setText("50-99-0001")
    painel.campos_carimbo["aprovador"].setText("Fulano")
    destino = painel.gerar_desenho(tmp_path, confirmar=lambda *_: True)
    assert destino == tmp_path / "50-99-0001.pdf" and painel.resultado_pdf.objectName() == "ok"
    texto = pymupdf.open(destino)[0].get_text()
    for esperado in ("50-99-0001", "Fulano", "3 PEÇAS COM 2242mm", "1,90 x 1200 x 2242",
                     "Madeira - Pinus 65 x 65 com cava", "Embalagem:"):
        assert esperado in texto


def test_revisao_de_palete(painel, tmp_path):
    import pymupdf

    from desenho_paletes.base.gerador import Pedido
    from desenho_paletes.desenho.gerar_pdf import Carimbo, gerar_pdf
    from desenho_paletes.servicos.proposta import propor

    pasta = tmp_path / "50-99-XXXX Diversos"
    pasta.mkdir()
    gerar_pdf(propor(Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000)),
              pasta / "50-99-0002.pdf", Carimbo(numero="50-99-0002"))
    # campo da letra só aparece com REVISÃO marcada
    assert painel.campo_letra.isHidden() and painel.botao_revisoes.isHidden()
    painel.check_revisao.setChecked(True)
    assert not painel.campo_letra.isHidden() and not painel.botao_revisoes.isHidden()
    painel.campos_carimbo["numero"].setText("50-99-0002")
    painel.campos_carimbo["aprovador"].setText("Beltrano")
    _preencher(painel, esp="1,0", larg="1000", comp="2150", pedido_kg="1000")
    painel.calcular()
    # sem a letra: não salva
    assert painel.gerar_desenho(pasta, confirmar=lambda *_: True) is None
    assert "letra da revisão" in painel.resultado_pdf.text()
    # a pessoa corrige a tabela lida do desenho anterior
    painel.campo_letra.setText("rev b")
    janela = painel.conferir_revisoes(abrir=False, pasta=pasta)
    assert janela.campos[0]["letra"].text() == "A"
    janela.campos[0]["descricao"].setText("Emissão   inicial  corrigida")
    janela.usar()
    painel._existente.revisoes = janela.revisoes
    destino = painel.gerar_desenho(pasta, confirmar=lambda *_: True)
    assert destino.name == "50-99-0002 rev B.pdf"
    assert (pasta / "OBSOLETO" / "50-99-0002.pdf").exists()  # a rev A foi para OBSOLETO
    assert not (pasta / "50-99-0002.pdf").exists()
    texto = pymupdf.open(destino)[0].get_text()
    assert "Emissão inicial corrigida" in texto
    assert "IA" in texto.split() and "Beltrano" in texto
    painel.check_revisao.setChecked(False)
    assert painel.campo_letra.isHidden() and painel.letra_da_revisao() == "A"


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
    assert painel.gerar_desenho(tmp_path / "saida", confirmar=lambda *_: True)
    assert "guardado como exemplo" in painel.resultado_pdf.text()
    [linha] = ler_aprovados(tmp_path)
    assert linha["arquivo"] == "50-99-0003" and linha["ajustes"] == "madeiras +1"


def test_janela_registrar_licao(tmp_path):
    from desenho_paletes.dados.repositorio import RepositorioRegras
    from desenho_paletes.servicos.aprendizado import ler_aprovados

    app = QApplication.instance() or QApplication([])
    repo = RepositorioRegras(tmp_path / "regras.db")
    avisado = []
    painel = PainelProposta("escuro", tmp_path, repo=repo, ao_criar_regra=lambda: avisado.append(1))
    assert not painel.botao_licao.isHidden()
    # sem proposta: só regra
    janela = painel.registrar_licao(abrir=False)
    assert janela.usar_correcao.isHidden()
    janela.salvar()
    assert "o que aconteceu, título, o que aprendemos" in janela.resultado.text()
    # com proposta ajustada: vira regra + exemplo
    _preencher(painel, esp="1,0", larg="1000", comp="2000", pedido_kg="1000")
    painel.calcular()
    janela = painel.registrar_licao(abrir=False)
    assert not janela.usar_correcao.isChecked()  # sem ajustes, não marca sozinho
    janela.usar_correcao.setChecked(True)
    janela.botoes_tipo["Quebrou"].setChecked(True)
    janela.titulo.setText("Palete quebrou")
    janela.regra.setPlainText("Pôr reforço")
    janela.salvar()
    assert "igual ao que o programa propôs" in janela.resultado.text()
    painel.botoes_ajuste["mais_reforco"].click()
    janela = painel.registrar_licao(abrir=False)
    assert janela.usar_correcao.isChecked()
    janela.botoes_tipo["Quebrou"].setChecked(True)
    janela.titulo.setText("Palete quebrou")
    janela.regra.setPlainText("Pôr reforço")
    janela.salvar()
    assert janela.result() == janela.DialogCode.Accepted
    assert janela.mensagem.startswith("✔ Lição salva como regra nº 1")
    assert avisado == [1] and repo.obter(1).titulo == "Palete quebrou"
    assert ler_aprovados(tmp_path)[0]["arquivo"] == "lição 1"
    painel.close()
    repo.fechar()
    del app


class IAFalsa:
    """Responde sempre a mesma coisa (sem Ollama): + reforço e uma regra sugerida."""

    modelo = "falsa"

    def __init__(self, erro=None):
        self.erro, self.mensagens = erro, None

    def conversar(self, mensagens):
        from desenho_paletes.servicos.conversa import interpretar

        self.mensagens = mensagens
        if self.erro:
            raise self.erro
        return interpretar({"resposta": "Pus mais reforço.", "madeiras": 0, "reforco": 1,
                            "juntas": "manter",
                            "regra": {"titulo": "Palete fraco leva reforço",
                                      "texto": "Pôr reforço.", "motivo": "Quebrou.",
                                      "problema": "Quebrou"}})


def test_conversa_com_a_ia_ajusta_e_sugere_regra(tmp_path):
    from desenho_paletes.dados.repositorio import RepositorioRegras

    app = QApplication.instance() or QApplication([])
    repo = RepositorioRegras(tmp_path / "regras.db")
    ia = IAFalsa()
    painel = PainelProposta("escuro", tmp_path, repo=repo, cliente_ia=ia)
    _preencher(painel, esp="1,0", larg="1000", comp="2000", pedido_kg="1000")
    painel.calcular()
    assert "reforço" not in painel.lista.text()
    painel.enviar_para_ia("esse palete quebrou", em_segundo_plano=False)
    app.processEvents()
    assert "1.000 kg" in ia.mensagens[-1]["content"] or "1000 kg" in ia.mensagens[-1]["content"]
    assert painel.rodinha_ia.isHidden()  # parou de girar quando a IA respondeu
    assert "Você: esse palete quebrou" in painel.texto_da_conversa()
    assert "IA: Pus mais reforço." in painel.texto_da_conversa()
    assert painel.ajustes.reforco == 1 and "reforço" in painel.lista.text()
    assert not painel.caixa_regra.isHidden()
    assert repo.listar() == []  # a IA nunca grava sozinha
    painel.aprovar_regra_sugerida()
    [regra] = repo.listar()
    assert regra.titulo == "Palete fraco leva reforço"
    assert regra.origem.startswith("Conversa com a IA, aprovada por ")
    assert "esse palete quebrou" in regra.exemplo and painel.caixa_regra.isHidden()
    painel.close()
    repo.fechar()
    del app


def test_conversa_com_ollama_fora_do_ar(painel):
    from desenho_paletes.servicos.conversa import OllamaIndisponivel

    painel._cliente_ia = IAFalsa(OllamaIndisponivel("O Ollama não está rodando"))
    painel.enviar_para_ia("oi", em_segundo_plano=False)
    QApplication.processEvents()
    assert painel.status_ia.text() == "✖ O Ollama não está rodando"
    assert painel.status_ia.objectName() == "erro" and painel.botao_ia.isEnabled()
    assert painel._conversa == []  # dá para mandar de novo


def test_numero_sai_do_produto_e_vai_para_a_pasta_do_cliente(painel, tmp_path):
    from desenho_paletes.servicos.pasta_marcenaria import raiz

    painel._pasta_dados = tmp_path
    for k, v in dict(esp="1,90", larg="1200", comp="2242", pedido_kg="1000").items():
        painel.campos[k].setText(v)
    painel.calcular()
    painel.campos_carimbo["produto"].textEdited.emit("30-1570")
    assert painel.campos_carimbo["numero"].text() == "50-30-1570"
    painel.campos_carimbo["aprovador"].setText("Fulano")
    destino = painel.gerar_desenho(confirmar=lambda *_: True)
    assert destino == raiz(tmp_path) / "50-30-XXXX" / "50-30-1570.pdf" and destino.exists()


def test_gerar_desenho_mostra_previa_e_so_salva_ao_confirmar(painel, tmp_path):
    """Voltar e corrigir: nada é salvo nem aprendido; SALVAR: vai para a pasta."""
    for k, v in dict(esp="1,90", larg="1200", comp="2242", pedido_kg="1000").items():
        painel.campos[k].setText(v)
    painel.calcular()
    painel.campos_carimbo["numero"].setText("50-99-0009")
    painel.campos_carimbo["aprovador"].setText("Fulano")
    vistos = []

    def voltar(pdf, destino):
        vistos.append((pdf.exists(), destino))
        return False

    assert painel.gerar_desenho(tmp_path / "saida", confirmar=voltar) is None
    assert vistos == [(True, tmp_path / "saida" / "50-99-0009.pdf")]
    assert not (tmp_path / "saida").exists()
    assert "não salvo" in painel.resultado_pdf.text()
    destino = painel.gerar_desenho(tmp_path / "saida", confirmar=lambda *_: True)
    assert destino.exists() and str(destino) in painel.resultado_pdf.text()


def test_ajuste_no_limite_fica_desligado(painel):
    """+ reforço com todos os vãos preenchidos não muda nada: botão desligado."""
    for k, v in dict(esp="1,90", larg="1200", comp="2242", pedido_kg="1000").items():
        painel.campos[k].setText(v)
    painel.calcular()
    for _ in range(30):  # sobe até o topo
        if not painel.botoes_ajuste["mais_reforco"].isEnabled():
            break
        painel.ajustar("reforco", 1)
    assert not painel.botoes_ajuste["mais_reforco"].isEnabled()
    assert "máximo" in painel.botoes_ajuste["mais_reforco"].toolTip()
    antes = painel.ajustes
    painel.ajustar("reforco", 1)  # clique "a mais" (atalho, teste): não conta
    assert painel.ajustes == antes
    assert painel.botoes_ajuste["menos_reforco"].isEnabled()


class IAQueMuda(IAFalsa):
    """Devolve a resposta pedida (para testar medidas e "disse que fez, mas não fez")."""

    def __init__(self, resposta):
        super().__init__()
        self.resposta = resposta

    def conversar(self, mensagens):
        from desenho_paletes.servicos.conversa import interpretar

        self.mensagens = mensagens
        return interpretar(self.resposta)


def test_ia_troca_a_medida_e_refaz_o_palete(painel):
    """Usuário (2026-12-07): pediu comprimento 1300 → 1200 e nada mudou. Agora a IA devolve a
    medida, o campo muda e o palete sai refeito, mantendo os ajustes já feitos."""
    _preencher(painel, esp="2,25", larg="1200", comp="1300", pedido_kg="1000")
    painel.calcular()
    painel.ajustar("reforco", 1)
    painel._cliente_ia = IAQueMuda({"resposta": "Troquei o comprimento.", "madeiras": 0,
                                    "reforco": 0, "juntas": "manter",
                                    "medidas": {"comprimento": 1200}})
    painel.enviar_para_ia("troca o comprimento de 1300 para 1200", em_segundo_plano=False)
    QApplication.processEvents()
    assert painel.campos["comp"].text() == "1.200" and painel._pedido.comp == 1200
    assert painel._valores["tamanho"].text().startswith("1.200 × 1.200")
    assert painel.ajustes.reforco == 1
    assert "comprimento da chapa 1300 → 1.200" in painel.texto_da_conversa()
    # a IA diz que fez, mas a medida já era essa: o programa conta a verdade
    painel.enviar_para_ia("troca o comprimento para 1200", em_segundo_plano=False)
    QApplication.processEvents()
    assert painel.texto_da_conversa().endswith(
        "nada mudou no palete (já estava assim ou no limite).")


def test_rodinha_gira_enquanto_a_ia_pensa(painel):
    painel._cliente_ia = IAFalsa()
    painel.enviar_para_ia("oi")  # em segundo plano: a resposta chega depois
    assert painel.rodinha_ia.girando() and painel.status_ia.text() == "A IA está pensando"
