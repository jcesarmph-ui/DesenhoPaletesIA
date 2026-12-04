"""Testes da conversa com a IA local (sem Ollama de verdade: um servidor falso no próprio teste)."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from desenho_paletes.base.gerador import Pedido
from desenho_paletes.servicos.conversa import (
    ClienteOllama,
    OllamaIndisponivel,
    interpretar,
    montar_mensagens,
)
from desenho_paletes.servicos.proposta import Ajustes, propor

RESPOSTA = {"resposta": "Pus mais reforço.", "madeiras": 1, "reforco": 2, "juntas": "manter",
            "sugerir_regra": True, "regra_titulo": "Acima de 1 t leva reforço",
            "regra_texto": "Palete com mais de 1 t leva reforço.", "regra_motivo": "Quebrou.",
            "tipo_problema": "Quebrou"}


def test_interpretar_confere_o_que_a_ia_devolveu():
    r = interpretar(RESPOSTA)
    assert (r.madeiras, r.reforco, r.juntas) == (1, 2, None) and r.tem_ajuste()
    assert r.regra == {"titulo": "Acima de 1 t leva reforço",
                       "regra": "Palete com mais de 1 t leva reforço.", "motivo": "Quebrou.",
                       "tipo": "Quebrou"}
    # número fora da faixa é cortado; lixo vira 0; regra sem texto não é sugerida
    r = interpretar({"resposta": "", "madeiras": 40, "reforco": "muito", "juntas": "sim",
                     "sugerir_regra": True, "regra_titulo": "x", "regra_texto": ""})
    assert (r.madeiras, r.reforco, r.juntas, r.regra) == (3, 0, True, None)
    assert r.texto == "(a IA não respondeu nada)"
    assert not interpretar({"resposta": "Oi", "madeiras": 0, "reforco": 0,
                            "juntas": "manter"}).tem_ajuste()


def test_mensagens_levam_a_proposta_e_as_regras():
    class Regra:
        titulo, regra, ativa = "Altura máxima", "400 + 20 mm", True

    pr = propor(Pedido(esp=1.0, larg=400, comp=500, pedido_kg=800, pilhas=4),
                ajustes=Ajustes(reforco=1))
    m = montar_mensagens([("pessoa", "está fraco")], pr, [Regra()])
    assert m[0]["role"] == "system" and m[-1] == {"role": "user", "content": "está fraco"}
    sistema = m[0]["content"]
    for esperado in ("3 × 1000 madeira de cima", "uma madeira no meio", "reforço +1",
                     "- Altura máxima: 400 + 20 mm", "português"):
        assert esperado in sistema
    assert "Ainda não há proposta" in montar_mensagens([], None, [])[0]["content"]


@pytest.fixture
def ollama_falso():
    """Servidor HTTP que responde como o Ollama (guarda o último pedido para conferir)."""
    pedidos = []

    class Atendente(BaseHTTPRequestHandler):
        def _responder(self, corpo, codigo=200):
            dados = json.dumps(corpo).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def do_GET(self):  # noqa: N802
            self._responder({"models": [{"name": "gemma3:4b"}]})

        def do_POST(self):  # noqa: N802
            corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            pedidos.append(corpo)
            if corpo["model"] != "gemma3:4b":
                self._responder({"error": f"model '{corpo['model']}' not found"}, 404)
                return
            self._responder({"message": {"role": "assistant", "content": json.dumps(RESPOSTA)}})

        def log_message(self, *args):  # silencioso
            pass

    servidor = HTTPServer(("127.0.0.1", 0), Atendente)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_port}", pedidos
    servidor.shutdown()


def test_cliente_fala_com_o_ollama(ollama_falso):
    url, pedidos = ollama_falso
    cliente = ClienteOllama("gemma3:4b", url)
    assert cliente.modelos() == ["gemma3:4b"]
    r = cliente.conversar([{"role": "user", "content": "quebrou"}])
    assert r.reforco == 2 and r.regra["tipo"] == "Quebrou"
    pedido = pedidos[-1]
    assert pedido["stream"] is False and pedido["options"]["temperature"] == 0
    assert pedido["format"]["required"][0] == "resposta" and "think" not in pedido
    with pytest.raises(OllamaIndisponivel, match="ollama pull qwen3:4b"):
        ClienteOllama("qwen3:4b", url).conversar([])
    assert pedidos[-1]["think"] is False  # qwen3 sem "pensar alto"


def test_ollama_fora_do_ar():
    with pytest.raises(OllamaIndisponivel, match="não está rodando"):
        ClienteOllama(url="http://127.0.0.1:9").modelos()
