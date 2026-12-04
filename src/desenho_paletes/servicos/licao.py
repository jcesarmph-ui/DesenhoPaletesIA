"""Registrar lição: um palete que deu problema vira regra no manual e exemplo para a rede.

Etapa 6, 1ª parte (usuário, 2026-12-04): quando um palete quebra, faz barriga ou sai reforçado
demais, a pessoa registra o que aprendeu. O programa então:
1. cria uma **regra no Manual de regras** (o quê, por quê, exemplo com o palete do problema e a
   correção; origem = quem registrou, quando e o tipo do problema);
2. se a pessoa ajustou a proposta na tela para mostrar a correção, guarda o palete corrigido
   como **exemplo aprovado** (`servicos.aprendizado`) — a rede é retreinada depois (a tela
   chama `aprendizado.retreinar`, com o cursor de espera);
3. anota a lição em `licoes.csv` (o que o programa tinha proposto × a correção), para consulta.

Nada aqui conhece a tela. Tudo fica em dados/ (fora do Git, ADR 0002).
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from desenho_paletes.servicos import aprendizado
from desenho_paletes.servicos.proposta import PropostaCompleta

TIPOS = ("Quebrou", "Fez barriga", "Reforçado demais", "Outro problema")
ARQUIVO = "licoes.csv"
COLUNAS = ["regra_id", "quando", "quem", "tipo", "desenho", "esp", "larg", "comp",
           "pedido_kg", "pilhas", "proposta_do_programa", "correcao", "ajustes"]
_NOMES = {"cima": "madeira de cima", "baixo": "madeira de baixo", "reforco": "reforço"}


@dataclass(frozen=True)
class Licao:
    tipo: str  # um de TIPOS
    titulo: str
    regra: str  # o que aprendemos
    motivo: str = ""  # por quê
    desenho: str = ""  # nº do desenho que deu problema (se houver)


def _num(v: float) -> str:
    return f"{v:g}".replace(".", ",")


def descrever_pedido(pr: PropostaCompleta) -> str:
    p = pr.pedido
    return (f"chapa {_num(p.esp)} x {_num(p.larg)} x {_num(p.comp)}, pedido {_num(p.pedido_kg)}"
            f" kg, {p.pilhas} pilha(s), palete {_num(pr.largura)} x {_num(pr.comprimento)}")


def descrever_palete(pr: PropostaCompleta) -> str:
    """'3 × 2000 madeira de cima, 3 × 1000 madeira de baixo, 6 × 150 reforço'."""
    return ", ".join(f"{q} × {_num(c)} {_NOMES[t]}" for q, c, t in pr.lista)


def registrar_licao(repo, pasta: Path, licao: Licao, quem: str,
                    correcao: PropostaCompleta | None = None,
                    original: PropostaCompleta | None = None):
    """Cria a regra (e, com `correcao`, o exemplo aprovado e a linha em licoes.csv).

    `original` = o que o programa tinha proposto (sem os ajustes da pessoa). Devolve a regra.
    """
    if licao.tipo not in TIPOS:
        raise ValueError("Escolha o que aconteceu com o palete.")
    exemplo = []
    if licao.desenho.strip():
        exemplo.append(f"Desenho com problema: {licao.desenho.strip()}.")
    if correcao is not None:
        exemplo.append(f"Pedido: {descrever_pedido(correcao)}.")
        if original is not None:
            exemplo.append(f"O programa tinha proposto: {descrever_palete(original)}.")
        exemplo.append(f"Correção: {descrever_palete(correcao)}"
                       + (f" (ajustes: {correcao.ajustes.texto()})." if correcao.ajustes.texto()
                          else "."))
    agora = datetime.now()
    regra = repo.criar(
        quem, licao.titulo, licao.regra, motivo=licao.motivo.strip(),
        exemplo="\n".join(exemplo),
        origem=f"Lição registrada por {quem} em {agora:%d/%m/%Y} — {licao.tipo}",
    )
    if correcao is not None:
        aprendizado.registrar(pasta, correcao, f"lição {regra.id}", quem)
        _anotar(pasta, {
            "regra_id": regra.id, "quando": f"{agora:%d/%m/%Y %H:%M}", "quem": quem,
            "tipo": licao.tipo, "desenho": licao.desenho.strip(),
            "esp": correcao.pedido.esp, "larg": correcao.pedido.larg,
            "comp": correcao.pedido.comp, "pedido_kg": correcao.pedido.pedido_kg,
            "pilhas": correcao.pedido.pilhas,
            "proposta_do_programa": descrever_palete(original) if original else "",
            "correcao": descrever_palete(correcao), "ajustes": correcao.ajustes.texto(),
        })
    return regra


def ler_licoes(pasta: Path) -> list[dict]:
    caminho = Path(pasta) / ARQUIVO
    if not caminho.exists():
        return []
    with caminho.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def _anotar(pasta: Path, linha: dict) -> None:
    caminho = Path(pasta) / ARQUIVO
    novo = not caminho.exists()
    with caminho.open("a", newline="", encoding="utf-8-sig" if novo else "utf-8") as f:
        w = csv.DictWriter(f, COLUNAS, delimiter=";")
        if novo:
            w.writeheader()
        w.writerow(linha)
