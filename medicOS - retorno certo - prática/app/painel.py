"""Monta o que aparece nas telas da equipe. Aqui só se lê o banco; nada é alterado."""
from datetime import datetime, timedelta
from statistics import median

from . import agenda, alertas, banco, regras, relogio
from .conversa import Assistente, resumo_para_conferir
from .leitura import ia
from .modelos import PESO, URGENTES, Achados
from .protocolo import Protocolo

CONVERSANDO = timedelta(minutes=5)
NOMES_DOS_LEITORES = {"ia_1": "1ª IA", "ia_2": "2ª IA", "palavras": "Lista de palavras"}


def dia_e_hora(momento: datetime) -> str:
    return f"{momento:%d/%m}, às {regras.hora(momento)}"


def _nome(profissional_id: str | None) -> str:
    return banco.por_id("profissionais", profissional_id)["nome"] if profissional_id else ""


def _ultimo_relato(paciente_id: int) -> dict | None:
    return banco.um("SELECT * FROM contatos WHERE paciente_id = ? AND achados IS NOT NULL ORDER BY id DESC", paciente_id)


def _alerta(a: dict | None) -> dict | None:
    return a and {**a, "dono": _nome(a["dono_id"]), "o_que_mudaria": alertas.o_que_mudaria(a)}


def _encaminhamento(x: dict) -> dict | None:
    """Só enquanto a pessoa está na urgência ou a caminho dela. A caminho, ela fica na cor em que foi encaminhada. Depois que chega, o caso é da UPA."""
    e = banco.um("""SELECT e.quando, e.chegou_em, p.nome AS quem, u.nome AS unidade FROM encaminhamentos e JOIN profissionais p ON p.id = e.por
                    JOIN unidades u ON u.id = e.unidade_id WHERE e.paciente_id = ? ORDER BY e.id DESC""", x["id"]) if x["situacao"] == "na_urgencia" else None
    return e and {**e, "cor": "azul" if e["chegou_em"] else alertas.cor_do_encaminhamento(x["id"])}


# Cada pessoa conta pelo último encaminhamento.
A_CAMINHO = "e.chegou_em IS NULL AND e.id = (SELECT max(id) FROM encaminhamentos WHERE paciente_id = e.paciente_id)"


def contagem(unidade_id: str) -> dict:
    """Os números do menu. Nenhum nome passa de um perfil para o outro."""
    return {
        "visitas": banco.um("""SELECT count(*) AS n FROM alertas a JOIN pacientes p ON p.id = a.paciente_id
                               WHERE a.resolvido_em IS NULL AND a.destino = 'acs' AND ? IN (p.posto_id, p.urgencia_id)""", unidade_id)["n"],
        "chegada": banco.um(f"""SELECT count(*) AS n FROM encaminhamentos e JOIN pacientes p ON p.id = e.paciente_id
                                WHERE {A_CAMINHO} AND ? IN (p.posto_id, e.unidade_id)""", unidade_id)["n"],
    }


# ---------------------------------------------------------------- posto: fila

def novos(profissional: dict) -> set[int]:
    """Quem mudou depois da última vez que este profissional abriu: a pessoa escreveu, ou o sistema ou outra pessoa da equipe fez algo.

    Não conta o que ele mesmo fez, nem quem só abriu para ler.
    """
    return {x["id"] for x in banco.todos("""
        SELECT p.id FROM pacientes p LEFT JOIN vistos v ON v.paciente_id = p.id AND v.profissional_id = ?
        WHERE p.posto_id = ? AND p.situacao NOT IN ('encerrado', 'saiu') AND (
            EXISTS (SELECT 1 FROM mensagens m WHERE m.paciente_id = p.id AND m.id > coalesce(v.ultima_mensagem, 0) AND m.autor = 'pessoa')
            OR EXISTS (SELECT 1 FROM registro r WHERE r.paciente_id = p.id AND r.id > coalesce(v.ultimo_registro, 0)
                       AND r.quem != ? AND (r.quem = 'sistema' OR r.acao NOT LIKE 'abriu %')))""", profissional["id"], profissional["unidade_id"], profissional["nome"])}


def fila(p: Protocolo, profissional: dict) -> dict:
    agora, mudou, posto_id = relogio.agora(), novos(profissional), profissional["unidade_id"]
    linhas = [_linha(p, x, agora) | {"novo": x["id"] in mudou}
              for x in banco.todos("SELECT * FROM pacientes WHERE posto_id = ? AND situacao NOT IN ('encerrado', 'saiu')", posto_id)]
    # Primeiro a cor. Dentro dela, quem mudou e este profissional ainda não abriu, depois quem ninguém atendeu, depois quem espera há mais tempo.
    linhas.sort(key=lambda x: (-PESO[x["cor"]], not x["novo"], bool(x["alerta"] and x["alerta"]["assumido_em"]),
                               x["alerta"]["desde"] if x["alerta"] else agora, x["nome"]))
    return {"pessoas": linhas, "voltaram": voltaram(posto_id), "abre": "" if agenda.aberto(agora) else agenda.falar(agenda.abertura(agora), agora)}


def _linha(p: Protocolo, x: dict, agora: datetime) -> dict:
    alerta = _alerta(alertas.aberto(x["id"]))
    contato = banco.um("SELECT * FROM contatos WHERE paciente_id = ? ORDER BY id DESC", x["id"])
    relato = _ultimo_relato(x["id"])
    conversando = bool(contato and not contato["terminado_em"] and contato["ultima_fala"] and agora - contato["ultima_fala"] < CONVERSANDO)
    esperando = bool(contato and not contato["terminado_em"] and not contato["ultima_fala"] and contato["tentativas"])
    encaminhamento = _encaminhamento(x)
    return {
        "id": x["id"], "nome": x["nome"], "cor": alerta["cor"] if alerta else encaminhamento["cor"] if encaminhamento else "azul",
        "alerta": alerta, "encaminhamento": encaminhamento, "assistente": x["assistente"],
        "conversando": conversando, "esperando_resposta": esperando, "relato": resumo_para_conferir(p, Achados(**relato["achados"])) if relato else "",
    }


def voltaram(posto_id: str) -> dict:
    """O desfecho que o projeto quer mudar: de quem contou que a febre sumiu, quantos foram examinados no mesmo dia, no posto ou na UPA."""
    linhas = banco.todos("""
        SELECT EXISTS (SELECT 1 FROM exames e WHERE e.paciente_id = p.id AND e.quando > p.alta_em AND date(e.quando) = date(p.sem_febre_desde))
            OR EXISTS (SELECT 1 FROM encaminhamentos e WHERE e.paciente_id = p.id AND date(e.chegou_em) = date(p.sem_febre_desde)) AS voltou
        FROM pacientes p WHERE p.posto_id = ? AND p.sem_febre_desde IS NOT NULL""", posto_id)
    return {"sim": sum(x["voltou"] for x in linhas), "de": len(linhas)}


# ---------------------------------------------------------------- agente comunitário: visitas

def visitas(posto_id: str) -> list[dict]:
    """O agente recebe quem, onde, telefone e o que fazer. Relato, doenças e exames ficam com a enfermagem."""
    agora, lista = relogio.agora(), []
    for a in banco.todos("""SELECT a.* FROM alertas a JOIN pacientes p ON p.id = a.paciente_id
                            WHERE a.resolvido_em IS NULL AND a.destino = 'acs' AND p.posto_id = ? ORDER BY a.desde""", posto_id):
        x = banco.por_id("pacientes", a["paciente_id"])
        lista.append({"id": a["id"], "paciente_id": x["id"], "nome": x["nome"], "endereco": x["endereco"], "telefone": x["telefone"], "desde": a["desde"],
                      "pedido": [m["texto"] for m in a["motivos"]], "novo_retorno": _retorno_da_visita(x, agora)})
    return lista


def _retorno_da_visita(x: dict, agora: datetime) -> dict | None:
    """Quem perdeu o retorno sai da visita com outro marcado. O agente vê o horário antes, para avisar a pessoa."""
    if x["retorno"] and x["retorno"] > agora:
        return None
    quando = agenda.proximo_horario(x["posto_id"], agora + timedelta(hours=1), x["id"])
    return {"quando": quando, "falado": agenda.falar(quando, agora)}


# ---------------------------------------------------------------- UPA: saída e chegada

def primeiro_audio(x: dict) -> dict:
    """Só os passos, sem o conteúdo da conversa. Se apareceu um sinal de alarme, a pessoa ainda está na UPA."""
    falou = banco.um("SELECT id FROM mensagens WHERE paciente_id = ? AND autor = 'pessoa' AND contato_id IS NOT NULL AND tipo != 'botao'", x["id"])
    alerta = alertas.aberto(x["id"])
    return {"abriu": bool(x["canal"]), "assistente": x["assistente"], "falou": bool(falou), "alarme": bool(alerta and alerta["cor"] in URGENTES)}


def a_caminho(upa_id: str) -> list[dict]:
    return banco.todos(f"""SELECT e.id, e.paciente_id, e.quando, e.resumo, p.nome, p.telefone FROM encaminhamentos e
                           JOIN pacientes p ON p.id = e.paciente_id WHERE e.unidade_id = ? AND {A_CAMINHO} ORDER BY e.quando""", upa_id)


# ---------------------------------------------------------------- ficha da pessoa

def ficha(assistente: Assistente, x: dict) -> dict:
    p, agora = assistente.p, relogio.agora()
    relato = _ultimo_relato(x["id"])
    return {
        **{k: x[k] for k in ("id", "nome", "idade", "telefone", "grupo", "inicio_sintomas", "retorno", "assistente", "situacao")},
        "agora": agora, "dia": regras.dia_da_doenca(alertas.caso_de(x), agora), "grupo_retorno": p.grupos[x["grupo"]].retorno,
        "condicoes": [c["nome"] for c in p.condicoes["lista"] if c["id"] in x["condicoes"]],
        "retorno_falado": agenda.falar(x["retorno"], agora) if x["retorno"] else "", "proximo_horario": agenda.proximo_horario(x["posto_id"], agora + timedelta(hours=1), x["id"]),
        "urgencia": banco.por_id("unidades", x["urgencia_id"]), "posto": banco.por_id("unidades", x["posto_id"]),
        "encaminhamento": _encaminhamento(x), "alerta": _alerta(alertas.aberto(x["id"])),
        "relato": relato and {**relato, "resumo": resumo_para_conferir(p, Achados(**relato["achados"]))}, "leituras": leituras(p, relato["id"]) if relato else [],
        "mensagens": banco.todos("SELECT id, contato_id, quando, autor, tipo, texto, entrega FROM mensagens WHERE paciente_id = ? ORDER BY id", x["id"]),
        "ocupado": x["id"] in assistente.lendo,
        "registro": banco.todos("SELECT quando, quem, acao, detalhe FROM registro WHERE paciente_id = ? ORDER BY id DESC LIMIT 60", x["id"]),
        "consentimento": banco.um("SELECT quando, quem FROM registro WHERE paciente_id = ? AND acao = ?", x["id"], alertas.CONSENTIU),
        "resumo_para_prontuario": resumo_para_prontuario(p, x, relato),
        "sinais": {s.id: s.nome for s in p.sinais.values()}, "decisoes": alertas.DECISOES,
    }


def leituras(p: Protocolo, contato_id: int) -> list[dict]:
    """A última rodada de leituras, do jeito que entrou e saiu da IA."""
    rodada = banco.um("SELECT max(rodada) AS r FROM leituras WHERE contato_id = ?", contato_id)["r"]
    feitas = banco.todos("SELECT * FROM leituras WHERE contato_id = ? AND rodada = ? ORDER BY id", contato_id, rodada)
    return [{**f, "nome": NOMES_DOS_LEITORES.get(f["leitor"], f["leitor"])} for f in feitas]


def resumo_para_prontuario(p: Protocolo, x: dict, contato: dict | None) -> str:
    """Texto curto para o profissional conferir e colar no prontuário. Montado por código, com as frases da pessoa e sem o nome dela."""
    condicoes = [regras.minusculas(c["nome"]) for c in p.condicoes["lista"] if c["id"] in x["condicoes"]]
    linhas = [f"{', '.join([str(x['idade']) + ' anos', p.grupos[x['grupo']].nome, *condicoes])}. {regras.dia_da_doenca(alertas.caso_de(x), relogio.agora())}º dia de sintomas."]
    if contato:
        achados, quando = Achados(**contato["achados"]), contato["ultima_fala"] or contato["criado_em"]
        linhas.append(f"Relato de {quando:%d/%m}, às {regras.hora(quando)}: {resumo_para_conferir(p, achados)}.")
        frases = [s for a in achados.sinais.values() if a.situacao not in ("negado", "nao_falou") for s in a.frases]
        frases += [c.frase for c in (achados.febre, achados.liquidos, achados.vai_ao_retorno, achados.disposicao) if c.frase]
        if frases:
            linhas.append("Palavras da pessoa: " + "; ".join(f"“{f}”" for f in dict.fromkeys(frases)) + ".")
    if exames := [m for e in banco.todos("SELECT * FROM exames WHERE paciente_id = ? ORDER BY quando", x["id"]) if (m := _medidas(e))]:
        linhas.append("Exames: " + "; ".join(exames) + ".")
    return "\n".join([*linhas, "Resumo do Retorno Certo (protótipo). Confira antes de usar."])


def _medidas(exame: dict) -> str:
    partes = []
    if exame["hematocrito"]:
        partes.append(f"hematócrito {regras.numero(exame['hematocrito'])}%")
    if exame["plaquetas"]:
        partes.append(f"plaquetas {exame['plaquetas']:,}".replace(",", "."))
    return f"{exame['quando']:%d/%m}: " + " e ".join(partes) if partes else ""


# ---------------------------------------------------------------- página "O que a inteligência artificial faz aqui"

def uso_da_ia() -> dict | None:
    """Quanto a IA custou e demorou neste protótipo. Sem nenhuma conversa lida por ela, não há número."""
    feitas = banco.todos("SELECT modelo, segundos, tokens_entrada, tokens_saida, contato_id FROM leituras WHERE leitor IN ('ia_1', 'ia_2') AND tokens_saida > 0")
    if not feitas:
        return None
    conversas = len({f["contato_id"] for f in feitas})
    dolares = sum(ia.custo_em_dolares(f["modelo"], f["tokens_entrada"], f["tokens_saida"]) for f in feitas)
    return {"conversas": conversas, "dolares_por_conversa": round(dolares / conversas, 3), "segundos_por_leitura": round(median(f["segundos"] for f in feitas), 1)}
