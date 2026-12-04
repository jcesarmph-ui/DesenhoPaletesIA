"""Rede neural que propõe o palete a partir da base de exemplos (Etapa 4).

O que entra (para cada desenho):
- medidas do palete (largura L = lado menor, comprimento C = lado maior), área e proporção;
- espessura da chapa e peso do pedido, quando o desenho tem (senão 0 + um "não tem");
- **o que as regras escritas diriam** (nº de madeiras pela largura e pelo comprimento,
  distância da corrente). Assim a rede não começa do zero: ela aprende **onde as regras
  erram** e corrige.

O que sai: nº de madeiras de cima (as do comprimento C), nº de madeiras de baixo (as da
largura L) e se o palete leva reforço.

Como se mede: validação cruzada em 5 partes, separando pelo código do item (revisões do mesmo
item nunca ficam uma no treino e outra no teste). A rede treina com 4/5 e é testada no
1/5 que nunca viu; repete 5 vezes, trocando a parte de teste. A nota de **teste** é a que vale
(a de treino só mostra se a rede "decorou"). As regras escritas são medidas nos mesmos
desenhos: a rede só vale a pena se passar delas.

Rede: MLP (perceptron de várias camadas) do scikit-learn — grátis, local, roda na CPU
(ADR 0001). A rede treinada fica em dados/ (fora do Git): aprendeu com desenhos reais (ADR 0002).

Uso: python -m desenho_paletes.rede.modelo <exemplos.csv> <modelo.joblib>
"""

from __future__ import annotations

import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from desenho_paletes.base.gerador import (
    distancia_corrente,
    qtd_madeiras_baixo,
    qtd_madeiras_cima,
)

ALVOS = ("madeiras_cima", "madeiras_baixo", "tem_reforco")
_PECA = re.compile(r"(\d+)x([\d.]+)")


@dataclass(frozen=True)
class Amostra:
    largura: float  # lado menor do palete
    comprimento: float  # lado maior
    esp: float | None
    pedido_kg: float | None
    madeiras_cima: int  # madeiras do tamanho do comprimento
    madeiras_baixo: int  # madeiras do tamanho da largura
    tem_reforco: int
    item: str = ""  # código do item: revisões do mesmo item ficam juntas no treino ou no teste
    padrao: str = ""  # padrão do reforço (ver `padrao_do_reforco`); "" = sem reforço


# ---- padrão do reforço ----------------------------------------------------------------------
# Nos desenhos reais (90% dos que têm reforço) o reforço se repete em TODAS as fileiras de
# madeira de baixo, sempre igual: vão inteiro nos vãos do meio e tocos nos 2 vãos das pontas
# (1 ou 2 por vão, de 120, 150 ou 240 mm). O padrão vira um rótulo "meio|tocos|tamanho":
# "1|1|240" = vão inteiro no meio + 1 toco de 240 em cada vão da ponta, em cada fileira.
OUTRO = "outro"  # reforço que não segue o padrão (ex.: palete de 2 madeiras de cima, 1 vão só)


def vao(largura: float, madeiras_cima: int) -> float:
    """Espaço livre entre duas madeiras de cima vizinhas (espalhadas por igual na largura)."""
    return (largura - madeiras_cima * 65) / (madeiras_cima - 1)


def padrao_do_reforco(reforcos: str, largura: float, cima: int, baixo: int) -> str:
    pecas = [(int(q), float(c)) for q, c in _PECA.findall(reforcos)]
    if not pecas:
        return ""
    if cima < 3:
        return OUTRO
    livre, vaos_meio = vao(largura, cima), cima - 3
    inteiros = sum(q for q, c in pecas if abs(c - livre) <= 0.05 * livre)
    tocos = [(q, c) for q, c in pecas if abs(c - livre) > 0.05 * livre]
    por_ponta = sum(q for q, _ in tocos) / (2 * baixo)
    tamanhos = {round(c) for _, c in tocos}
    if inteiros not in (0, baixo * vaos_meio) or por_ponta not in (0, 1, 2) or len(tamanhos) > 1:
        return OUTRO
    return f"{int(inteiros > 0)}|{int(por_ponta)}|{tamanhos.pop() if tamanhos else 0}"


def pecas_do_padrao(padrao: str, largura: float, cima: int, baixo: int) -> list[tuple[int, float]]:
    """'1|1|240' num palete de 1500 com 5 madeiras em cima e 3 embaixo →
    [(6, 293.8), (6, 240)]: 2 vãos do meio × 3 fileiras, e 2 pontas × 1 toco × 3 fileiras."""
    if not padrao or padrao == OUTRO or cima < 3:
        return []
    meio, por_ponta, tamanho = (int(x) for x in padrao.split("|"))
    pecas = []
    if meio and cima > 3:
        pecas.append((baixo * (cima - 3), round(vao(largura, cima), 1)))
    if por_ponta:
        pecas.append((baixo * 2 * por_ponta, float(tamanho)))
    return pecas


def _numero(texto: str) -> float | None:
    try:
        return float(texto) if texto not in ("", None) else None
    except ValueError:
        return None


def amostra_da_linha(linha: dict) -> Amostra | None:
    """Uma linha da base → amostra. Palete quadrado fica fora: não dá para saber qual madeira
    é de cima e qual é de baixo só pela lista de peças."""
    largura, comprimento = _numero(linha["palete_menor"]), _numero(linha["palete_maior"])
    if not largura or not comprimento or abs(largura - comprimento) <= 0.02 * comprimento:
        return None
    pecas = [(int(q), float(c)) for q, c in _PECA.findall(linha["madeiras"])]
    cima = sum(q for q, c in pecas if abs(c - comprimento) <= 0.02 * comprimento)
    baixo = sum(q for q, c in pecas if abs(c - largura) <= 0.02 * largura)
    if not cima or not baixo:
        return None
    codigo = re.search(r"(\d{2})-(\d{3,4})", linha.get("arquivo", ""))
    item = f"{codigo.group(1)}-{int(codigo.group(2))}" if codigo else linha.get("arquivo", "")
    tem = int(str(linha["tem_reforco"]) == "1")
    # aprovado guarda o padrão escolhido; desenho real: reconhecido pelas peças
    padrao = (linha.get("padrao") or padrao_do_reforco(linha.get("reforcos", ""), largura,
                                                       cima, baixo)) if tem else ""
    return Amostra(largura, comprimento, _numero(linha["esp"]), _numero(linha["pedido_kg"]),
                   cima, baixo, tem, item, padrao)


def ler_base(caminho: Path) -> list[Amostra]:
    with Path(caminho).open(encoding="utf-8-sig") as f:
        linhas = list(csv.DictReader(f, delimiter=";"))
    return [a for a in map(amostra_da_linha, linhas) if a]


# ---- entradas -------------------------------------------------------------------------------
def entradas(largura: float, comprimento: float, esp: float | None,
             pedido_kg: float | None) -> list[float]:
    return [
        largura, comprimento, largura * comprimento / 1e6, comprimento / largura,
        esp or 0.0, float(esp is None),
        (pedido_kg or 0.0) / 1000, float(pedido_kg is None),
        qtd_madeiras_cima(largura), qtd_madeiras_baixo(comprimento),
        distancia_corrente(comprimento),
    ]


def _matriz(amostras: list[Amostra]) -> np.ndarray:
    return np.array([entradas(a.largura, a.comprimento, a.esp, a.pedido_kg) for a in amostras])


def _regra(a: Amostra, alvo: str) -> int:
    """O que as regras escritas respondem (reforço: as regras não pedem nunca)."""
    if alvo == "madeiras_cima":
        return qtd_madeiras_cima(a.largura)
    if alvo == "madeiras_baixo":
        return qtd_madeiras_baixo(a.comprimento)
    return 0


# Forma de cada rede, escolhida comparando 12 formas no teste separado por item (2026-12-04):
# uma camada de 16 neurônios foi a melhor ou empatou nas três. `alpha` segura a rede para não
# decorar os exemplos (quanto maior, mais "simples" ela fica).
FORMA = {
    "madeiras_cima": {"hidden_layer_sizes": (16,), "alpha": 1.0},
    "madeiras_baixo": {"hidden_layer_sizes": (16,), "alpha": 1.0},
    "tem_reforco": {"hidden_layer_sizes": (16,), "alpha": 0.1},
    "padrao": {"hidden_layer_sizes": (16,), "alpha": 1.0},
}


def _nova_rede(alvo: str, semente: int = 0):
    return make_pipeline(
        StandardScaler(),  # põe todas as entradas na mesma escala (mm, kg, contagens)
        MLPClassifier(**FORMA[alvo], max_iter=3000, random_state=semente),
    )


# ---- treino e avaliação ---------------------------------------------------------------------
def avaliar(amostras: list[Amostra], partes: int = 5, semente: int = 0) -> dict:
    """Acerto no TESTE (desenhos que a rede não viu) × regras escritas, alvo por alvo."""
    x = _matriz(amostras)
    resultado = {}
    acertos_juntos = {"rede": np.ones(len(amostras), bool), "regras": np.ones(len(amostras), bool)}
    for alvo in ALVOS:
        y = np.array([getattr(a, alvo) for a in amostras])
        previsto = np.zeros(len(y), dtype=int)
        treino_acertos = []
        # estratificar pela resposta; classe com poucos exemplos vai junto com a mais comum
        contagem = {v: (y == v).sum() for v in set(y)}
        mais_comum = max(contagem, key=contagem.get)
        estrato = np.array([v if contagem[v] >= partes else mais_comum for v in y])
        # cada item (com todas as revisões) fica inteiro no treino ou no teste
        grupos = [a.item or str(i) for i, a in enumerate(amostras)]
        divisor = StratifiedGroupKFold(partes, shuffle=True, random_state=semente)
        for treino, teste in divisor.split(x, estrato, grupos):
            rede = _nova_rede(alvo, semente).fit(x[treino], y[treino])
            previsto[teste] = rede.predict(x[teste])
            treino_acertos.append((rede.predict(x[treino]) == y[treino]).mean())
        regras = np.array([_regra(a, alvo) for a in amostras])
        resultado[alvo] = {
            "rede_teste": float((previsto == y).mean()),
            "rede_treino": float(np.mean(treino_acertos)),
            "regras": float((regras == y).mean()),
        }
        if alvo != "tem_reforco":
            acertos_juntos["rede"] &= previsto == y
            acertos_juntos["regras"] &= regras == y
    resultado["madeiras_as_duas"] = {k: float(v.mean()) for k, v in acertos_juntos.items()}
    resultado["amostras"] = len(amostras)
    return resultado


def _com_padrao(amostras: list[Amostra]) -> list[Amostra]:
    """Só os paletes com reforço que seguem o padrão: é com eles que a rede aprende o padrão."""
    return [a for a in amostras if a.padrao and a.padrao != OUTRO]


def avaliar_padrao(amostras: list[Amostra], partes: int = 5, semente: int = 0) -> dict:
    """Acerto do padrão de reforço no TESTE × "usar sempre o padrão mais comum do treino"."""
    com = _com_padrao(amostras)
    x = _matriz(com)
    y = np.array([a.padrao for a in com])
    previsto = np.empty(len(y), dtype=object)
    mais_comum = np.empty(len(y), dtype=object)
    contagem = {v: (y == v).sum() for v in set(y)}
    topo = max(contagem, key=contagem.get)
    estrato = np.array([v if contagem[v] >= partes else topo for v in y])
    grupos = [a.item or str(i) for i, a in enumerate(com)]
    divisor = StratifiedGroupKFold(partes, shuffle=True, random_state=semente)
    for treino, teste in divisor.split(x, estrato, grupos):
        rede = _nova_rede("padrao", semente).fit(x[treino], y[treino])
        previsto[teste] = rede.predict(x[teste])
        valores, vezes = np.unique(y[treino], return_counts=True)
        mais_comum[teste] = valores[vezes.argmax()]
    return {"amostras": len(com), "padroes": len(contagem),
            "rede_teste": float((previsto == y).mean()),
            "mais_comum": float((mais_comum == y).mean())}


@dataclass
class ModeloPalete:
    redes: dict

    def propor(self, largura: float, comprimento: float, esp: float | None = None,
               pedido_kg: float | None = None) -> dict:
        """Proposta da rede para um palete (lado menor, lado maior)."""
        largura, comprimento = sorted((largura, comprimento))
        x = np.array([entradas(largura, comprimento, esp, pedido_kg)])
        reforco = self.redes["tem_reforco"]
        chance = float(reforco.predict_proba(x)[0][list(reforco.classes_).index(1)]) \
            if 1 in reforco.classes_ else 0.0
        cima = int(self.redes["madeiras_cima"].predict(x)[0])
        baixo = int(self.redes["madeiras_baixo"].predict(x)[0])
        padrao = ""
        if chance >= 0.5 and "padrao" in self.redes:
            padrao = str(self.redes["padrao"].predict(x)[0])
        elif chance >= 0.5:  # só um padrão nos exemplos: é ele (não há o que escolher)
            padrao = self.redes.get("padrao_unico", "")
        return {
            "madeiras_cima": cima,
            "madeiras_baixo": baixo,
            "chance_reforco": round(chance, 2),
            "padrao_reforco": padrao,
            "reforcos": pecas_do_padrao(padrao, largura, cima, baixo),
        }


def treinar(amostras: list[Amostra], semente: int = 0) -> ModeloPalete:
    x = _matriz(amostras)
    redes = {
        alvo: _nova_rede(alvo, semente).fit(x, np.array([getattr(a, alvo) for a in amostras]))
        for alvo in ALVOS
    }
    com = _com_padrao(amostras)
    padroes = {a.padrao for a in com}
    if len(padroes) >= 2:
        redes["padrao"] = _nova_rede("padrao", semente).fit(
            _matriz(com), np.array([a.padrao for a in com]))
    elif padroes:
        redes["padrao_unico"] = padroes.pop()
    return ModeloPalete(redes)


def salvar(modelo: ModeloPalete, destino: Path) -> None:
    import joblib

    Path(destino).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(modelo, destino)


def carregar(origem: Path) -> ModeloPalete:
    import joblib

    return joblib.load(origem)


def _pct(v: float) -> str:
    return f"{v:.0%}".rjust(5)


def main(argv: list[str]) -> int:
    amostras = ler_base(Path(argv[1]))
    r = avaliar(amostras)
    print(f"{r['amostras']} desenhos (validação cruzada em 5 partes)")
    print("alvo              regras  rede(teste)  rede(treino)")
    for alvo in ALVOS:
        v = r[alvo]
        print(f"{alvo:<17} {_pct(v['regras'])}   {_pct(v['rede_teste'])}        "
              f"{_pct(v['rede_treino'])}")
    v = r["madeiras_as_duas"]
    print(f"{'madeiras (as 2)':<17} {_pct(v['regras'])}   {_pct(v['rede'])}")
    v = avaliar_padrao(amostras)
    print(f"padrão do reforço ({v['amostras']} paletes, {v['padroes']} padrões): "
          f"sempre o mais comum {_pct(v['mais_comum'])} × rede {_pct(v['rede_teste'])}")
    if len(argv) > 2:
        salvar(treinar(amostras), Path(argv[2]))
        print(f"rede treinada com todos os desenhos e guardada em {argv[2]}")
    return 0


if __name__ == "__main__":
    # Importa pelo nome do pacote: rodando com -m, o módulo se chama "__main__" e a rede
    # salva ficaria com esse nome, sem conseguir abrir dentro do programa.
    from desenho_paletes.rede.modelo import main as _main

    sys.exit(_main(sys.argv))
