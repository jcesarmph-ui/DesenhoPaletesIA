import pytest

from desenho_paletes.dados.repositorio import ConflitoDeEdicao, RepositorioRegras


@pytest.fixture
def repo(tmp_path):
    r = RepositorioRegras(tmp_path / "regras.db")
    yield r
    r.fechar()


def test_criar_e_obter(repo):
    r = repo.criar("ana", "Regra fictícia", "Texto da regra", motivo="porque sim")
    assert r.versao == 1 and r.criada_por == "ana" and r.ativa and not r.excluida
    assert repo.obter(r.id).motivo == "porque sim"


def test_criar_exige_titulo_e_texto(repo):
    with pytest.raises(ValueError):
        repo.criar("ana", " ", "x")


def test_salvar_sobe_versao_e_guarda_quem(repo):
    r = repo.criar("ana", "T", "R")
    nova = repo.salvar("beto", r.id, 1, motivo="agora tem motivo")
    assert nova.versao == 2 and nova.salva_por == "beto" and nova.criada_por == "ana"
    assert nova.titulo == "T"


def test_conflito_quando_versao_antiga(repo):
    r = repo.criar("ana", "T", "R")
    repo.salvar("beto", r.id, 1, titulo="do Beto")
    with pytest.raises(ConflitoDeEdicao) as erro:
        repo.salvar("ana", r.id, 1, titulo="da Ana")
    assert erro.value.atual.titulo == "do Beto"
    por_cima = repo.salvar("ana", r.id, 1, por_cima=True, titulo="da Ana")
    assert por_cima.titulo == "da Ana" and por_cima.versao == 3


def test_lixeira_restaurar_e_excluir_de_vez(repo):
    r = repo.criar("ana", "T", "R")
    repo.excluir("ana", r.id)
    assert repo.listar() == [] and len(repo.listar(lixeira=True)) == 1
    repo.restaurar("ana", r.id)
    assert len(repo.listar()) == 1
    repo.excluir_de_vez(r.id)  # não está na Lixeira: nada acontece
    assert len(repo.listar()) == 1
    repo.excluir("ana", r.id)
    repo.excluir_de_vez(r.id)
    with pytest.raises(KeyError):
        repo.obter(r.id)


def test_busca(repo):
    repo.criar("ana", "Pés", "três pés")
    repo.criar("ana", "Garfo", "entrada do garfo")
    assert [r.titulo for r in repo.listar(busca="garfo")] == ["Garfo"]


def test_campo_invalido(repo):
    r = repo.criar("ana", "T", "R")
    with pytest.raises(ValueError):
        repo.salvar("ana", r.id, 1, cor="azul")
