"""Lê a lista de peças de todos os desenhos completos do inventário (demora: roda em segundo plano).

Uso: python -m desenho_paletes.leitura.pecas_em_lote <pasta> <inventario.csv> <pecas.csv>
Em paralelo (4 processos); retoma de onde parou se o <pecas.csv> já existir.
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


def main(pasta: Path, inventario: Path, saida: Path) -> None:
    caminhos = {_chave(p): p for p in pasta.rglob("*.pdf")}
    with inventario.open(encoding="utf-8-sig") as f:
        completos = {
            (r["pasta"], r["arquivo"], int(r["obsoleto"]))
            for r in csv.DictReader(f, delimiter=";") if r["completo"] == "1"
        }
    feitos = set()
    if saida.exists():
        with saida.open(encoding="utf-8-sig") as f:
            feitos = {(r["pasta"], r["arquivo"], int(r["obsoleto"]))
                      for r in csv.DictReader(f, delimiter=";")}
    tarefas = [(c, str(caminhos[c])) for c in sorted(completos - feitos) if c in caminhos]
    novo = not saida.exists()
    with saida.open("a", newline="", encoding="utf-8-sig") as f, ProcessPoolExecutor(4) as pool:
        w = csv.writer(f, delimiter=";")
        if novo:
            w.writerow(COLUNAS)
        for i, fut in enumerate(as_completed([pool.submit(_ler, t) for t in tarefas]), 1):
            w.writerow(fut.result())
            f.flush()
            print(f"{i}/{len(tarefas)}", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
