"""Junta as partes e liga o sistema.

Para rodar no computador:  python -m app
"""
import asyncio
import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from . import banco, cartoes, config, demonstracao, painel, protocolo, rotas_equipe, rotas_pessoa, rotina, seguranca, push
from .conversa import Assistente
from .leitura.ia import LeitorDeRelatos

WEB = config.RAIZ / "web"
RESULTADOS = config.RAIZ / "avaliacao" / "resultados.json"


@asynccontextmanager
async def ligar(app: FastAPI):
    banco.abrir()
    p = protocolo.carregar()
    if config.DEMONSTRACAO:
        demonstracao.preparar(p)
    assistente = Assistente(p, LeitorDeRelatos(p))
    tarefas: set[asyncio.Task] = set()

    def em_segundo_plano(trabalho, paciente_id: int | None = None) -> None:
        """Se algo der errado no meio da conversa, a equipe é avisada: nenhuma mensagem some em silêncio."""
        async def cuidar():
            try:
                await trabalho
            except Exception:
                logging.exception("Erro em segundo plano")
                if paciente_id:
                    await assistente.falhou(paciente_id)
        tarefa = asyncio.create_task(cuidar())
        tarefas.add(tarefa)
        tarefa.add_done_callback(tarefas.discard)

    app.state.protocolo, app.state.assistente, app.state.em_segundo_plano = p, assistente, em_segundo_plano
    relogio_da_rotina = asyncio.create_task(rotina.rodar(assistente))
    yield
    relogio_da_rotina.cancel()


app = FastAPI(title="Retorno Certo", lifespan=ligar, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def cuidar_do_pedido(request: Request, seguir):
    try:
        return await seguranca.proteger(request, seguir)
    except HTTPException as e:
        return JSONResponse({"detail": e.detail}, e.status_code)


app.include_router(rotas_pessoa.rotas)
app.include_router(rotas_equipe.rotas)


# ---------------------------------------------------------------- páginas

def pagina(arquivo: str):
    async def abrir() -> FileResponse:
        return FileResponse(WEB / arquivo, headers={"Cache-Control": "no-cache"})
    return abrir


# A pessoa com dengue usa o cartão (/c/...). A equipe tem uma parte para cada lugar: UPA, UBS e agente comunitário (ACS).
for endereco, arquivo in {"/": "inicio.html", "/c/{codigo}": "pessoa.html", "/v/{token}": "video.html", "/entrar": "entrar.html",
                          "/upa": "equipe.html", "/ubs": "equipe.html", "/acs": "equipe.html",
                          "/cartoes": "cartoes.html", "/ia": "ia.html", "/privacidade": "privacidade.html"}.items():
    app.get(endereco, include_in_schema=False)(pagina(arquivo))


@app.get("/equipe", include_in_schema=False)
async def equipe_antiga() -> RedirectResponse:
    """O endereço antigo, com as telas de todos juntas. A página inicial leva a cada parte."""
    return RedirectResponse("/")


@app.get("/celular")
async def celular_da_demonstracao(request: Request):
    if not config.DEMONSTRACAO:
        raise HTTPException(404)
    if not seguranca.conferir(request.cookies.get(rotas_equipe.COOKIE)):
        return RedirectResponse("/entrar?para=/celular")
    return RedirectResponse(f"/c/{cartoes.codigo_do_cartao(1)}#celular", headers={"Cache-Control": "no-store"})


@app.get("/qr/{codigo}.svg")
async def qr(codigo: str):
    achado = cartoes.procurar(codigo)
    if not achado:
        raise HTTPException(404)
    return Response(cartoes.qr(achado["codigo"]), media_type="image/svg+xml")


@app.get("/manifest/{codigo}.webmanifest")
async def manifest(codigo: str):
    achado = cartoes.procurar(codigo)
    if not achado:
        raise HTTPException(404)
    caminho = f"/c/{achado['codigo']}"
    return JSONResponse({"name": "Retorno Certo", "short_name": "Retorno Certo", "id": caminho,
                         "start_url": caminho, "scope": "/c/", "display": "standalone",
                         "background_color": "#ffffff", "theme_color": "#0c3b45",
                         "icons": [{"src": "/web/icone-pwa-192.png", "sizes": "192x192", "type": "image/png"},
                                   {"src": "/web/icone-pwa-512.png", "sizes": "512x512", "type": "image/png"}]},
                        media_type="application/manifest+json", headers={"Cache-Control": "no-store"})


@app.get("/sw.js")
async def service_worker():
    return FileResponse(WEB / "sw.js", media_type="application/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/api/avaliacao")
async def avaliacao(request: Request):
    """Resultado do teste da IA. Sem o arquivo, a página diz que ainda não foi testada."""
    p = request.app.state.protocolo
    return {"resultados": json.loads(RESULTADOS.read_text(encoding="utf-8")) if RESULTADOS.exists() else None, "uso": painel.uso_da_ia(),
            "protocolo": {"versao": p.versao, "revisado_por": p.revisado_por, "fontes": p.fontes}, "modelos": [config.MODELO_LEITURA_1, config.MODELO_LEITURA_2],
            "voz": {"onde": config.VOZ or "navegador", "modelo": config.MODELO_VOZ}}


@app.get("/saude")
async def saude():
    return {"ok": True}


app.mount("/web", StaticFiles(directory=WEB), name="web")
