"""O que acontece sozinho com o passar do tempo.

A cada 5 segundos, confere: quem precisa ser chamado, quem não respondeu, quem faltou ao
retorno, quem foi encaminhado e não chegou, e qual alerta o dono não atendeu.
"""
import asyncio
import logging
from datetime import datetime, time, timedelta

from . import alertas, banco, regras, relogio
from .conversa import Assistente

SEGUNDOS_ENTRE_VOLTAS = 5


async def rodar(assistente: Assistente) -> None:
    while True:
        await dar_uma_volta(assistente)
        await asyncio.sleep(SEGUNDOS_ENTRE_VOLTAS)


async def dar_uma_volta(assistente: Assistente) -> None:
    for paciente in banco.todos("SELECT * FROM pacientes WHERE situacao = 'acompanhando'"):
        try:
            await _cuidar(assistente, paciente)
        except Exception:                           # o problema de uma pessoa não pode parar as outras
            logging.exception("Erro na rotina do paciente %s", paciente["id"])
    _conferir_quem_foi_para_a_urgencia(assistente.p)
    alertas.passar_adiante(assistente.p)


async def _cuidar(assistente: Assistente, paciente: dict) -> None:
    p, agora = assistente.p, relogio.agora()

    motivos = regras.motivos_do_caso(p, alertas.caso_de(paciente), agora)
    horas = p.prazos["horas_para_comecar"]
    if paciente["assistente"] == "novo" and agora - paciente["alta_em"] > timedelta(hours=horas):
        motivos.append(regras.motivo_nao_comecou(horas).model_copy(update={"quando": "primeiro contato"}))
    if motivos:
        alertas.somar(paciente["id"], motivos)

    if paciente["assistente"] != "aceitou":
        return
    contato = banco.um("SELECT * FROM contatos WHERE paciente_id = ? ORDER BY id DESC", paciente["id"])
    if _esta_na_hora(p.grupos[paciente["grupo"]].contatos, paciente, contato, agora):
        return await assistente.chamar(paciente["id"])
    if not contato or contato["terminado_em"]:
        return

    def passou(desde: datetime | None, **prazo) -> bool:
        return bool(desde) and agora - desde >= timedelta(**prazo)

    if contato["falas"]:
        no_meio_de_um_sinal = contato["etapa"] == "pergunta" and contato["pergunta"].startswith("sinal.")
        if passou(contato["ultima_fala"], minutes=p.prazos["minutos_sem_resposta_a_sinal"]) and no_meio_de_um_sinal:
            assistente.parou_de_responder(contato["id"])
        elif passou(contato["ultima_fala"], hours=p.prazos["horas_ate_segunda_tentativa"]):
            assistente.parou_de_responder(contato["id"])
    elif contato["tentativas"] == 1 and passou(contato["ultima_tentativa"], hours=p.prazos["horas_ate_segunda_tentativa"]):
        await assistente.insistir(contato["id"])
    elif contato["tentativas"] >= 2 and passou(contato["ultima_tentativa"], hours=p.prazos["horas_ate_virar_visita"]):
        assistente.desistir(contato["id"])


def _esta_na_hora(horarios: tuple[str, ...], paciente: dict, contato: dict | None, agora: datetime) -> bool:
    """Vale só o horário mais recente do dia. Assim, um contato atrasado não vira silêncio falso."""
    de_hoje = [datetime.combine(agora.date(), time.fromisoformat(h)) for h in horarios]
    passados = [h for h in de_hoje if h <= agora]
    if not passados or paciente["alta_em"] > max(passados):
        return False
    horario = max(passados)
    if not contato:
        return True
    conversou_ha_pouco = contato["ultima_fala"] and contato["ultima_fala"] >= horario - timedelta(hours=3)
    return contato["criado_em"] < horario and not conversou_ha_pouco


def _conferir_quem_foi_para_a_urgencia(p) -> None:
    horas = p.prazos["horas_para_chegar_na_urgencia"]
    for e in banco.todos("SELECT * FROM encaminhamentos WHERE chegou_em IS NULL AND quando <= ?", relogio.agora() - timedelta(hours=horas)):
        unidade = banco.por_id("unidades", e["unidade_id"])["nome"]
        alertas.somar(e["paciente_id"], [regras.motivo_nao_chegou(unidade, horas, alertas.cor_do_encaminhamento(e["paciente_id"])).model_copy(update={"quando": f"encaminhamento {e['id']}"})])
