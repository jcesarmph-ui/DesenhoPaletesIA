"""Onde o GERAR DESENHO guarda o PDF: a pasta que a marcenaria consulta, dividida por cliente.

Regras do usuário (2026-12-04):

- a pasta da rede tem uma subpasta por cliente grande, pelo código do cliente
  ("50-30-XXXX <cliente>" para o cliente 30); clientes menores ficam na "50-99-XXXX …";
- o **nº do desenho é "50-" + o código do item** (item 99-1197 → desenho 50-99-1197), com o
  número em 4 algarismos (50-06-0004);
- revisão nova (rev C) entra na pasta do cliente e a **anterior vai para OBSOLETO** (é assim que
  as pastas já estão);
- enquanto o programa está em teste, a "pasta da marcenaria" é uma cópia em
  ``dados/desenhos_gerados`` (mesmas subpastas). Para usar a da rede, escrever o caminho dela
  em ``dados/pasta_marcenaria.txt``.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

LOCAL = "desenhos_gerados"
CONFIGURACAO = "pasta_marcenaria.txt"
OBSOLETO = "OBSOLETO"
_CODIGO = re.compile(r"(?<!\d)(\d{2})\s*-\s*(\d{1,4})(?!\d)")


def numero_do_desenho(codigo_item: str) -> str | None:
    """'99-1124 (BLK000087)' → '50-99-1124'; '30-77' → '50-30-0077'. Sem código: None."""
    m = _CODIGO.search(codigo_item or "")
    if not m:
        return None
    return f"50-{m.group(1)}-{int(m.group(2)):04d}"


def cliente_do_desenho(numero: str) -> str:
    """'50-30-1570' → '30' (sem o padrão: '99', os diversos)."""
    m = re.match(r"\s*50-(\d{2})-", numero)
    return m.group(1) if m else "99"


def raiz(pasta_dados: Path) -> Path:
    """A pasta da marcenaria: a do arquivo de configuração ou a cópia local de teste."""
    conf = Path(pasta_dados) / CONFIGURACAO
    if conf.exists():
        caminho = conf.read_text(encoding="utf-8").strip()
        if caminho:
            return Path(caminho)
    return Path(pasta_dados) / LOCAL


def pasta_do_cliente(base: Path, numero: str) -> Path:
    """A subpasta do cliente ("50-30-XXXX Itaesbra"); cliente sem pasta ganha uma nova."""
    cliente = cliente_do_desenho(numero)
    base = Path(base)
    if base.exists():
        for p in sorted(base.iterdir()):
            if p.is_dir() and p.name.startswith(f"50-{cliente}-"):
                return p
    return base / f"50-{cliente}-XXXX"


def _letra(nome: str, numero: str) -> str | None:
    """Letra da revisão do arquivo se ele é deste desenho ('50-30-0226  rev B.pdf' → 'B';
    sem 'rev' → 'A'); de outro desenho: None."""
    m = re.fullmatch(re.escape(numero) + r"(?:\s+rev\.?\s*([A-Za-z]))?\.pdf", nome.strip(),
                     re.I)
    if not m:
        return None
    return (m.group(1) or "A").upper()


def revisao_anterior(pasta: Path, numero: str, letra_nova: str) -> Path | None:
    """O arquivo da revisão mais recente do desenho que é anterior à nova (para ler a tabela
    de revisões dele); sem nenhum: None."""
    pasta = Path(pasta)
    if not pasta.exists():
        return None
    achados = []
    for arq in pasta.iterdir():
        letra = _letra(arq.name, numero) if arq.is_file() else None
        if letra is not None and letra < letra_nova.upper():
            achados.append((letra, arq))
    return max(achados)[1] if achados else None


def mover_anteriores(pasta: Path, numero: str, letra_nova: str) -> list[Path]:
    """Revisões anteriores do desenho → subpasta OBSOLETO (sem apagar nada: se já existe um
    arquivo com o mesmo nome lá, o movido ganha ' (2)', ' (3)'…)."""
    pasta = Path(pasta)
    movidos = []
    if not pasta.exists():
        return movidos
    for arq in sorted(pasta.iterdir()):
        letra = _letra(arq.name, numero) if arq.is_file() else None
        if letra is None or letra >= letra_nova.upper():
            continue
        obsoleto = pasta / OBSOLETO
        obsoleto.mkdir(exist_ok=True)
        alvo, n = obsoleto / arq.name, 2
        while alvo.exists():
            alvo = obsoleto / f"{arq.stem} ({n}){arq.suffix}"
            n += 1
        shutil.move(str(arq), str(alvo))
        movidos.append(alvo)
    return movidos
