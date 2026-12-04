"""Lê a lista de peças dos desenhos que servem para a base (demora: roda em segundo plano).

Servem os completos e os antigos que têm o peso do pedido e as cotas, mesmo sem a medida da
chapa (decisão do usuário, 2026-12-04: nesses a chapa é estimada pelo tamanho do palete).

Uso: python -m desenho_paletes.leitura.pecas_em_lote <pasta> <inventario.csv> <pecas.csv> [proc.]
Em paralelo (4 processos ocupam os 4 núcleos do PC e o deixam lento; 3 deixa folga);
retoma de onde parou se o <pecas.csv> já existir.
Tudo fica em dados/ (fora do Git).
"""

from __future__ import annotations

import csv
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from desenho_paletes.leitura.leitor_pecas import ler_pecas

COLUNAS = ["pasta", "arquivo", "obsoleto", "pecas", "problema"]
# pecas = "4x1052 6x609" (quantidade x comprimento em mm; "?" = número não lido)


def _chave(pdf: Path) -> tuple[str, str, int]:
    """Mesma identificação do inventário: (pasta do cliente, arquivo, obsoleto)."""
    obsoleto = "obsoleto" in pdf.parent.name.lower()
    grupo = (pdf.parent.parent if obsoleto else pdf.parent).name
    return grupo, pdf.name, int(obsoleto)


def _ler(args: tuple[tuple, str]) -> tuple:
    chave, caminho = args
    try:
        pecas = ler_pecas(Path(caminho))
    except Exception as erro:  # um PDF ruim não pode parar as outras centenas
        return (*chave, "", f"erro: {erro.__class__.__name__}")
    texto = " ".join(f"{p.quantidade or '?'}x{p.comprimento_mm}" for p in pecas)
    return (*chave, texto, "" if pecas and "?" not in texto else "incompleto")


def serve_para_a_base(linha: dict) -> bool:
    """Completo, ou antigo com o peso do pedido e o tamanho do palete (cotas)."""
    com_pedido = bool(linha.get("pedido_kg")) and bool(linha.get("palete_menor"))
    return str(linha.get("completo")) == "1" or com_pedido


def main(pasta: Path, inventario: Path, saida: Path, processos: int = 4) -> None:
    caminhos = {_chave(p): p for p in pasta.rglob("*.pdf")}
    with inventario.open(encoding="utf-8-sig") as f:
        escolhidos = {
            (r["pasta"], r["arquivo"], int(r["obsoleto"]))
            for r in csv.DictReader(f, delimiter=";") if serve_para_a_base(r)
        }
    feitos = set()
    if saida.exists():
        with saida.open(encoding="utf-8-sig") as f:
            feitos = {(r["pasta"], r["arquivo"], int(r["obsoleto"]))
                      for r in csv.DictReader(f, delimiter=";")}
    tarefas = [(c, str(caminhos[c])) for c in sorted(escolhidos - feitos) if c in caminhos]
    novo = not saida.exists()
    arquivo = saida.open("a", newline="", encoding="utf-8-sig")
    with arquivo as f, ProcessPoolExecutor(processos) as pool:
        w = csv.writer(f, delimiter=";")
        if novo:
            w.writerow(COLUNAS)
        for i, fut in enumerate(as_completed([pool.submit(_ler, t) for t in tarefas]), 1):
            w.writerow(fut.result())
            f.flush()
            print(f"{i}/{len(tarefas)}", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), *map(int, sys.argv[4:5]))
