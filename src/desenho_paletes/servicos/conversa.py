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
from dataclasses import dataclass, field, replace

from desenho_paletes.servicos.licao import TIPOS, descrever_palete, descrever_pedido
from desenho_paletes.servicos.proposta import PropostaCompleta

URL = "http://localhost:11434"
# Escolhido comparando com 8 frases do dia a dia (servicos/comparar_ia.py, 2026-12-04):
# qwen3:4b 8/8 acertos, ~15 s por resposta × gemma3:4b 6/8, ~34 s (PC sem placa de vídeo).
MODELO_PADRAO = "qwen3:4b"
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
        # null quando não há regra: a IA escreve só "null" (menos texto = resposta mais rápida)
        "regra": {"anyOf": [
            {"type": "null"},
            {"type": "object",
             "properties": {
                 "titulo": {"type": "string"},
                 "texto": {"type": "string"},
                 "motivo": {"type": "string"},
                 "problema": {"type": "string", "enum": ["nenhum", *TIPOS]},
             },
             "required": ["titulo", "texto", "motivo", "problema"]},
        ]},
    },
    "required": ["resposta", "madeiras", "reforco", "juntas", "regra"],
}

# Segunda pergunta, só sobre a regra (quando a frase tem cara de regra geral e a IA não sugeriu):
# o modelo pequeno às vezes esquece a regra no meio dos ajustes; sozinha a tarefa sai certa.
ESQUEMA_REGRA = {
    "type": "object",
    "properties": {
        "titulo": {"type": "string"},
        "texto": {"type": "string"},
        "motivo": {"type": "string"},
        "problema": {"type": "string", "enum": ["nenhum", *TIPOS]},
    },
    "required": ["titulo", "texto", "motivo", "problema"],
}
INSTRUCOES_REGRA = """A pessoa contou uma regra sobre paletes de madeira para chapas de aço.
Escreva essa regra para o manual da empresa, em português do Brasil: "titulo" curto, "texto"
(o que fazer, com as medidas que ela disse), "motivo" (o porquê que ela disse) e "problema"
(Quebrou, Fez barriga, Reforçado demais, Outro problema ou nenhum). Não invente medidas."""
PALAVRAS_DE_REGRA = ("todo ", "toda ", "todos ", "todas ", "sempre", "nunca", "acima de",
                     "abaixo de", "a partir de", "mais de ", "menos de ")


def parece_regra(frase: str) -> bool:
    """'toda chapa acima de 2 mm leva reforço' → True; 'põe mais uma madeira' → False."""
    f = f" {frase.lower()} "
    return any(p in f for p in PALAVRAS_DE_REGRA)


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

Regra para o manual: "regra" = null, a não ser que a pessoa conte algo que vale para OUTROS
paletes (ex.: "chapa acima de 2 t sempre leva reforço"). Aí preencha: titulo curto, texto (o que
fazer), motivo (o porquê) e problema (Quebrou, Fez barriga, Reforçado demais, Outro problema ou
nenhum). Não repita uma regra que já está no manual.
Nunca invente medidas que a pessoa não disse.

"resposta": uma frase inteira e educada dizendo o que você fez ou respondendo a pergunta
(nunca só "+1" ou o nome de um campo).

Exemplos (frase da pessoa → o que preencher):
- "está reforçado demais" → reforco -1, madeiras 0, juntas "manter";
  resposta "Tirei um pouco do reforço para não gastar madeira à toa."
- "tira o reforço todo" → reforco -4; resposta "Tirei todo o reforço."
- "usa duas madeiras juntas no meio" → juntas "sim", madeiras 0, reforco 0;
  resposta "Troquei a madeira do meio por duas madeiras juntas."
- "põe mais uma madeira" → madeiras 1; resposta "Pus mais uma madeira de cima."
- "quebrou" → madeiras 1, reforco 1; resposta "Reforcei: uma madeira a mais e mais reforço."
- "quanto pesa?" → tudo 0 / "manter"; responda com o peso que está na proposta.
- "está bom" → tudo 0 / "manter"; resposta "Ótimo, pode gerar o desenho.\""""
# Testado em 2026-12-04 (servicos/comparar_ia.py): um exemplo de REGRA nesta lista piorou o
# qwen3:4b de 8/8 para 7/8 (passou a tirar reforço) — deixar sem.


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
        partes.append(f"Peso do palete (só a madeira): {proposta.peso_palete_kg:g} kg; peso "
                      f"por palete com a carga: {proposta.peso_por_palete_kg:g} kg; "
                      f"{proposta.chapas_por_pilha} chapas por pilha; altura total "
                      f"{proposta.altura_total:g} mm.")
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
        # só o título: o texto inteiro das regras deixaria cada resposta ~12 s mais lenta
        partes.append("Regras que já estão no manual:\n" + "\n".join(f"- {r.titulo}"
                                                        for r in ativas))
    return "\n".join(partes)


def montar_mensagens(historico: list[tuple[str, str]], proposta, regras) -> list[dict]:
    """historico = [("pessoa" | "ia", texto), …] — a última é a pergunta nova da pessoa.

    Vai para a IA SÓ a frase nova. O que a pessoa já disse entra como resumo, e o efeito disso
    já está na proposta ("Ajustes já feitos…"). Testado com o qwen3:4b em 2026-12-04: com a
    conversa inteira, o modelo pequeno repetia a resposta anterior e somava o ajuste de novo.
    """
    sistema = INSTRUCOES + "\n\n" + contexto(proposta, regras)
    ditas = [texto for quem, texto in historico[:-1] if quem == "pessoa"]
    if ditas:
        sistema += ("\nA pessoa já disse antes (JÁ APLICADO na proposta, não aplique de novo): "
                    + " / ".join(f'"{t}"' for t in ditas[-5:]))
    mensagens = [{"role": "system", "content": sistema}]
    if historico:
        mensagens.append({"role": "user", "content": historico[-1][1]})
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
    sugerida = dados.get("regra")
    if isinstance(sugerida, dict):
        titulo = str(sugerida.get("titulo") or "").strip()
        texto_regra = str(sugerida.get("texto") or "").strip()
        if titulo and texto_regra:
            tipo = str(sugerida.get("problema") or "")
            regra = {"titulo": titulo, "regra": texto_regra,
                     "motivo": str(sugerida.get("motivo") or "").strip(),
                     "tipo": tipo if tipo in TIPOS else ""}
    texto = str(dados.get("resposta") or "").strip() or "(a IA não respondeu nada)"
    madeiras = inteiro("madeiras", LIMITE_MADEIRAS)
    if juntas is True and madeiras == 1:
        # "coloca outra encostada": a madeira a mais JÁ É a segunda das duas juntas (a IA
        # costuma marcar as duas coisas; somar daria uma madeira sobrando)
        madeiras = 0
    return RespostaIA(texto, madeiras, inteiro("reforco", LIMITE_REFORCO), juntas, regra, dados)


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

    def _chat(self, mensagens: list[dict], esquema: dict) -> str:
        corpo = {"model": self.modelo, "messages": mensagens, "stream": False,
                 "format": esquema, "keep_alive": "30m",  # fica na memória entre perguntas
                 "options": {"temperature": 0, "num_predict": 300}}
        if self.modelo.startswith("qwen3"):
            corpo["think"] = False  # sem o "pensar alto": responde bem mais rápido na CPU
        dados = self._pedir("/api/chat", corpo, TEMPO_MAXIMO)
        return dados.get("message", {}).get("content", "")

    def conversar(self, mensagens: list[dict]) -> RespostaIA:
        conteudo = self._chat(mensagens, ESQUEMA)
        try:
            resposta = interpretar(json.loads(conteudo))
        except json.JSONDecodeError:
            return RespostaIA(conteudo.strip() or "(resposta vazia)")
        frase = mensagens[-1]["content"] if mensagens[-1]["role"] == "user" else ""
        if resposta.regra is None and parece_regra(frase):
            regra = self.escrever_regra(frase)
            if regra:
                resposta = replace(resposta, regra=regra)
        return resposta

    def escrever_regra(self, frase: str) -> dict | None:
        """Pergunta só a regra (formulário de um assunto só). None = não deu para escrever."""
        conteudo = self._chat([{"role": "system", "content": INSTRUCOES_REGRA},
                               {"role": "user", "content": frase}], ESQUEMA_REGRA)
        try:
            return interpretar({"resposta": "-", "regra": json.loads(conteudo)}).regra
        except json.JSONDecodeError:
            return None
