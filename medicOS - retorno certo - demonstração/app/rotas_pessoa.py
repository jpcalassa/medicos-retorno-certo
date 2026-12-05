"""O que a pessoa usa: a página do cartão e a chamada de vídeo. Sem senha e sem instalar nada.

Na primeira vez em cada aparelho, ela confirma os 4 últimos números do telefone que deu na UPA. Assim, quem achar
o cartão, ou uma foto dele, não fala no lugar dela. E cada aparelho só vê as mensagens da própria sessão.
"""
import secrets

from fastapi import APIRouter, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field

from . import alertas, banco, cartoes, config, seguranca, video, voz, push

rotas = APIRouter(prefix="/api")
COOKIE = "rc_conversa"
HORAS_DA_SESSAO = 14 * 24


class Abrir(BaseModel):
    codigo: str = Field(max_length=20)
    final: str = Field("", max_length=20)    # os 4 últimos números do telefone. Só na primeira vez em cada aparelho


class Texto(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)
    por_voz: bool = False                    # o navegador transcreveu a fala


class Botao(BaseModel):
    id: str = Field(max_length=80, pattern=r"^\d+\|[\w.]+\|\d$")


class DestinoPush(BaseModel):
    endpoint: str = Field(max_length=2048, pattern=r"^https://")


class InscricaoPush(DestinoPush):
    keys: dict[str, str]


def _sessao_aberta(request: Request) -> dict | None:
    """A conversa que este aparelho abriu. Deixa de valer se o banco foi apagado depois."""
    sessao = seguranca.conferir(request.cookies.get(COOKIE))
    return sessao if sessao and sessao.get("banco") == banco.identidade() else None


def _confirmado(request: Request, paciente: dict) -> bool:
    """Este aparelho já confirmou o telefone desta pessoa."""
    sessao = _sessao_aberta(request)
    return bool(sessao and sessao["paciente"] == paciente["id"])


def _sessao(request: Request, para_falar: bool = True) -> dict:
    """Quem retirou o consentimento ainda vê a despedida, mas não manda mais nada."""
    sessao = _sessao_aberta(request)
    if not sessao or (para_falar and banco.por_id("pacientes", sessao["paciente"])["situacao"] == "saiu"):
        raise HTTPException(401, "Leia o QR Code do cartão de novo.")
    return sessao


@rotas.get("/cartao/{codigo}")
async def cartao(codigo: str, request: Request):
    """Só informações do serviço. Nada que identifique a pessoa."""
    seguranca.limitar(request, "cartao", 60, 60)
    achado = cartoes.procurar(codigo)
    if not achado:
        raise HTTPException(404, "Não encontrei este cartão. Confira o código.")
    paciente = achado["paciente_id"] and banco.por_id("pacientes", achado["paciente_id"])
    equipe = bool(seguranca.conferir(request.cookies.get("rc_equipe")))      # um profissional logado apontou a câmera para o cartão
    bonito = cartoes.bonito(achado["codigo"])
    return {
        "codigo": bonito, "ativo": bool(paciente), "voz_no_servidor": voz.ligada(), "voz": config.VOZ,
        "ensaio": config.DEMONSTRACAO and equipe and achado["numero"] == 1,
        "equipe": equipe, "paciente_id": achado["paciente_id"] if equipe else None,
        "em_conversa": bool(paciente and _confirmado(request, paciente)),
        "urgencia": paciente and banco.um("SELECT nome, endereco, telefone FROM unidades WHERE id = ?", paciente["urgencia_id"]),
        "posto": paciente and banco.um("SELECT nome, endereco, telefone FROM unidades WHERE id = ?", paciente["posto_id"]),
    }


@rotas.post("/conversa/abrir")
async def abrir(dados: Abrir, request: Request, response: Response):
    seguranca.limitar(request, "abrir", 30, 60)
    achado = cartoes.procurar(dados.codigo)
    if not achado or not achado["paciente_id"]:
        raise HTTPException(404, "Este cartão não está ativo. Peça ajuda à equipe de enfermagem.")
    paciente = banco.por_id("pacientes", achado["paciente_id"])
    if not _confirmado(request, paciente):
        confere = seguranca.telefone_confere(paciente, dados.final)
        if confere is None:
            posto = banco.por_id("unidades", paciente["posto_id"])
            raise HTTPException(429, f"Foram muitas tentativas com este cartão hoje. Ligue para a {posto['nome']}: {posto['telefone']}.")
        if not confere:
            raise HTTPException(403, "Esses números não conferem. Veja qual telefone você deu na UPA e tente de novo.")
    ultima = banco.um("SELECT coalesce(max(id), 0) AS id FROM mensagens")["id"]
    sessao = {"banco": banco.identidade(), "paciente": achado["paciente_id"], "sessao": secrets.token_urlsafe(8), "desde": ultima}
    response.set_cookie(COOKIE, seguranca.assinar(sessao, HORAS_DA_SESSAO), max_age=HORAS_DA_SESSAO * 3600, httponly=True, samesite="lax",
                        secure=config.ENDERECO.startswith("https"))
    banco.atualizar("pacientes", achado["paciente_id"], sessao=sessao["sessao"])
    alertas.registrar("paciente", "abriu a página do cartão", achado["paciente_id"])
    await request.app.state.assistente.cumprimentar(achado["paciente_id"])
    return {"ok": True}


@rotas.get("/conversa")
async def mensagens(request: Request, depois: int = 0):
    sessao = _sessao(request, para_falar=False)
    novas = banco.todos("SELECT id, quando, autor, tipo, frase, texto, opcoes, link FROM mensagens WHERE paciente_id = ? AND sessao = ? AND id > ? ORDER BY id",
                        sessao["paciente"], sessao["sessao"], max(depois, sessao["desde"]))
    paciente = banco.por_id("pacientes", sessao["paciente"])
    return {"mensagens": novas, "ocupado": sessao["paciente"] in request.app.state.assistente.lendo,
            "autorizou_audio": paciente["assistente"] == "aceitou"}


@rotas.get("/push/chave")
async def chave_push(request: Request):
    _sessao(request)
    return {"chave": push.chave_publica()}


@rotas.post("/push/estado")
async def estado_push(dados: DestinoPush, request: Request):
    sessao = _sessao(request)
    existe = banco.um("SELECT 1 FROM inscricoes_push WHERE paciente_id = ? AND endpoint = ?", sessao["paciente"], dados.endpoint)
    return {"ativa": bool(existe)}


@rotas.post("/push/inscricao")
async def inscrever_push(dados: InscricaoPush, request: Request):
    sessao = _sessao(request)
    if not push.DESTINO.fullmatch(dados.endpoint):
        raise HTTPException(422, "Serviço de notificações incompatível com este navegador.")
    if not all(dados.keys.get(k) for k in ("p256dh", "auth")):
        raise HTTPException(422, "Inscrição de notificações incompleta.")
    banco.executar("""INSERT INTO inscricoes_push (endpoint, paciente_id, dados) VALUES (?, ?, ?)
                   ON CONFLICT(endpoint) DO UPDATE SET paciente_id = excluded.paciente_id, dados = excluded.dados""",
                  dados.endpoint, sessao["paciente"], dados.model_dump())
    return {"ok": True}


def _receber(request: Request, sessao: dict, tipo: str, **conteudo):
    """Guarda a sessão que está falando e responde em segundo plano. A página busca a resposta sozinha."""
    banco.atualizar("pacientes", sessao["paciente"], sessao=sessao["sessao"])
    request.app.state.em_segundo_plano(request.app.state.assistente.receber(sessao["paciente"], tipo, **conteudo), sessao["paciente"])
    return {"ok": True}


@rotas.post("/conversa/texto")
async def texto(dados: Texto, request: Request):
    seguranca.limitar(request, "texto", 60, 60)
    return _receber(request, _sessao(request), "audio" if dados.por_voz else "texto", texto=dados.texto.strip())


@rotas.post("/conversa/botao")
async def botao(dados: Botao, request: Request):
    seguranca.limitar(request, "botao", 90, 60)
    return _receber(request, _sessao(request), "botao", botao=dados.id)


@rotas.post("/conversa/audio")
async def audio(arquivo: UploadFile, request: Request):
    seguranca.limitar(request, "audio", 30, 60)
    sessao, assistente = _sessao(request), request.app.state.assistente
    if banco.por_id("pacientes", sessao["paciente"])["assistente"] != "aceitou":
        raise HTTPException(403, "Antes de ouvir, o assistente precisa da sua permissão.")
    som = await arquivo.read(voz.TAMANHO_MAXIMO + 1)

    async def ouvir():
        assistente.lendo.add(sessao["paciente"])
        try:
            dito = await voz.transcrever(som, arquivo.content_type or "audio/webm")
        finally:
            assistente.lendo.discard(sessao["paciente"])
        if dito:
            await assistente.receber(sessao["paciente"], "audio", dito)
        else:
            await assistente.avisar_que_nao_entendeu(sessao["paciente"], "audio_falhou")

    banco.atualizar("pacientes", sessao["paciente"], sessao=sessao["sessao"])
    request.app.state.em_segundo_plano(ouvir(), sessao["paciente"])
    return {"ok": True}


# ---------------------------------------------------------------- vídeo, lado da pessoa

class Entrada(BaseModel):
    entrada: str = Field(max_length=40)


class Sdp(BaseModel):
    id: str = Field(max_length=40)
    para: str = Field("", max_length=40)
    sdp: str = Field(max_length=30000)


def sala_de(token: str) -> video.Sala:
    if sala := video.achar(token):
        return sala
    raise HTTPException(404, "Esta chamada já terminou.")


@rotas.get("/video/{token}")
async def ver_sala(token: str):
    return {**sala_de(token).estado(), "servidores": video.servidores(), "reserva": f"{config.VIDEO_RESERVA}-{token[:10]}"}


@rotas.post("/video/{token}/entrada")
async def entrar_na_sala(token: str, dados: Entrada):
    """A página da pessoa repete este aviso enquanto está aberta."""
    sala = sala_de(token)
    sala.entrada, sala.visto = dados.entrada, video.time.monotonic()
    return sala.estado()


@rotas.post("/video/{token}/resposta")
async def responder_oferta(token: str, dados: Sdp):
    sala_de(token).resposta = {"id": dados.id, "sdp": dados.sdp}
    return {"ok": True}
