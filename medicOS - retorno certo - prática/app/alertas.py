"""Alertas: cada pessoa tem no máximo um aberto, e todo alerta já nasce com dono.

A cor sobe sozinha. Só um profissional baixa a cor ou resolve, e sempre diz por quê.
"""
from datetime import timedelta

from . import agenda, banco, regras, relogio
from .modelos import PESO, URGENTES, Caso, Exame, Motivo
from .protocolo import Protocolo

# O que o profissional da UBS pode decidir, e o que o agente comunitário conta da visita.
DECISOES = {
    "urgencia": "Ir para a UPA",
    "retorno": "Voltar à UBS",
    "visita": "Receber visita do ACS",
    "plano": "Manter o acompanhamento",
    "encerrado": "Encerrar",
}
VISITAS = {
    "visita_feita": "Visita feita, sem sinais de perigo",
    "visita_precisa": "Visita feita, precisa da equipe",
}

# Motivos que viram tarefa do agente comunitário. Faltar ao retorno não tira a tarefa dele. Qualquer outro motivo leva o alerta para a equipe.
DO_AGENTE = {"silencio", "visita_pedida"}

CONSENTIU = "leu o consentimento, e a pessoa concordou"


def _destino(motivos) -> str:
    regras_do_alerta = {m.regra for m in motivos}
    return "acs" if regras_do_alerta & DO_AGENTE and regras_do_alerta <= DO_AGENTE | {"faltou"} else "equipe"


def _dono(destino: str, paciente_id: int) -> dict:
    """A primeira pessoa da lista do posto. Se for visita, o agente comunitário. A ordem vem de unidades.yaml."""
    lista = banco.todos("SELECT x.* FROM profissionais x JOIN pacientes p ON p.posto_id = x.unidade_id WHERE p.id = ? AND x.ordem < 1000 ORDER BY x.ordem", paciente_id)
    return next((x for x in lista if (x["papel"] == "acs") == (destino == "acs")), lista[0] if lista else {"id": None, "nome": "a UBS"})


def registrar(quem: str, acao: str, paciente_id: int | None = None, detalhe: str = "") -> None:
    """Histórico do que pessoas e sistema fizeram. Não é editado pelas telas."""
    banco.inserir("registro", quando=relogio.agora(), quem=quem, acao=acao, paciente_id=paciente_id, detalhe=detalhe)


def abriu(profissional: dict, paciente_id: int, o_que: str) -> None:
    """Quem abriu o quê. A tela busca de novo a cada poucos segundos: só a primeira vez entra no registro.

    Cada busca guarda até onde o profissional viu a pessoa. O que vier depois aparece como novo na fila dele.
    """
    ver(profissional["id"], paciente_id)
    if not banco.um("SELECT id FROM registro WHERE paciente_id = ? AND quem = ? AND acao = ?", paciente_id, profissional["nome"], f"abriu {o_que}"):
        registrar(profissional["nome"], f"abriu {o_que}", paciente_id)


def ver(profissional_id: str | None = None, paciente_id: int | None = None) -> None:
    """Guarda a última mensagem e a última linha do registro da pessoa que o profissional já viu. Sem nada, marca tudo de todos.

    Pelo número da linha, e não pela hora: o que chega no mesmo segundo em que ele abriu também aparece como novo.
    """
    banco.executar("""
        INSERT INTO vistos SELECT x.id, p.id, (SELECT coalesce(max(id), 0) FROM mensagens WHERE paciente_id = p.id),
                                              (SELECT coalesce(max(id), 0) FROM registro WHERE paciente_id = p.id)
        FROM profissionais x, pacientes p WHERE coalesce(?, x.id) = x.id AND coalesce(?, p.id) = p.id
        ON CONFLICT (profissional_id, paciente_id) DO UPDATE SET ultima_mensagem = excluded.ultima_mensagem, ultimo_registro = excluded.ultimo_registro""",
        profissional_id, paciente_id)


def caso_de(paciente: dict) -> Caso:
    exames = banco.todos("SELECT quando, hematocrito, plaquetas FROM exames WHERE paciente_id = ?", paciente["id"])
    return Caso(**{c: paciente[c] for c in ("grupo", "inicio_sintomas", "retorno", "examinado_em", "sem_febre_desde")},
                exames=[Exame(**e) for e in exames])


def aberto(paciente_id: int) -> dict | None:
    return banco.um("SELECT * FROM alertas WHERE paciente_id = ? AND resolvido_em IS NULL", paciente_id)


def _ja_resolvidos(paciente_id: int) -> set[str]:
    resolvidos = banco.todos("SELECT motivos FROM alertas WHERE paciente_id = ? AND resolvido_em IS NOT NULL", paciente_id)
    return {Motivo(**m).chave for a in resolvidos for m in a["motivos"]}


def somar(paciente_id: int, motivos: list[Motivo]) -> dict | None:
    """Abre um alerta ou soma os motivos ao que já está aberto."""
    resolvidos = _ja_resolvidos(paciente_id)
    novos = {m.chave: m for m in motivos if m.cor != "azul" and m.chave not in resolvidos}
    atual = aberto(paciente_id)
    if not novos:
        return atual

    agora = relogio.agora()
    if atual is None:
        cor, destino = max((m.cor for m in novos.values()), key=PESO.get), _destino(novos.values())
        dono = _dono(destino, paciente_id)
        id_ = banco.inserir("alertas", paciente_id=paciente_id, cor=cor, destino=destino, dono_id=dono["id"], motivos=_lista(novos.values()),
                            conferidos=[], criado_em=agora, desde=agora)
        registrar("sistema", f"abriu alerta {cor} para {dono['nome']}", paciente_id, "; ".join(m.texto for m in novos.values()))
        return banco.por_id("alertas", id_)

    todos = {Motivo(**m).chave: Motivo(**m) for m in atual["motivos"]} | novos
    # Depois que o profissional mudou a cor, só um motivo que ele ainda não viu pode subir de novo.
    pesam = [m.cor for chave, m in todos.items() if chave not in atual["conferidos"]]
    cor = max([atual["cor"], *pesam], key=PESO.get)
    mudancas = {"motivos": _lista(todos.values()), "destino": _destino(todos.values())}
    if mudancas["destino"] != atual["destino"]:
        mudancas |= {"dono_id": _dono(mudancas["destino"], paciente_id)["id"], "assumido_em": None, "passou_em": None}
    if cor != atual["cor"]:
        # Subiu: o dono precisa atender de novo, já sabendo do motivo novo.
        mudancas |= {"cor": cor, "desde": agora, "assumido_em": None, "passou_em": None}
        registrar("sistema", f"subiu o alerta para {cor}", paciente_id, "; ".join(m.texto for m in novos.values() if m.cor == cor))
    banco.atualizar("alertas", atual["id"], **mudancas)
    return banco.por_id("alertas", atual["id"])


def _lista(motivos) -> list[dict]:
    return [m.model_dump(mode="json") for m in sorted(motivos, key=lambda m: -PESO[m.cor])]


def o_que_mudaria(alerta: dict) -> str:
    """Olha o alerta inteiro: além do relato, conta o que veio do exame, do tempo, da visita e do profissional."""
    if not alerta["conferidos"]:
        return regras.o_que_mudaria([Motivo(**m) for m in alerta["motivos"]], alerta["cor"])
    novos = [m for m in (Motivo(**m) for m in alerta["motivos"]) if m.chave not in alerta["conferidos"] and m.cor in URGENTES]
    if novos and alerta["cor"] in URGENTES:
        escolhida = _cor_escolhida(alerta["paciente_id"])
        return f"Sem {regras.juntar([m.sem for m in novos])}, seria {escolhida + ', a cor' if escolhida else 'a cor'} que o profissional escolheu."
    return "O profissional escolheu esta cor. " + ("Só ele pode baixar." if alerta["cor"] in URGENTES else "Ela só sobe com um motivo novo.")


def _cor_escolhida(paciente_id: int) -> str:
    """A última cor que um profissional escolheu para a pessoa. Toda troca de cor fica no registro (veja mudar_cor)."""
    troca = banco.um("SELECT acao FROM registro WHERE paciente_id = ? AND acao LIKE 'mudou a cor de % para %' ORDER BY id DESC", paciente_id)
    return troca["acao"].rsplit(" ", 1)[-1] if troca else ""


def assumir(alerta: dict, profissional: dict) -> None:
    """A enfermeira abriu Decidir ou ligou. Um pedido de visita continua com o agente comunitário."""
    if alerta["destino"] == "acs":
        return
    banco.atualizar("alertas", alerta["id"], dono_id=profissional["id"], assumido_em=relogio.agora())
    registrar(profissional["nome"], "atendeu o alerta", alerta["paciente_id"])


def mudar_cor(alerta: dict, profissional: dict, cor: str, justificativa: str) -> None:
    """Desacordo do profissional com a cor. Fica registrado, e as regras não desfazem a decisão."""
    banco.atualizar("alertas", alerta["id"], cor=cor, desde=relogio.agora(), conferidos=[Motivo(**m).chave for m in alerta["motivos"]])
    registrar(profissional["nome"], f"mudou a cor de {alerta['cor']} para {cor}", alerta["paciente_id"], justificativa)


def cor_do_encaminhamento(paciente_id: int) -> str:
    """A cor do alerta que a enfermagem resolveu mandando a pessoa à UPA. Vale até a UPA confirmar a chegada."""
    alerta = banco.um("SELECT cor FROM alertas WHERE paciente_id = ? AND desfecho = 'urgencia' ORDER BY id DESC", paciente_id)
    return alerta["cor"] if alerta else "amarelo"


def resolver(alerta: dict, profissional: dict, desfecho: str, justificativa: str, resumo_certo: str = "") -> None:
    agora = relogio.agora()
    dono = {} if alerta["assumido_em"] else {"dono_id": profissional["id"], "assumido_em": agora}
    banco.atualizar("alertas", alerta["id"], resolvido_em=agora, resolvido_por=profissional["id"], desfecho=desfecho,
                    justificativa=justificativa, resumo_certo=resumo_certo, **dono)
    conferida = {"sim": " (a IA entendeu certo)", "nao": " (a IA entendeu errado)"}.get(resumo_certo, "")
    registrar(profissional["nome"], f"resolveu o alerta: {regras.minusculas((DECISOES | VISITAS)[desfecho])}", alerta["paciente_id"], justificativa + conferida)


def passar_adiante(p: Protocolo) -> None:
    """Alerta amarelo ou vermelho que o dono não atendeu no prazo passa para a próxima pessoa do posto.

    O prazo só conta com o posto aberto. Fora do horário, a resposta da pessoa já mandou procurar a UPA.
    """
    agora, minutos = relogio.agora(), p.prazos["minutos_para_assumir_alerta"]
    limite = agora - timedelta(minutes=minutos)
    if not (agenda.aberto(limite) and agenda.aberto(agora)):
        return
    parados = banco.todos("""
        SELECT a.id, a.paciente_id, d.id AS dono_id, d.nome AS dono, d.unidade_id FROM alertas a JOIN profissionais d ON d.id = a.dono_id
        WHERE a.resolvido_em IS NULL AND a.assumido_em IS NULL AND a.cor IN ('amarelo', 'vermelho') AND a.passou_em IS NULL AND a.desde <= ?""", limite)
    for a in parados:
        proxima = banco.um("SELECT * FROM profissionais WHERE unidade_id = ? AND papel != 'acs' AND id != ? AND ordem < 1000 ORDER BY ordem", a["unidade_id"], a["dono_id"])
        if proxima:
            banco.atualizar("alertas", a["id"], dono_id=proxima["id"], passou_em=agora)
            registrar("sistema", f"passou o alerta para {proxima['nome']}", a["paciente_id"], f"{a['dono']} não atendeu em {minutos} minutos")


def apagar_dados(paciente_id: int) -> None:
    """A pessoa retirou o consentimento. Sai tudo o que ela contou e o que permite achá-la.

    Ficam o nome e as datas em que ela aceitou e saiu, que são a prova do consentimento, e quem mexeu no caso.
    """
    banco.executar("DELETE FROM leituras WHERE contato_id IN (SELECT id FROM contatos WHERE paciente_id = ?)", paciente_id)
    banco.executar("DELETE FROM mensagens WHERE paciente_id = ? AND frase != 'saiu'", paciente_id)      # a despedida ainda precisa aparecer no celular
    for tabela in ("contatos", "exames", "alertas", "encaminhamentos", "inscricoes_push"):
        banco.executar(f"DELETE FROM {tabela} WHERE paciente_id = ?", paciente_id)
    banco.executar("UPDATE registro SET detalhe = '' WHERE paciente_id = ? AND acao != ?", paciente_id, CONSENTIU)
    banco.executar("UPDATE cartoes SET paciente_id = NULL WHERE paciente_id = ?", paciente_id)
    banco.executar("""UPDATE pacientes SET situacao = 'saiu', assistente = 'parou', idade = 0, telefone = '', endereco = '', grupo = '', condicoes = '[]',
                      inicio_sintomas = date(alta_em), retorno = NULL, examinado_em = NULL, sem_febre_desde = NULL WHERE id = ?""", paciente_id)
