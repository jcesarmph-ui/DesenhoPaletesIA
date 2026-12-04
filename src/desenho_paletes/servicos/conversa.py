"""Conversa com uma IA de linguagem LOCAL (Ollama) para corrigir a proposta e sugerir regras.

Etapa 6, 2ª parte (decisão do usuário, 2026-12-04): a pessoa escreve do jeito dela ("está
reforçado demais", "esse palete quebrou, precisa de mais madeira") e a IA:
- devolve uma resposta curta em português (ou uma pergunta, se não entendeu);
- traduz o pedido em **ajustes** da proposta (os mesmos botões: +/− madeira, +/− reforço,
  duas juntas) — o programa aplica e propõe de novo;
- quando o relato vale para outros paletes, **sugere uma regra** para o manual. A regra só
  entra no manual quando a pessoa aprova (nunca sozinha).

Como fala com o Ollama: HTTP no próprio computador (`localhost:11434`), só com a biblioteca
padrão do Python (sem dependência nova; nada sai do PC — ADR 0001). A resposta vem num
"formulário" fixo (JSON Schema, `format` do Ollama) e mesmo assim é conferida aqui: a IA pode
errar, o programa não confia cegamente (números fora da faixa são cortados).

Nada aqui conhece a tela.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from desenho_paletes.servicos.licao import TIPOS, descrever_palete, descrever_pedido
from desenho_paletes.servicos.proposta import PropostaCompleta

URL = "http://localhost:11434"
MODELO_PADRAO = "gemma3:4b"
TEMPO_MAXIMO = 180  # s — num PC sem placa de vídeo a resposta leva de 10 a 60 s
LIMITE_MADEIRAS = 3  # a IA pede no máximo ±3 de cada vez
LIMITE_REFORCO = 4
MAX_REGRAS_NO_CONTEXTO = 30

# O "formulário" que a IA precisa preencher (o Ollama obriga a resposta a seguir este molde).
ESQUEMA = {
    "type": "object",
    "properties": {
        "resposta": {"type": "string"},
        "madeiras": {"type": "integer"},
        "reforco": {"type": "integer"},
        "juntas": {"type": "string", "enum": ["manter", "sim", "nao"]},
        "sugerir_regra": {"type": "boolean"},
        "regra_titulo": {"type": "string"},
        "regra_texto": {"type": "string"},
        "regra_motivo": {"type": "string"},
        "tipo_problema": {"type": "string", "enum": ["nenhum", *TIPOS]},
    },
    "required": ["resposta", "madeiras", "reforco", "juntas", "sugerir_regra",
                 "regra_titulo", "regra_texto", "regra_motivo", "tipo_problema"],
}

INSTRUCOES = """Você é o assistente de projeto de paletes de madeira da MG Centro de Serviços.
Os paletes levam chapas de aço. Responda SEMPRE em português do Brasil, curto e direto.

Como é o palete:
- madeiras de cima: correm no comprimento; a chapa APOIA nelas;
- madeiras de baixo: atravessam a largura e só unem as de cima;
- reforço: pedaços de madeira (tocos ou vão inteiro) entre as madeiras de cima, em cima das de
  baixo; serve para o palete aguentar mais peso;
- com várias pilhas lado a lado, o padrão é UMA madeira no meio entre as pilhas; quando não
  aguenta, usam-se DUAS madeiras juntas.

Sua tarefa: a pessoa comenta a proposta. Traduza o pedido em ajustes:
- "madeiras": quantas madeiras de cima a mais (+1, +2) ou a menos (-1); 0 = não mexer;
- "reforco": degraus de reforço a mais (+1 = um pouco mais, +2 = bem mais) ou a menos (-1);
  0 = não mexer;
- "juntas": "sim" = duas madeiras juntas entre as pilhas, "nao" = uma no meio,
  "manter" = não mexer.
"Quebrou", "não aguentou", "fraco" = mais madeira e/ou mais reforço.
"Reforçado demais", "gastou madeira à toa" = menos reforço e/ou menos madeira.
Se a pessoa só perguntar algo, deixe os ajustes em 0 / "manter" e responda.
Se não entender o que ela quer, PERGUNTE (ajustes em 0).

Regra para o manual: marque "sugerir_regra" = true SÓ quando a pessoa contar algo que vale
para outros paletes (ex.: "chapa acima de 2 t sempre leva reforço"). Escreva título curto, o que
fazer (regra_texto) e o porquê (regra_motivo). Não repita uma regra que já está no manual.
Se for um problema (quebrou, fez barriga, reforçado demais), preencha "tipo_problema".
Nunca invente medidas que a pessoa não disse."""


@dataclass(frozen=True)
class RespostaIA:
    texto: str
    madeiras: int = 0
    reforco: int = 0
    juntas: bool | None = None  # None = manter
    regra: dict | None = None  # {"titulo", "regra", "motivo", "tipo"} quando a IA sugere
    bruto: dict = field(default_factory=dict)

    def tem_ajuste(self) -> bool:
        return bool(self.madeiras or self.reforco or self.juntas is not None)


class OllamaIndisponivel(Exception):
    """O Ollama não está rodando ou o modelo não foi baixado."""


def contexto(proposta: PropostaCompleta | None, regras: list) -> str:
    """O que a IA precisa saber: a proposta na tela e as regras do manual (ativas)."""
    partes = []
    if proposta is not None:
        partes.append(f"Proposta na tela — {descrever_pedido(proposta)}: "
                      f"{descrever_palete(proposta)}.")
        if proposta.colunas > 1:
            partes.append(f"Pilhas lado a lado: {proposta.colunas} colunas; "
                          + ("duas madeiras juntas entre elas." if proposta.ajustes.juntas
                             else "uma madeira no meio entre elas."))
        if proposta.ajustes.texto():
            partes.append(f"Ajustes já feitos pela pessoa: {proposta.ajustes.texto()}.")
    else:
        partes.append("Ainda não há proposta na tela.")
    ativas = [r for r in regras if getattr(r, "ativa", True)][:MAX_REGRAS_NO_CONTEXTO]
    if ativas:
        partes.append("Regras do manual:\n" + "\n".join(f"- {r.titulo}: {r.regra}"
                                                        for r in ativas))
    return "\n".join(partes)


def montar_mensagens(historico: list[tuple[str, str]], proposta, regras) -> list[dict]:
    """historico = [("pessoa" | "ia", texto), …] — a última é a pergunta nova da pessoa."""
    mensagens = [{"role": "system", "content": INSTRUCOES + "\n\n" + contexto(proposta, regras)}]
    for quem, texto in historico:
        mensagens.append({"role": "user" if quem == "pessoa" else "assistant", "content": texto})
    return mensagens


def interpretar(dados: dict) -> RespostaIA:
    """Confere o que a IA devolveu (nunca confia cegamente) e corta números fora da faixa."""

    def inteiro(chave: str, limite: int) -> int:
        try:
            valor = int(dados.get(chave) or 0)
        except (TypeError, ValueError):
            return 0
        return max(-limite, min(limite, valor))

    juntas = {"sim": True, "nao": False}.get(str(dados.get("juntas", "manter")).lower())
    regra = None
    titulo = str(dados.get("regra_titulo") or "").strip()
    texto_regra = str(dados.get("regra_texto") or "").strip()
    if dados.get("sugerir_regra") and titulo and texto_regra:
        tipo = str(dados.get("tipo_problema") or "")
        regra = {"titulo": titulo, "regra": texto_regra,
                 "motivo": str(dados.get("regra_motivo") or "").strip(),
                 "tipo": tipo if tipo in TIPOS else ""}
    texto = str(dados.get("resposta") or "").strip() or "(a IA não respondeu nada)"
    return RespostaIA(texto, inteiro("madeiras", LIMITE_MADEIRAS),
                      inteiro("reforco", LIMITE_REFORCO), juntas, regra, dados)


class ClienteOllama:
    def __init__(self, modelo: str = MODELO_PADRAO, url: str = URL):
        self.modelo = modelo
        self.url = url.rstrip("/")

    def _pedir(self, caminho: str, corpo: dict | None = None, tempo: float = 5) -> dict:
        dados = json.dumps(corpo).encode("utf-8") if corpo is not None else None
        pedido = urllib.request.Request(self.url + caminho, data=dados,
                                        headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(pedido, timeout=tempo) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as erro:
            detalhe = erro.read().decode("utf-8", "replace")
            if "not found" in detalhe:
                raise OllamaIndisponivel(
                    f"O modelo {self.modelo} não foi baixado. Rode: ollama pull "
                    f"{self.modelo}") from None
            raise OllamaIndisponivel(f"O Ollama recusou o pedido: {detalhe}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as erro:
            raise OllamaIndisponivel(
                "O Ollama não está rodando neste computador (abra o Ollama ou instale: "
                f"winget install Ollama.Ollama). Detalhe: {erro}") from None

    def modelos(self) -> list[str]:
        """Modelos já baixados (vazio = nenhum). Erro = Ollama fora do ar."""
        return [m["name"] for m in self._pedir("/api/tags").get("models", [])]

    def conversar(self, mensagens: list[dict]) -> RespostaIA:
        corpo = {"model": self.modelo, "messages": mensagens, "stream": False,
                 "format": ESQUEMA, "options": {"temperature": 0}}
        if self.modelo.startswith("qwen3"):
            corpo["think"] = False  # sem o "pensar alto": responde bem mais rápido na CPU
        dados = self._pedir("/api/chat", corpo, TEMPO_MAXIMO)
        conteudo = dados.get("message", {}).get("content", "")
        try:
            return interpretar(json.loads(conteudo))
        except json.JSONDecodeError:
            return RespostaIA(conteudo.strip() or "(resposta vazia)")
