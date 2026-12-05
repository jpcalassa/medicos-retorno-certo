"""Banco de dados (SQLite): um arquivo só, sem servidor para instalar."""
import json
import secrets
import sqlite3
import threading
from datetime import date, datetime

from pydantic import BaseModel

from . import config

ESQUEMA = """
CREATE TABLE IF NOT EXISTS ajustes (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS unidades (
    id TEXT PRIMARY KEY, tipo TEXT NOT NULL,            -- upa ou ubs
    nome TEXT NOT NULL, endereco TEXT NOT NULL, telefone TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS profissionais (
    id TEXT PRIMARY KEY, nome TEXT NOT NULL,
    papel TEXT NOT NULL,                                -- enfermagem, medicina ou acs
    unidade_id TEXT NOT NULL REFERENCES unidades(id),
    ordem INTEGER NOT NULL);                            -- 1 é quem recebe os alertas; se não atender, passa para a 2

CREATE TABLE IF NOT EXISTS pacientes (
    id INTEGER PRIMARY KEY, nome TEXT NOT NULL, idade INTEGER NOT NULL, telefone TEXT NOT NULL, endereco TEXT NOT NULL,
    grupo TEXT NOT NULL, condicoes JSON NOT NULL, inicio_sintomas DIA NOT NULL,
    urgencia_id TEXT NOT NULL REFERENCES unidades(id), posto_id TEXT NOT NULL REFERENCES unidades(id),
    alta_em MOMENTO NOT NULL, retorno MOMENTO, examinado_em MOMENTO, sem_febre_desde MOMENTO,
    assistente TEXT NOT NULL DEFAULT 'novo',            -- novo, aceitou, recusou ou parou
    canal TEXT,                                         -- último canal usado pela pessoa
    sessao TEXT,                                        -- última sessão aberta na página
    situacao TEXT NOT NULL DEFAULT 'acompanhando');     -- acompanhando, na_urgencia, encerrado ou saiu (retirou o consentimento)

CREATE TABLE IF NOT EXISTS cartoes (codigo TEXT PRIMARY KEY, numero INTEGER NOT NULL, paciente_id INTEGER REFERENCES pacientes(id));

CREATE TABLE IF NOT EXISTS exames (
    id INTEGER PRIMARY KEY, paciente_id INTEGER NOT NULL REFERENCES pacientes(id), quando MOMENTO NOT NULL,
    unidade_id TEXT NOT NULL, hematocrito REAL, plaquetas INTEGER, anotacao TEXT NOT NULL DEFAULT '');

CREATE TABLE IF NOT EXISTS contatos (                   -- uma conversa do dia
    id INTEGER PRIMARY KEY, paciente_id INTEGER NOT NULL REFERENCES pacientes(id), criado_em MOMENTO NOT NULL,
    origem TEXT NOT NULL,                               -- rotina ou paciente
    etapa TEXT NOT NULL,                                -- relato, pergunta, conferir, corrigir, alarme ou fim
    pergunta TEXT NOT NULL DEFAULT '',                  -- a pergunta que espera resposta
    perguntados JSON NOT NULL, falas JSON NOT NULL, botoes JSON NOT NULL, correcoes INTEGER NOT NULL DEFAULT 0,
    avisou INTEGER NOT NULL DEFAULT 0,                  -- 1: já disse que a equipe responde a pergunta
    achados JSON, avaliacao JSON,
    tentativas INTEGER NOT NULL DEFAULT 0, ultima_tentativa MOMENTO, ultima_fala MOMENTO, terminado_em MOMENTO);

CREATE TABLE IF NOT EXISTS mensagens (
    id INTEGER PRIMARY KEY, paciente_id INTEGER NOT NULL REFERENCES pacientes(id), contato_id INTEGER, quando MOMENTO NOT NULL,
    autor TEXT NOT NULL,                                -- assistente ou pessoa
    canal TEXT, sessao TEXT, tipo TEXT NOT NULL,        -- texto, audio ou botao
    frase TEXT NOT NULL DEFAULT '',                     -- nome da frase aprovada que o assistente usou
    texto TEXT NOT NULL, opcoes JSON, link TEXT NOT NULL DEFAULT '', entrega TEXT NOT NULL DEFAULT '');

CREATE TABLE IF NOT EXISTS leituras (                   -- tudo o que entrou e saiu da IA
    id INTEGER PRIMARY KEY, contato_id INTEGER NOT NULL REFERENCES contatos(id), quando MOMENTO NOT NULL, rodada INTEGER NOT NULL,
    leitor TEXT NOT NULL, modelo TEXT NOT NULL, entrada TEXT NOT NULL, saida JSON NOT NULL,
    segundos REAL NOT NULL, tokens_entrada INTEGER NOT NULL, tokens_saida INTEGER NOT NULL, erro TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS alertas (
    id INTEGER PRIMARY KEY, paciente_id INTEGER NOT NULL REFERENCES pacientes(id),
    cor TEXT NOT NULL, destino TEXT NOT NULL,           -- equipe ou acs
    motivos JSON NOT NULL, conferidos JSON NOT NULL,    -- conferidos: motivos que o profissional já viu ao mudar a cor
    criado_em MOMENTO NOT NULL, desde MOMENTO NOT NULL, -- desde: quando chegou à cor atual
    dono_id TEXT,                                       -- quem responde por ele, desde que nasce
    assumido_em MOMENTO,                                -- quando o dono atendeu de verdade
    passou_em MOMENTO,                                  -- quando passou para outra pessoa, porque o dono não atendeu
    resolvido_em MOMENTO, resolvido_por TEXT, desfecho TEXT, justificativa TEXT, resumo_certo TEXT);

CREATE TABLE IF NOT EXISTS encaminhamentos (
    id INTEGER PRIMARY KEY, paciente_id INTEGER NOT NULL REFERENCES pacientes(id), unidade_id TEXT NOT NULL,
    por TEXT NOT NULL, quando MOMENTO NOT NULL, resumo TEXT NOT NULL, chegou_em MOMENTO);

CREATE TABLE IF NOT EXISTS registro (                   -- quem fez o quê, quando e por quê
    id INTEGER PRIMARY KEY, quando MOMENTO NOT NULL, quem TEXT NOT NULL, acao TEXT NOT NULL, paciente_id INTEGER, detalhe TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS vistos (                     -- até onde cada profissional já viu cada pessoa. O que vier depois é novo na fila
    profissional_id TEXT NOT NULL, paciente_id INTEGER NOT NULL, ultima_mensagem INTEGER NOT NULL, ultimo_registro INTEGER NOT NULL,
    PRIMARY KEY (profissional_id, paciente_id));

CREATE TABLE IF NOT EXISTS inscricoes_push (
    endpoint TEXT PRIMARY KEY, paciente_id INTEGER NOT NULL REFERENCES pacientes(id), dados JSON NOT NULL);

CREATE INDEX IF NOT EXISTS i_contatos ON contatos(paciente_id);
CREATE INDEX IF NOT EXISTS i_mensagens ON mensagens(paciente_id);
CREATE INDEX IF NOT EXISTS i_alertas ON alertas(paciente_id);
"""

# Como cada tipo de coluna entra e sai do banco.
sqlite3.register_adapter(datetime, lambda d: d.isoformat(" ", "seconds"))
sqlite3.register_adapter(date, lambda d: d.isoformat())
for _tipo in (dict, list):
    sqlite3.register_adapter(_tipo, lambda v: json.dumps(v, ensure_ascii=False, default=str))
sqlite3.register_converter("MOMENTO", lambda b: datetime.fromisoformat(b.decode()))
sqlite3.register_converter("DIA", lambda b: date.fromisoformat(b.decode()))
sqlite3.register_converter("JSON", lambda b: json.loads(b))

_con: sqlite3.Connection | None = None
_um_por_vez = threading.Lock()          # a conexão é uma só, e duas partes do servidor não podem usá-la ao mesmo tempo


def abrir(caminho=None) -> None:
    global _con
    if _con:
        _con.close()
    _con = sqlite3.connect(caminho or config.BANCO, detect_types=sqlite3.PARSE_DECLTYPES, check_same_thread=False, isolation_level=None)
    _con.row_factory = lambda cursor, linha: {c[0]: v for c, v in zip(cursor.description, linha)}
    _con.execute("PRAGMA journal_mode=WAL")
    _con.execute("PRAGMA foreign_keys=ON")
    _con.executescript(ESQUEMA)
    if any(c["name"] == "whatsapp" for c in _con.execute("PRAGMA table_info(pacientes)")):
        # Bancos anteriores guardavam um vínculo externo. Preserva os casos e o histórico.
        _con.executescript("""
            BEGIN IMMEDIATE;
            DROP TABLE IF EXISTS whatsapp_recebidas;
            DROP TABLE IF EXISTS whatsapp_confirmando;
            ALTER TABLE pacientes DROP COLUMN whatsapp;
            COMMIT;
        """)


def todos(sql: str, *valores) -> list[dict]:
    with _um_por_vez:
        return _con.execute(sql, valores).fetchall()


def um(sql: str, *valores) -> dict | None:
    linhas = todos(sql + " LIMIT 1", *valores)
    return linhas[0] if linhas else None


def executar(sql: str, *valores) -> int:
    """Devolve o número da linha criada, quando cria uma."""
    with _um_por_vez:
        return _con.execute(sql, valores).lastrowid


def _pronto(valor):
    return valor.model_dump(mode="json") if isinstance(valor, BaseModel) else valor


# Os nomes de tabela e coluna vêm sempre do código, nunca de quem usa o sistema.
def inserir(tabela: str, **campos) -> int:
    nomes, vagas = ", ".join(campos), ", ".join("?" * len(campos))
    return executar(f"INSERT INTO {tabela} ({nomes}) VALUES ({vagas})", *map(_pronto, campos.values()))


def atualizar(tabela: str, id_: int | str, **campos) -> None:
    trocas = ", ".join(f"{c} = ?" for c in campos)
    executar(f"UPDATE {tabela} SET {trocas} WHERE id = ?", *map(_pronto, campos.values()), id_)


def por_id(tabela: str, id_: int | str) -> dict | None:
    return um(f"SELECT * FROM {tabela} WHERE id = ?", id_)


def ajuste(chave: str, padrao: str = "") -> str:
    linha = um("SELECT valor FROM ajustes WHERE chave = ?", chave)
    return linha["valor"] if linha else padrao


def guardar_ajuste(chave: str, valor: str) -> None:
    executar("INSERT INTO ajustes VALUES (?, ?) ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor", chave, valor)


def identidade() -> str:
    """Muda quando o banco é apagado. A numeração das pessoas recomeça, e uma sessão antiga não pode cair em outra pessoa."""
    if not ajuste("identidade"):
        executar("INSERT OR IGNORE INTO ajustes VALUES ('identidade', ?)", secrets.token_hex(8))
    return ajuste("identidade")


def limpar() -> None:
    """Apaga tudo, para recomeçar a demonstração. Os cartões voltam a ser criados com os mesmos códigos."""
    executar("PRAGMA foreign_keys=OFF")
    for t in todos("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"):
        executar(f"DELETE FROM {t['name']}")
    executar("PRAGMA foreign_keys=ON")
