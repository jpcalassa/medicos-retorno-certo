"""O relógio do sistema, com um avanço que só é usado na demonstração."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import banco

FUSO = ZoneInfo("America/Sao_Paulo")


def _de_verdade() -> datetime:
    return datetime.now(FUSO).replace(tzinfo=None, microsecond=0)


def avanco() -> timedelta:
    return timedelta(seconds=int(banco.ajuste("avanco_do_relogio", "0")))


def agora() -> datetime:
    return _de_verdade() + avanco()


def ir_para(momento: datetime) -> None:
    banco.guardar_ajuste("avanco_do_relogio", str(round((momento - _de_verdade()).total_seconds())))


def avancar(tempo: timedelta) -> None:
    banco.guardar_ajuste("avanco_do_relogio", str(round((avanco() + tempo).total_seconds())))
