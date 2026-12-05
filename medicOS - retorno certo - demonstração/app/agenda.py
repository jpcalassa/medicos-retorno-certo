"""Horários de retorno no posto e o jeito de falar datas com a pessoa."""
from datetime import date, datetime, time, timedelta

from . import banco, regras
from .protocolo import Protocolo

# Posto fictício, aberto todos os dias. Na vida real, estes horários viriam da agenda do posto.
ABRE, ULTIMO, FECHA, INTERVALO = time(7, 30), time(18, 30), time(19), timedelta(minutes=30)
FIM_DA_MADRUGADA = 5      # quem sai da UPA antes das 5h volta no mesmo dia, e não mais de 24 horas depois
DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]


def aberto(momento: datetime) -> bool:
    return ABRE <= momento.time() < FECHA


def abertura(momento: datetime) -> datetime:
    """Quando o posto abre de novo."""
    return datetime.combine(momento.date() + timedelta(days=0 if momento.time() < ABRE else 1), ABRE)


def proximo_horario(posto_id: str, a_partir_de: datetime, paciente_id: int | None = None) -> datetime:
    """Primeiro horário livre do posto a partir do momento pedido. O horário da própria pessoa conta como livre."""
    ocupados = {x["retorno"] for x in banco.todos("SELECT retorno FROM pacientes WHERE posto_id = ? AND retorno IS NOT NULL AND id != ?", posto_id, paciente_id or 0)}
    sobra = (a_partir_de - datetime.combine(a_partir_de.date(), time())) % INTERVALO
    horario = a_partir_de + (INTERVALO - sobra if sobra else timedelta())
    while True:
        if horario.time() > ULTIMO:
            horario = datetime.combine(horario.date() + timedelta(days=1), ABRE)
        horario = max(horario, datetime.combine(horario.date(), ABRE))
        if horario not in ocupados:
            return horario
        horario += INTERVALO


def retorno_sugerido(p: Protocolo, grupo: str, inicio_sintomas: date, posto_id: str, agora: datetime, paciente_id: int | None = None) -> datetime:
    """Próximo retorno de quem acabou de ser examinado. O profissional pode trocar.

    Grupos B e C: no dia seguinte. Grupo A: no 5º dia da doença ou, se ele já chegou, no dia seguinte.
    """
    dia = agora.date() + timedelta(days=0 if agora.hour < FIM_DA_MADRUGADA else 1)
    if regras.ritmo(p, grupo) == "A":
        dia = max(dia, inicio_sintomas + timedelta(days=p.prazos["dia_limite_sem_reavaliacao"] - 1))
    return proximo_horario(posto_id, datetime.combine(dia, time(9)), paciente_id)


def falar(momento: datetime, agora: datetime) -> str:
    """"hoje, às 10h30", "amanhã, às 9h" ou "quarta-feira, dia 9, às 9h"."""
    dias = (momento.date() - agora.date()).days
    dia = {-1: "ontem", 0: "hoje", 1: "amanhã"}.get(dias, f"{DIAS[momento.weekday()]}, dia {momento.day}")
    return f"{dia}, às {regras.hora(momento)}"


def saudacao(agora: datetime) -> str:
    return "Bom dia" if 5 <= agora.hour < 12 else "Boa tarde" if 12 <= agora.hour < 18 else "Boa noite"
