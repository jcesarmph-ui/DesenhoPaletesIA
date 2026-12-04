"""Compara modelos do Ollama com frases do dia a dia (antes de escolher um, testar — pedido do
usuário: procurar modelo pronto e testar antes de criar IA nova).

Cada frase tem o que a IA PRECISA entender (ex.: "reforçado demais" → menos reforço). Mede
acertos e tempo de cada modelo, com uma proposta fictícia na tela.

Uso: python -m desenho_paletes.servicos.comparar_ia gemma3:4b qwen3:4b
"""

from __future__ import annotations

import sys
import time

from desenho_paletes.base.gerador import Pedido
from desenho_paletes.servicos.conversa import ClienteOllama, OllamaIndisponivel, montar_mensagens
from desenho_paletes.servicos.proposta import propor

# (frase, conferência do que a IA devolveu, o que se espera — para mostrar). As frases são
# DIFERENTES dos exemplos das instruções (conversa.INSTRUCOES): mede se a IA entende, não se copia.
FRASES = [
    ("esse palete quebrou quando levantaram, ficou fraco",
     lambda r: r.madeiras > 0 or r.reforco > 0, "mais madeira ou reforço"),
    ("gastou madeira à toa nesse reforço, dá para diminuir",
     lambda r: r.reforco < 0 and r.madeiras <= 0, "menos reforço"),
    ("acrescenta uma madeira vertical a mais",
     lambda r: r.madeiras == 1 and r.reforco == 0, "madeiras +1"),
    ("a madeira do meio não segura as duas pilhas, coloca outra encostada nela",
     lambda r: r.juntas is True, "duas juntas"),
    ("qual o peso da madeira desse palete?",
     lambda r: not r.tem_ajuste(), "nenhum ajuste"),
    ("toda chapa acima de 2 mm de espessura precisa de reforço, porque fez barriga",
     lambda r: r.regra is not None, "sugerir regra"),
    ("tira uma madeira, está sobrando",
     lambda r: r.madeiras < 0, "madeiras -1"),
    ("beleza, ficou certo, manda bala",
     lambda r: not r.tem_ajuste() and r.regra is None, "nada (só responder)"),
]


def comparar(modelos: list[str]) -> None:
    proposta = propor(Pedido(esp=1.5, larg=600, comp=1500, pedido_kg=1500, pilhas=2))
    for modelo in modelos:
        cliente = ClienteOllama(modelo)
        acertos, tempos = 0, []
        print(f"\n=== {modelo} ===")
        for frase, confere, esperado in FRASES:
            inicio = time.perf_counter()
            try:
                r = cliente.conversar(montar_mensagens([("pessoa", frase)], proposta, []))
            except OllamaIndisponivel as erro:
                print(f"  ✖ {erro}")
                break
            tempos.append(time.perf_counter() - inicio)
            ok = confere(r)
            acertos += ok
            juntas = {True: "sim", False: "não", None: "manter"}[r.juntas]
            print(f"  {'✔' if ok else '✖'} {tempos[-1]:5.1f} s  \"{frase}\"\n"
                  f"      esperado: {esperado} | veio: madeiras {r.madeiras:+d}, reforço "
                  f"{r.reforco:+d}, juntas {juntas}, regra {'sim' if r.regra else 'não'}\n"
                  f"      IA: {r.texto}")
        if tempos:
            print(f"  → {acertos}/{len(FRASES)} acertos, {sum(tempos) / len(tempos):.1f} s "
                  "por resposta em média")


if __name__ == "__main__":
    comparar(sys.argv[1:] or ["gemma3:4b", "qwen3:4b"])
