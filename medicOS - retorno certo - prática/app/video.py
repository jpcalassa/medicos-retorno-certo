"""Chamada de vídeo direta entre os dois navegadores (WebRTC).

O servidor só apresenta um lado ao outro. A imagem e o som não passam por aqui e não são gravados.
Quem conecta é sempre a equipe: cada vez que a pessoa entra, a página da equipe faz uma oferta nova.
"""
import secrets
import time
from dataclasses import dataclass, field

from . import config

VALIDADE = 2 * 3600            # segundos
AINDA_ESTA_NA_SALA = 8         # segundos sem notícia até considerar que a pessoa saiu


@dataclass
class Sala:
    token: str
    paciente_id: int
    profissional: str
    criada: float = field(default_factory=time.monotonic)
    entrada: str = ""          # muda cada vez que a pessoa abre a página
    visto: float = 0
    oferta: dict = field(default_factory=dict)       # {"id", "para", "sdp"}, da equipe
    resposta: dict = field(default_factory=dict)     # {"id", "sdp"}, da pessoa
    encerrada: bool = False

    def estado(self) -> dict:
        presente = time.monotonic() - self.visto < AINDA_ESTA_NA_SALA
        return {"entrada": self.entrada if presente else "", "oferta": self.oferta, "resposta": self.resposta, "encerrada": self.encerrada,
                "profissional": self.profissional}


_salas: dict[str, Sala] = {}


def abrir(paciente_id: int, profissional: str) -> Sala:
    for antiga in [s for s in _salas.values() if s.paciente_id == paciente_id or time.monotonic() - s.criada > VALIDADE]:
        antiga.encerrada = True
        _salas.pop(antiga.token)
    sala = Sala(secrets.token_urlsafe(16), paciente_id, profissional)
    _salas[sala.token] = sala
    return sala


def achar(token: str) -> Sala | None:
    sala = _salas.get(token)
    return sala if sala and time.monotonic() - sala.criada < VALIDADE else None


def servidores() -> list[dict]:
    """STUN descobre o caminho direto. TURN é o desvio para redes que bloqueiam esse caminho."""
    lista = [{"urls": config.STUN}]
    if config.TURN:
        lista.append({"urls": config.TURN.split(","), "username": config.TURN_USUARIO, "credential": config.TURN_SENHA})
    return lista
