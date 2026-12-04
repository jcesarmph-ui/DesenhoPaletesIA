"""Testes de "Registrar lição" (pedidos fictícios, banco temporário)."""

import pytest

from desenho_paletes.base.gerador import Pedido
from desenho_paletes.dados.repositorio import RepositorioRegras
from desenho_paletes.servicos import aprendizado
from desenho_paletes.servicos.licao import Licao, ler_licoes, registrar_licao
from desenho_paletes.servicos.proposta import Ajustes, propor


@pytest.fixture
def repo(tmp_path):
    r = RepositorioRegras(tmp_path / "regras.db")
    yield r
    r.fechar()


PEDIDO = Pedido(esp=1.0, larg=1000, comp=2000, pedido_kg=1000)


def test_licao_so_como_regra(repo, tmp_path):
    licao = Licao("Fez barriga", "Chapa fina pede vão menor", "Chapa até 0,6 mm: vão até 265.",
                  "A chapa de 0,60 fez barriga no vão de 265.", "50-99-0001")
    regra = registrar_licao(repo, tmp_path, licao, "fulano")
    assert regra.titulo == "Chapa fina pede vão menor"
    assert regra.origem.startswith("Lição registrada por fulano em ")
    assert regra.origem.endswith("— Fez barriga")
    assert "50-99-0001" in regra.exemplo
    assert ler_licoes(tmp_path) == [] and aprendizado.ler_aprovados(tmp_path) == []


def test_licao_com_correcao_vira_exemplo(repo, tmp_path):
    original = propor(PEDIDO)
    correcao = propor(PEDIDO, ajustes=Ajustes(madeiras=1, reforco=2))
    licao = Licao("Quebrou", "Palete de 1 t com 2000 leva reforço", "Pôr reforço.", "Quebrou.")
    regra = registrar_licao(repo, tmp_path, licao, "fulano", correcao, original)
    assert "O programa tinha proposto: 3 × 2000 madeira de cima" in regra.exemplo
    assert "Correção: 4 × 2000 madeira de cima" in regra.exemplo
    assert "ajustes: madeiras +1; reforço +2" in regra.exemplo
    [aprovado] = aprendizado.ler_aprovados(tmp_path)
    assert aprovado["arquivo"] == f"lição {regra.id}" and aprovado["tem_reforco"] == "1"
    [anotada] = ler_licoes(tmp_path)
    assert anotada["tipo"] == "Quebrou" and anotada["regra_id"] == str(regra.id)
    assert anotada["correcao"].startswith("4 × 2000")


def test_licao_invalida(repo, tmp_path):
    with pytest.raises(ValueError):
        registrar_licao(repo, tmp_path, Licao("Pegou fogo", "t", "r"), "fulano")
    with pytest.raises(ValueError):  # título e regra obrigatórios (o repositório confere)
        registrar_licao(repo, tmp_path, Licao("Quebrou", "", ""), "fulano")
