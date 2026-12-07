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
            "regra": {"titulo": "Acima de 1 t leva reforço",
                      "texto": "Palete com mais de 1 t leva reforço.", "motivo": "Quebrou.",
                      "problema": "Quebrou"}}


def test_interpretar_confere_o_que_a_ia_devolveu():
    r = interpretar(RESPOSTA)
    assert (r.madeiras, r.reforco, r.juntas) == (1, 2, None) and r.tem_ajuste()
    assert r.regra == {"titulo": "Acima de 1 t leva reforço",
                       "regra": "Palete com mais de 1 t leva reforço.", "motivo": "Quebrou.",
                       "tipo": "Quebrou"}
    # número fora da faixa é cortado; lixo vira 0; regra sem texto não é sugerida
    r = interpretar({"resposta": "", "madeiras": 40, "reforco": "muito", "juntas": "sim",
                     "regra": {"titulo": "x", "texto": ""}})
    assert (r.madeiras, r.reforco, r.juntas, r.regra) == (3, 0, True, None)
    assert r.texto == "(a IA não respondeu nada)"
    assert not interpretar({"resposta": "Oi", "madeiras": 0, "reforco": 0,
                            "juntas": "manter"}).tem_ajuste()
    # "coloca outra encostada": duas juntas JÁ é a madeira a mais — não soma de novo
    r = interpretar({"resposta": "ok", "madeiras": 1, "reforco": 0, "juntas": "sim"})
    assert (r.madeiras, r.juntas) == (0, True)


def test_mensagens_levam_a_proposta_e_as_regras():
    class Regra:
        titulo, regra, ativa = "Altura máxima", "400 + 20 mm", True

    pr = propor(Pedido(esp=1.0, larg=400, comp=500, pedido_kg=800, pilhas=4),
                ajustes=Ajustes(reforco=1))
    m = montar_mensagens([("pessoa", "está fraco")], pr, [Regra()])
    # a parte fixa (instruções + regras) vai no "system", que o Ollama guarda pronta entre
    # uma pergunta e outra; a proposta e a frase, que mudam, vão na mensagem da pessoa
    assert m[0]["role"] == "system" and m[-1]["role"] == "user"
    assert m[-1]["content"].endswith("Frase da pessoa: está fraco")
    for esperado in ("- Altura máxima", "português"):
        assert esperado in m[0]["content"]
    for esperado in ("3 × 1000 madeira de cima", "uma madeira no meio", "reforço +1",
                     "LARGURA da chapa 400 mm", "COMPRIMENTO da chapa 500 mm"):
        assert esperado in m[-1]["content"]
    assert "3 × 1000" not in m[0]["content"]
    assert "Ainda não há proposta" in montar_mensagens([("pessoa", "oi")], None, [])[-1]["content"]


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
    assert pedido["keep_alive"] == "30m"
    with pytest.raises(OllamaIndisponivel, match="ollama pull qwen3:4b"):
        ClienteOllama("qwen3:4b", url).conversar([])
    assert pedidos[-1]["think"] is False  # qwen3 sem "pensar alto"


def test_ollama_fora_do_ar():
    with pytest.raises(OllamaIndisponivel, match="não está rodando"):
        ClienteOllama(url="http://127.0.0.1:9").modelos()


def test_so_a_frase_nova_vai_para_a_ia():
    """Com a conversa inteira, o modelo pequeno repetia a resposta anterior e somava o ajuste."""
    historico = [("pessoa", "está fraco"), ("ia", "Reforcei."), ("pessoa", "põe duas juntas")]
    m = montar_mensagens(historico, None, [])
    assert [x["role"] for x in m] == ["system", "user"]
    assert m[1]["content"].endswith("Frase da pessoa: põe duas juntas")
    assert 'JÁ APLICADO na proposta, não aplique de novo): "está fraco"' in m[1]["content"]
    assert "Reforcei." not in m[1]["content"] + m[0]["content"]


def test_frase_com_cara_de_regra():
    from desenho_paletes.servicos.conversa import parece_regra

    assert parece_regra("toda chapa acima de 2 mm leva reforço")
    assert parece_regra("Sempre use duas juntas")
    assert not parece_regra("põe mais uma madeira")
    # pode errar para mais (custa uma pergunta a mais e a pessoa descarta), nunca para menos
    assert parece_regra("está todo torto")


def test_segunda_pergunta_so_da_regra(ollama_falso):
    """A IA esqueceu a regra numa frase com cara de regra: o programa pergunta só a regra."""
    url, pedidos = ollama_falso
    cliente = ClienteOllama("gemma3:4b", url)
    respostas = iter([
        json.dumps({"resposta": "Pus juntas.", "madeiras": 0, "reforco": 0, "juntas": "sim",
                    "regra": None}),
        json.dumps({"titulo": "Juntas com 4 pilhas", "texto": "4 pilhas: duas juntas.",
                    "motivo": "Afunda.", "problema": "Quebrou"}),
    ])
    cliente._chat = lambda mensagens, esquema: next(respostas)
    r = cliente.conversar([{"role": "system", "content": "x"},
                           {"role": "user", "content": "todo palete com 4 pilhas leva juntas"}])
    assert r.juntas is True and r.regra["titulo"] == "Juntas com 4 pilhas"
    # frase comum: não faz a segunda pergunta
    respostas = iter([json.dumps({"resposta": "ok", "madeiras": 1, "reforco": 0,
                                  "juntas": "manter", "regra": None})])
    r = cliente.conversar([{"role": "user", "content": "põe mais uma madeira"}])
    assert r.regra is None and r.madeiras == 1


def test_ia_troca_uma_medida():
    """"troca o comprimento de 1300 para 1200": a IA devolve a medida, o programa refaz."""
    r = interpretar({"resposta": "Troquei.", "madeiras": 0, "reforco": 0, "juntas": "manter",
                     "medidas": {"comprimento": 1200, "largura": 0, "pilhas": 99}})
    assert r.medidas == {"comp": 1200.0} and r.tem_ajuste()  # 0 e fora da faixa: ignorados


def test_frase_comum_nao_pede_regra(ollama_falso):
    """Sem cara de regra, o campo da regra nem vai: a IA escreve menos e responde antes."""
    url, pedidos = ollama_falso
    ClienteOllama("gemma3:4b", url).conversar([{"role": "user", "content": "põe mais madeira"}])
    assert "regra" not in pedidos[-1]["format"]["properties"]
    ClienteOllama("gemma3:4b", url).conversar([{"role": "user", "content": "sempre reforce"}])
    assert "regra" in pedidos[-1]["format"]["properties"]
