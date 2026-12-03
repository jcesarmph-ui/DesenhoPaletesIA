"""Repositório do Manual de regras (SQLite).

Cada aprendizado sobre o palete vira uma regra escrita: o quê (texto), por quê (motivo), um
exemplo e de onde veio (origem). Padrão dos programas novos (sem trava do programa inteiro):
- cada regra tem **versão + quem salvou + quando**; salvar em cima de uma versão que já não é a
  atual levanta `ConflitoDeEdicao` (a tela pergunta "Ver o que foi salvo" / "Salvar o meu por
  cima" / "Voltar");
- excluir manda para a **Lixeira** (exclusão lógica); de lá restaura ou exclui de vez;
- banco pensado para a pasta da rede: journal tradicional (nunca WAL), `busy_timeout`,
  transações curtas e **backup diário** automático em `backup/` (guarda as últimas cópias).
"""

from __future__ import annotations

import sqlite3
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

VERSAO_ESQUEMA = 1
BACKUPS_GUARDADOS = 10
CAMPOS_EDITAVEIS = ("titulo", "regra", "motivo", "exemplo", "origem", "ativa")

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS metadados (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS regras (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    titulo      TEXT NOT NULL,
    regra       TEXT NOT NULL,
    motivo      TEXT NOT NULL DEFAULT '',
    exemplo     TEXT NOT NULL DEFAULT '',
    origem      TEXT NOT NULL DEFAULT '',
    ativa       INTEGER NOT NULL DEFAULT 1,
    excluida    INTEGER NOT NULL DEFAULT 0,
    versao      INTEGER NOT NULL DEFAULT 1,
    criada_por  TEXT NOT NULL,
    criada_em   TEXT NOT NULL,
    salva_por   TEXT NOT NULL,
    salva_em    TEXT NOT NULL
);
"""


class ConflitoDeEdicao(Exception):
    """Outra pessoa salvou a regra depois de ela ter sido aberta; `atual` é o que está no banco."""

    def __init__(self, atual: Regra):
        super().__init__(f"A regra {atual.id} já está na versão {atual.versao}.")
        self.atual = atual


@dataclass(frozen=True)
class Regra:
    id: int
    titulo: str
    regra: str
    motivo: str
    exemplo: str
    origem: str
    ativa: bool
    excluida: bool
    versao: int
    criada_por: str
    criada_em: str  # data e hora ISO (a tela mostra dd/mm/aaaa hh:mm)
    salva_por: str
    salva_em: str


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _comparavel(texto: str) -> str:
    """Sem maiúsculas nem acentos, para a busca achar "Pes" em "Pés"."""
    sem = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sem.casefold()


class RepositorioRegras:
    def __init__(self, caminho: Path):
        self._caminho = Path(caminho)
        self._caminho.parent.mkdir(parents=True, exist_ok=True)
        self._con = sqlite3.connect(self._caminho, timeout=15)
        self._con.row_factory = sqlite3.Row
        self._con.execute("PRAGMA journal_mode=DELETE")  # nunca WAL: não funciona em rede
        self._con.execute("PRAGMA busy_timeout=15000")
        with self._con:
            self._con.executescript(_ESQUEMA)
            self._con.execute(
                "INSERT OR IGNORE INTO metadados VALUES ('versao_esquema', ?)",
                (str(VERSAO_ESQUEMA),),
            )
        self._backup_diario()

    def fechar(self) -> None:
        self._con.close()

    # ---- consulta -------------------------------------------------------------------------
    def obter(self, id_: int) -> Regra:
        linha = self._con.execute("SELECT * FROM regras WHERE id = ?", (id_,)).fetchone()
        if linha is None:
            raise KeyError(id_)
        return self._regra(linha)

    def listar(self, lixeira: bool = False, busca: str = "") -> list[Regra]:
        """Regras fora (ou dentro) da Lixeira, em ordem de título; busca em qualquer campo."""
        linhas = self._con.execute(
            "SELECT * FROM regras WHERE excluida = ? ORDER BY titulo COLLATE NOCASE, id",
            (int(lixeira),),
        ).fetchall()
        regras = [self._regra(lin) for lin in linhas]
        alvo = _comparavel(busca.strip())
        if alvo:
            regras = [
                r for r in regras
                if alvo in _comparavel(" ".join((r.titulo, r.regra, r.motivo, r.exemplo, r.origem)))
            ]
        return regras

    # ---- gravação -------------------------------------------------------------------------
    def criar(
        self, usuario: str, titulo: str, regra: str,
        motivo: str = "", exemplo: str = "", origem: str = "",
    ) -> Regra:
        if not titulo.strip() or not regra.strip():
            raise ValueError("Título e texto da regra são obrigatórios.")
        agora = _agora()
        with self._con:
            cur = self._con.execute(
                "INSERT INTO regras (titulo, regra, motivo, exemplo, origem, criada_por, criada_em,"
                " salva_por, salva_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (titulo.strip(), regra.strip(), motivo, exemplo, origem,
                 usuario, agora, usuario, agora),
            )
        return self.obter(cur.lastrowid)

    def salvar(
        self, usuario: str, id_: int, versao_aberta: int, por_cima: bool = False, **valores
    ) -> Regra:
        """Grava as mudanças e sobe a versão. Sem `por_cima`, recusa se a versão mudou."""
        invalidos = set(valores) - set(CAMPOS_EDITAVEIS)
        if invalidos:
            raise ValueError(f"Campo desconhecido: {', '.join(sorted(invalidos))}")
        for campo in ("titulo", "regra"):
            if campo in valores and not str(valores[campo]).strip():
                raise ValueError("Título e texto da regra são obrigatórios.")
        with self._con:  # transação curta: confere a versão e grava juntos
            atual = self.obter(id_)
            if atual.versao != versao_aberta and not por_cima:
                raise ConflitoDeEdicao(atual)
            dados = {k: (int(v) if k == "ativa" else v) for k, v in valores.items()}
            dados |= {"versao": atual.versao + 1, "salva_por": usuario, "salva_em": _agora()}
            colunas = ", ".join(f"{k} = ?" for k in dados)
            self._con.execute(f"UPDATE regras SET {colunas} WHERE id = ?", (*dados.values(), id_))
        return self.obter(id_)

    def excluir(self, usuario: str, id_: int) -> None:
        """Manda para a Lixeira."""
        self._marcar_excluida(usuario, id_, True)

    def restaurar(self, usuario: str, id_: int) -> None:
        """Tira da Lixeira."""
        self._marcar_excluida(usuario, id_, False)

    def excluir_de_vez(self, id_: int) -> None:
        """Apaga para sempre — só o que já está na Lixeira."""
        with self._con:
            self._con.execute("DELETE FROM regras WHERE id = ? AND excluida = 1", (id_,))

    # ---- apoio ----------------------------------------------------------------------------
    def _marcar_excluida(self, usuario: str, id_: int, excluida: bool) -> None:
        with self._con:
            self._con.execute(
                "UPDATE regras SET excluida = ?, versao = versao + 1, salva_por = ?, salva_em = ?"
                " WHERE id = ?",
                (int(excluida), usuario, _agora(), id_),
            )

    @staticmethod
    def _regra(linha: sqlite3.Row) -> Regra:
        d = dict(linha)
        d["ativa"], d["excluida"] = bool(d["ativa"]), bool(d["excluida"])
        return Regra(**d)

    def _backup_diario(self) -> None:
        """Uma cópia por dia em backup/ (API de backup do SQLite); guarda as últimas."""
        pasta = self._caminho.parent / "backup"
        destino = pasta / f"{self._caminho.stem}_{date.today():%Y-%m-%d}.db"
        if destino.exists():
            return
        pasta.mkdir(exist_ok=True)
        copia = sqlite3.connect(destino)
        try:
            self._con.backup(copia)
        finally:
            copia.close()
        antigas = sorted(pasta.glob(f"{self._caminho.stem}_*.db"))[:-BACKUPS_GUARDADOS]
        for velha in antigas:
            velha.unlink()
