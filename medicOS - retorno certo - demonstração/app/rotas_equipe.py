"""O que a equipe usa. Cada lugar tem a sua parte do sistema, só abre o que é do seu trabalho, e toda ação fica registrada com o nome de quem fez.

UPA (/upa): cadastra na saída e recebe quem a UBS encaminhou.
UBS (/ubs): vê a fila, lê os relatos e decide.
Agente comunitário (/acs): recebe só o necessário para a visita.
"""
import re
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field

from . import agenda, alertas, banco, cartoes, config, demonstracao, painel, regras, relogio, rotina, seguranca, video, voz
from .leitura import ia
from .modelos import URGENTES, Cor
from .privacidade import tirar_identificacao
from .rotas_pessoa import Sdp, sala_de

rotas = APIRouter(prefix="/api")
COOKIE = "rc_equipe"
HORAS_DO_LOGIN = 12


# ---------------------------------------------------------------- quem é e o que pode

async def quem(request: Request) -> dict:
    """Quem está usando a tela. Sem login válido, para aqui."""
    dados = seguranca.conferir(request.cookies.get(COOKIE))
    profissional = dados and banco.por_id("profissionais", dados.get("id"))
    if not profissional:
        raise HTTPException(401, "Entre de novo.")
    # Na demonstração, um PIN só abre as três partes, cada uma em uma aba. A página diz de que parte é, e vale quem trabalha ali.
    lugar = request.headers.get("x-lugar")
    if config.DEMONSTRACAO and lugar in demonstracao.QUEM_TRABALHA:
        return banco.por_id("profissionais", demonstracao.QUEM_TRABALHA[lugar])
    return profissional


def lugar_de(profissional: dict) -> str:
    """O perfil: upa, ubs (posto) ou acs (agente comunitário)."""
    return "acs" if profissional["papel"] == "acs" else banco.por_id("unidades", profissional["unidade_id"])["tipo"]


def so(lugar: str, nome: str):
    async def conferir(profissional: dict = Depends(quem)) -> dict:
        if lugar_de(profissional) != lugar:
            raise HTTPException(403, f"Só {nome} pode abrir ou fazer isto.")
        return profissional
    return Depends(conferir)


Quem = Depends(quem)
DaUpa, DoPosto, DoAgente = so("upa", "a equipe da UPA"), so("ubs", "a enfermagem da UBS"), so("acs", "o agente comunitário")


class Login(BaseModel):
    pin: str = Field(max_length=40)
    lugar: Literal[*demonstracao.QUEM_TRABALHA] = "upa"          # a parte por onde a pessoa entrou
    id: str | None = Field(None, max_length=40)                  # ou um profissional certo, como nos testes


@rotas.post("/entrar")
async def entrar(dados: Login, request: Request, response: Response):
    seguranca.limitar(request, "entrar", 20, 300)          # várias pessoas podem estar no mesmo Wi-Fi
    profissional = banco.por_id("profissionais", dados.id or demonstracao.QUEM_TRABALHA[dados.lugar])
    if not profissional or not seguranca.hmac.compare_digest(dados.pin.encode(), config.PIN_EQUIPE.encode()):
        raise HTTPException(401, "PIN errado.")
    response.set_cookie(COOKIE, seguranca.assinar({"id": profissional["id"]}, HORAS_DO_LOGIN), max_age=HORAS_DO_LOGIN * 3600, httponly=True, samesite="lax",
                        secure=config.ENDERECO.startswith("https"))
    alertas.registrar(profissional["nome"], "entrou no sistema")
    return {"ok": True}


@rotas.post("/sair")
async def sair(response: Response):
    response.delete_cookie(COOKIE)
    return {"ok": True}


@rotas.get("/equipe/eu")
async def eu(request: Request, profissional: dict = Quem):
    """Quem usa as telas. Na demonstração, vem uma pessoa de cada parte."""
    p = request.app.state.protocolo
    pessoas = [banco.por_id("profissionais", x) for x in demonstracao.QUEM_TRABALHA.values()] if config.DEMONSTRACAO else [profissional]
    return {
        "pessoas": [{"nome": x["nome"], "unidade": banco.por_id("unidades", x["unidade_id"])["nome"], "lugar": lugar_de(x)} for x in pessoas],
        "cenas": demonstracao.CENAS if config.DEMONSTRACAO else [], "celular": "/celular" if config.DEMONSTRACAO else None,
        "agora": relogio.agora(), "ia_ligada": ia.ligada(), "voz_ligada": voz.ligada(), "consentimento": p.consentimento,
        "grupos": [{"id": g.id, "nome": g.nome, "descricao": g.descricao, "retorno": g.retorno} for g in (p.grupos[i] for i in p.publico)],
        "condicoes": p.condicoes["lista"], "idade_de_risco": p.condicoes["idade_minima_de_risco"],
        "postos": banco.todos("SELECT id, nome FROM unidades WHERE tipo = 'ubs' ORDER BY nome"),
    }


def _menu(profissional: dict) -> dict:
    """O que toda tela recebe: o relógio e as contagens do menu. São só números, sem nome de ninguém."""
    contagem = painel.contagem(profissional["unidade_id"])
    if lugar_de(profissional) == "ubs":                   # na fila, quantas pessoas mudaram desde a última vez que a enfermeira abriu
        contagem["fila"] = len(painel.novos(profissional))
    return {"agora": relogio.agora(), "contagem": contagem}


@rotas.get("/equipe/agora")
async def menu(profissional: dict = Quem):
    return _menu(profissional)


# ---------------------------------------------------------------- posto: fila e ficha

def _paciente(id_: int, profissional: dict) -> dict:
    paciente = banco.por_id("pacientes", id_)
    if not paciente or paciente["posto_id"] != profissional["unidade_id"] or paciente["situacao"] == "saiu":
        raise HTTPException(404, "Esta pessoa não é acompanhada pela sua unidade.")
    return paciente


def _alerta(id_: int, profissional: dict) -> tuple[dict, dict]:
    alerta = banco.por_id("alertas", id_)
    if not alerta or alerta["resolvido_em"]:
        raise HTTPException(409, "Este alerta já foi resolvido por outra pessoa.")
    return alerta, _paciente(alerta["paciente_id"], profissional)


@rotas.get("/equipe/fila")
async def fila(request: Request, profissional: dict = DoPosto):
    return _menu(profissional) | painel.fila(request.app.state.protocolo, profissional)


@rotas.get("/equipe/pessoa/{id_}")
async def pessoa(id_: int, request: Request, profissional: dict = DoPosto):
    x = painel.ficha(request.app.state.assistente, _paciente(id_, profissional))
    alertas.abriu(profissional, id_, f"o relato de {painel.dia_e_hora(x['relato']['criado_em'])}" if x["relato"] else "a ficha")
    return x


@rotas.post("/equipe/alerta/{id_}/assumir")
async def assumir(id_: int, profissional: dict = DoPosto):
    alerta, _ = _alerta(id_, profissional)
    alertas.assumir(alerta, profissional)
    return {"ok": True}


class NovaCor(BaseModel):
    cor: Cor
    justificativa: str = Field(min_length=5, max_length=500)


@rotas.post("/equipe/alerta/{id_}/cor")
async def mudar_cor(id_: int, dados: NovaCor, profissional: dict = DoPosto):
    alerta, _ = _alerta(id_, profissional)
    alertas.mudar_cor(alerta, profissional, dados.cor, dados.justificativa)
    return {"ok": True}


class Resolver(BaseModel):
    desfecho: Literal[*alertas.DECISOES]
    justificativa: str = Field(min_length=5, max_length=1000)
    resumo_certo: Literal["", "sim", "nao"] = ""                 # a IA entendeu certo? Vai para o histórico
    retorno: datetime | None = None


@rotas.post("/equipe/alerta/{id_}/resolver")
async def resolver(id_: int, dados: Resolver, request: Request, profissional: dict = DoPosto):
    """O desfecho registrado aqui também avisa a pessoa, sempre com uma frase aprovada."""
    alerta, paciente = _alerta(id_, profissional)
    if dados.desfecho == "retorno" and (not dados.retorno or dados.retorno <= relogio.agora()):
        raise HTTPException(422, "Escolha um horário de retorno que ainda não passou.")
    assistente, p, nome = request.app.state.assistente, request.app.state.protocolo, profissional["nome"]
    alertas.resolver(alerta, profissional, dados.desfecho, dados.justificativa, dados.resumo_certo)

    if dados.desfecho == "urgencia":
        relato = banco.um("SELECT * FROM contatos WHERE paciente_id = ? AND achados IS NOT NULL ORDER BY id DESC", paciente["id"])
        resumo = f"{nome}: {' '.join(dados.justificativa.split())}\n" + painel.resumo_para_prontuario(p, paciente, relato)
        banco.inserir("encaminhamentos", paciente_id=paciente["id"], unidade_id=paciente["urgencia_id"], por=profissional["id"], quando=relogio.agora(), resumo=resumo)
        banco.atualizar("pacientes", paciente["id"], situacao="na_urgencia")
        await assistente.dizer(paciente, "encaminhar_urgencia", profissional=nome)
    elif dados.desfecho == "retorno":
        await _marcar_retorno(assistente, paciente, nome, dados.retorno)
    elif dados.desfecho == "visita":
        alertas.somar(paciente["id"], [regras.motivo_visita_pedida(nome, dados.justificativa).model_copy(update={"quando": f"alerta {id_}"})])
    elif dados.desfecho == "encerrado":
        banco.atualizar("pacientes", paciente["id"], situacao="encerrado")
        await assistente.dizer(paciente, "encerrado")
    return {"ok": True}


async def _marcar_retorno(assistente, paciente: dict, nome: str, retorno: datetime, avisar: bool = True) -> None:
    quando = agenda.falar(retorno, relogio.agora())
    banco.atualizar("pacientes", paciente["id"], retorno=retorno)
    alertas.registrar(nome, f"marcou o retorno para {quando}", paciente["id"])
    if avisar:
        await assistente.dizer(paciente, "novo_retorno", profissional=nome, quando=quando, posto=assistente.posto(paciente))


def _conferir_grupo(p, grupo: str) -> None:
    if grupo not in p.publico:
        raise HTTPException(422, f"Esta versão só acompanha: {regras.juntar([p.grupos[g].nome for g in p.publico])}.")


class Exame(BaseModel):
    grupo: str = Field(max_length=2)                 # pode mudar a cada exame; quem escolhe é o profissional
    hematocrito: float | None = Field(None, ge=10, le=75)
    plaquetas: int | None = Field(None, ge=1000, le=1_000_000)
    anotacao: str = Field("", max_length=1000)
    retorno: datetime


@rotas.post("/equipe/pessoa/{id_}/exame")
async def exame(id_: int, dados: Exame, request: Request, profissional: dict = DoPosto):
    """A pessoa voltou à unidade e foi examinada. As regras conferem o hematócrito na mesma hora."""
    paciente, agora, p = _paciente(id_, profissional), relogio.agora(), request.app.state.protocolo
    _conferir_grupo(p, dados.grupo)
    if dados.retorno <= agora:
        raise HTTPException(422, "O próximo retorno precisa ser depois de agora.")
    banco.inserir("exames", paciente_id=id_, quando=agora, unidade_id=profissional["unidade_id"], hematocrito=dados.hematocrito, plaquetas=dados.plaquetas, anotacao=dados.anotacao)
    banco.atualizar("pacientes", id_, grupo=dados.grupo, examinado_em=agora, retorno=dados.retorno, situacao="acompanhando")
    banco.executar("UPDATE encaminhamentos SET chegou_em = ? WHERE paciente_id = ? AND chegou_em IS NULL", agora, id_)
    mudou = f". Mudou do Grupo {paciente['grupo']} para o {dados.grupo}" if dados.grupo != paciente["grupo"] else ""
    alertas.registrar(profissional["nome"], "registrou o retorno à UBS", id_, f"Próximo retorno: {agenda.falar(dados.retorno, agora)}{mudou}")
    alerta = alertas.somar(id_, regras.motivos_do_caso(p, alertas.caso_de(banco.por_id("pacientes", id_)), agora))
    # O celular também precisa saber da data nova. Com alerta amarelo ou vermelho, não: primeiro a equipe decide o que fazer.
    if paciente["assistente"] == "aceitou" and not (alerta and alerta["cor"] in URGENTES):
        assistente = request.app.state.assistente
        await assistente.dizer(paciente, "novo_retorno", profissional=profissional["nome"], quando=agenda.falar(dados.retorno, agora), posto=assistente.posto(paciente))
    return {"ok": True}


@rotas.post("/equipe/pessoa/{id_}/saiu")
async def retirou_o_consentimento(id_: int, request: Request, profissional: dict = DoPosto):
    """A pessoa pediu para sair: ela recebe a confirmação, e o sistema apaga os dados dela."""
    assistente = request.app.state.assistente
    async with assistente.travas[id_]:                       # espera terminar uma leitura em andamento
        await assistente.dizer(_paciente(id_, profissional), "saiu")
        alertas.apagar_dados(id_)
        alertas.registrar(profissional["nome"], "registrou que a pessoa retirou o consentimento e apagou os dados dela", id_)
    return {"ok": True}


# ---------------------------------------------------------------- vídeo, lado da equipe

@rotas.post("/equipe/pessoa/{id_}/video")
async def chamar_por_video(id_: int, request: Request, profissional: dict = DoPosto):
    paciente = _paciente(id_, profissional)
    sala = video.abrir(id_, profissional["nome"])
    if (alerta := alertas.aberto(id_)) and not alerta["assumido_em"]:
        alertas.assumir(alerta, profissional)
    alertas.registrar(profissional["nome"], "chamou por vídeo", id_)
    await request.app.state.assistente.dizer(paciente, "chamada_de_video", link=f"{config.ENDERECO}/v/{sala.token}", profissional=profissional["nome"])
    return {"token": sala.token}


@rotas.post("/equipe/video/{token}/oferta")
async def oferecer(token: str, dados: Sdp, profissional: dict = DoPosto):
    sala_de(token).oferta = dados.model_dump()
    return {"ok": True}


@rotas.post("/equipe/video/{token}/encerrar")
async def encerrar_video(token: str, profissional: dict = DoPosto):
    sala = sala_de(token)
    sala.encerrada = True
    alertas.registrar(profissional["nome"], "encerrou o vídeo", sala.paciente_id)
    return {"ok": True}


# ---------------------------------------------------------------- agente comunitário: visitas

@rotas.get("/equipe/visitas")
async def visitas(profissional: dict = DoAgente):
    lista = painel.visitas(profissional["unidade_id"])
    for v in lista:
        alertas.abriu(profissional, v["paciente_id"], f"o pedido de visita de {painel.dia_e_hora(v['desde'])}")
    return _menu(profissional) | {"visitas": lista}


class Visita(BaseModel):
    desfecho: Literal[*alertas.VISITAS]
    justificativa: str = Field(min_length=5, max_length=1000)
    retorno: datetime | None = None                  # o horário que a tela mostrou, e o agente avisou à pessoa


@rotas.post("/equipe/visita/{id_}")
async def visita_feita(id_: int, dados: Visita, request: Request, profissional: dict = DoAgente):
    alerta, paciente = _alerta(id_, profissional)
    if alerta["destino"] != "acs":
        raise HTTPException(409, "Este alerta agora é da enfermagem.")
    agora, nome = relogio.agora(), profissional["nome"]
    alertas.resolver(alerta, profissional, dados.desfecho, dados.justificativa)
    if dados.desfecho == "visita_precisa":
        alertas.somar(paciente["id"], [regras.motivo_visita_precisa(nome, dados.justificativa).model_copy(update={"quando": f"alerta {id_}"})])
    elif not (paciente["retorno"] and paciente["retorno"] > agora):
        # Perdeu o retorno: sem outro marcado, a pessoa voltaria ao azul sem data para ser examinada.
        combinado = dados.retorno if dados.retorno and dados.retorno > agora else None
        novo = combinado or agenda.proximo_horario(paciente["posto_id"], agora + timedelta(hours=1), paciente["id"])
        await _marcar_retorno(request.app.state.assistente, paciente, nome, novo, avisar=paciente["assistente"] == "aceitou")
    return {"ok": True}


# ---------------------------------------------------------------- UPA: saída e chegada

class Saida(BaseModel):
    codigo: str = Field(max_length=20)
    nome: str = Field(min_length=2, max_length=80)
    telefone: str = Field(max_length=20)
    endereco: str = Field("", max_length=120)
    idade: int = Field(ge=0, le=120)
    inicio_sintomas: date
    condicoes: list[str] = []
    grupo: str = Field(max_length=2)
    hematocrito: float | None = Field(None, ge=10, le=75)
    plaquetas: int | None = Field(None, ge=1000, le=1_000_000)
    posto_id: str
    retorno: datetime
    autorizou: Literal[True]                         # a enfermagem leu o consentimento, e a pessoa concordou


@rotas.post("/equipe/saida")
async def registrar_saida(dados: Saida, request: Request, profissional: dict = DaUpa):
    agora, p = relogio.agora(), request.app.state.protocolo
    achado = cartoes.procurar(dados.codigo)
    if not achado:
        raise HTTPException(404, "Não encontrei este cartão. Confira o código.")
    if achado["paciente_id"]:
        raise HTTPException(409, "Este cartão já é de outra pessoa. Use um cartão em branco.")
    _conferir_grupo(p, dados.grupo)
    if not 10 <= len(re.sub("[^0-9]", "", dados.telefone)) <= 13:
        raise HTTPException(422, "Escreva o telefone com o DDD.")
    if not timedelta(0) <= agora.date() - dados.inicio_sintomas <= timedelta(days=20):
        raise HTTPException(422, "Confira o dia em que os sintomas começaram.")
    if dados.retorno <= agora:
        raise HTTPException(422, "O retorno precisa ser depois de agora.")
    if not banco.um("SELECT id FROM unidades WHERE id = ? AND tipo = 'ubs'", dados.posto_id):
        raise HTTPException(422, "Escolha a UBS.")
    conhecidas = {c["id"] for c in p.condicoes["lista"]}

    id_ = banco.inserir(
        "pacientes", nome=dados.nome.strip(), idade=dados.idade, telefone=dados.telefone, endereco=dados.endereco, grupo=dados.grupo,
        condicoes=[c for c in dados.condicoes if c in conhecidas], inicio_sintomas=dados.inicio_sintomas,
        urgencia_id=profissional["unidade_id"], posto_id=dados.posto_id, alta_em=agora, retorno=dados.retorno)
    banco.inserir("exames", paciente_id=id_, quando=agora, unidade_id=profissional["unidade_id"], hematocrito=dados.hematocrito, plaquetas=dados.plaquetas, anotacao="Na saída da UPA")
    banco.executar("UPDATE cartoes SET paciente_id = ? WHERE codigo = ?", id_, achado["codigo"])
    alertas.registrar(profissional["nome"], alertas.CONSENTIU, id_, p.consentimento)
    alertas.registrar(profissional["nome"], "cadastrou na saída da UPA", id_, f"Grupo {dados.grupo}, escolhido pelo profissional")
    return {"id": id_, "codigo": achado["codigo"], "posto": banco.por_id("unidades", dados.posto_id)["nome"], "retorno": agenda.falar(dados.retorno, agora)}


@rotas.get("/equipe/saida/{id_}")
async def primeiro_audio(id_: int, profissional: dict = DaUpa):
    """Antes da alta: a pessoa já leu o cartão, autorizou e mandou o primeiro áudio?"""
    paciente = banco.por_id("pacientes", id_)
    if not paciente or paciente["urgencia_id"] != profissional["unidade_id"]:
        raise HTTPException(404, "Esta pessoa não saiu da sua unidade.")
    return painel.primeiro_audio(paciente)


@rotas.post("/equipe/ditado")
async def ditado(request: Request, arquivo: UploadFile | None = None, texto: str = "", profissional: dict = DaUpa):
    """O profissional dita, a IA preenche, e ele confere campo por campo. Nome, telefone e grupo nunca vêm da IA."""
    seguranca.limitar(request, "ditado", 20, 60)
    if arquivo:
        texto = await voz.transcrever(await arquivo.read(voz.TAMANHO_MAXIMO + 1), arquivo.content_type or "audio/webm", "ditado")
    texto = tirar_identificacao(texto.strip()[:2000])
    if not texto:
        raise HTTPException(422, "Não consegui ouvir. Dite de novo ou preencha à mão.")
    feita = await ia.ler_ditado(request.app.state.protocolo, texto, relogio.agora()) if ia.ligada() else None
    if not feita or feita.erro:
        return {"texto": texto, "ficha": None, "erro": feita.erro if feita else "A IA está desligada."}
    return {"texto": texto, "ficha": feita.saida, "erro": ""}


@rotas.get("/equipe/chegada")
async def chegada(profissional: dict = DaUpa):
    """A UPA lê o resumo do encaminhamento. A conversa fica no posto."""
    lista = painel.a_caminho(profissional["unidade_id"])
    for e in lista:
        alertas.abriu(profissional, e["paciente_id"], f"o resumo do encaminhamento de {painel.dia_e_hora(e['quando'])}")
    return _menu(profissional) | {"a_caminho": lista}


@rotas.post("/equipe/encaminhamento/{id_}/chegou")
async def chegou(id_: int, profissional: dict = DaUpa):
    encaminhamento = banco.por_id("encaminhamentos", id_)
    if not encaminhamento or encaminhamento["unidade_id"] != profissional["unidade_id"]:
        raise HTTPException(404, "Encaminhamento de outra unidade.")
    banco.atualizar("encaminhamentos", id_, chegou_em=relogio.agora())
    alertas.registrar(profissional["nome"], "confirmou a chegada à UPA", encaminhamento["paciente_id"])
    return {"ok": True}


# ---------------------------------------------------------------- qualquer perfil: agenda, cartões e demonstração

@rotas.get("/equipe/retorno-sugerido")
async def retorno_sugerido(request: Request, grupo: str, inicio: date, posto: str, paciente: int | None = None, profissional: dict = Quem):
    p = request.app.state.protocolo
    if grupo not in p.grupos:
        raise HTTPException(422, "Grupo desconhecido.")
    return {"retorno": agenda.retorno_sugerido(p, grupo, inicio, posto, relogio.agora(), paciente)}


@rotas.get("/equipe/cartoes")
async def listar_cartoes(profissional: dict = Quem):
    return {"endereco": config.ENDERECO, "cartoes": [
        {"numero": c["numero"], "codigo": c["codigo"], "bonito": cartoes.bonito(c["codigo"]), "endereco": cartoes.endereco(c["codigo"]),
         "em_branco": not c["paciente_id"], "personagem": demonstracao.PERSONAGENS.get(c["numero"], ("", "")),
         "final": demonstracao.telefone(c["numero"])[-4:] if c["numero"] in demonstracao.PERSONAGENS else ""}
        for c in banco.todos("SELECT * FROM cartoes ORDER BY numero")]}


class Cena(BaseModel):
    id: Literal["domingo", "terca"]


class Avancar(BaseModel):
    minutos: int = Field(ge=1, le=3 * 24 * 60)


async def so_na_demonstracao() -> None:
    if not config.DEMONSTRACAO:
        raise HTTPException(403, "O modo de demonstração está desligado.")


@rotas.post("/equipe/demonstracao/recomecar", dependencies=[Depends(so_na_demonstracao)])
async def recomecar(request: Request, profissional: dict = Quem):
    """Apaga os ensaios e monta a história de novo, no relógio de verdade."""
    demonstracao.recomecar(request.app.state.protocolo)
    await rotina.dar_uma_volta(request.app.state.assistente)
    return {"ok": True}


@rotas.post("/equipe/demonstracao/cena", dependencies=[Depends(so_na_demonstracao)])
async def cena(dados: Cena, request: Request, profissional: dict = Quem):
    demonstracao.ir_para_cena(request.app.state.protocolo, dados.id)
    await rotina.dar_uma_volta(request.app.state.assistente)
    return {"agora": relogio.agora()}


@rotas.post("/equipe/demonstracao/avancar", dependencies=[Depends(so_na_demonstracao)])
async def avancar(dados: Avancar, request: Request, profissional: dict = Quem):
    relogio.avancar(timedelta(minutes=dados.minutos))
    await rotina.dar_uma_volta(request.app.state.assistente)
    return {"agora": relogio.agora()}
