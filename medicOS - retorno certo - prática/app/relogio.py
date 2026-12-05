"""O relógio do sistema: o horário de Brasília."""
from datetime import datetime
from zoneinfo import ZoneInfo

FUSO = ZoneInfo("America/Sao_Paulo")


def agora() -> datetime:
    return datetime.now(FUSO).replace(tzinfo=None, microsecond=0)
