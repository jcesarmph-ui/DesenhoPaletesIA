"""Pasta da marcenaria (fictícia): nº do desenho, pasta do cliente e revisão para OBSOLETO."""

from desenho_paletes.servicos import pasta_marcenaria as m


def test_numero_do_desenho_pelo_codigo_do_item():
    assert m.numero_do_desenho("99-1124 (BLK000087)") == "50-99-1124"
    assert m.numero_do_desenho("30-77") == "50-30-0077"
    assert m.numero_do_desenho("06 - 4") == "50-06-0004"
    assert m.numero_do_desenho("sem código") is None


def test_pasta_do_cliente(tmp_path):
    (tmp_path / "50-30-XXXX Cliente Grande").mkdir()
    (tmp_path / "50-99-XXXX Diversos").mkdir()
    assert m.pasta_do_cliente(tmp_path, "50-30-1570").name == "50-30-XXXX Cliente Grande"
    assert m.pasta_do_cliente(tmp_path, "50-99-0001").name == "50-99-XXXX Diversos"
    assert m.pasta_do_cliente(tmp_path, "50-41-0001").name == "50-41-XXXX"  # cliente novo


def test_raiz_local_ou_configurada(tmp_path):
    assert m.raiz(tmp_path) == tmp_path / "desenhos_gerados"
    (tmp_path / "pasta_marcenaria.txt").write_text(str(tmp_path / "rede"), encoding="utf-8")
    assert m.raiz(tmp_path) == tmp_path / "rede"


def test_revisao_anterior_vai_para_obsoleto(tmp_path):
    for nome in ("50-30-0226.pdf", "50-30-0226  rev B.pdf", "50-30-0226 rev C.pdf",
                 "50-30-1226.pdf", "50-30-0226 rev C.pdf.bak"):
        (tmp_path / nome).write_text("x")
    (tmp_path / "OBSOLETO").mkdir()
    (tmp_path / "OBSOLETO" / "50-30-0226.pdf").write_text("antigo")  # já tinha: não apaga
    movidos = m.mover_anteriores(tmp_path, "50-30-0226", "C")
    assert sorted(p.name for p in movidos) == ["50-30-0226  rev B.pdf", "50-30-0226 (2).pdf"]
    ficou = sorted(p.name for p in tmp_path.iterdir() if p.is_file())
    assert ficou == ["50-30-0226 rev C.pdf", "50-30-0226 rev C.pdf.bak", "50-30-1226.pdf"]
    assert (tmp_path / "OBSOLETO" / "50-30-0226.pdf").read_text() == "antigo"
