"""Login assinado, confirmação da pessoa pelo telefone, limite de tentativas e cabeçalhos de segurança."""
import base64
import hashlib
import hmac
import json
import re
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from . import banco, config


def _assinatura(corpo: str) -> str:
    return hmac.new(config.CHAVE_SECRETA.encode(), corpo.encode(), hashlib.sha256).hexdigest()


def assinar(dados: dict, horas: float) -> str:
    """Texto que o navegador guarda. Dá para ler, mas não dá para mudar sem a chave."""
    corpo = base64.urlsafe_b64encode(json.dumps({**dados, "vale_ate": time.time() + horas * 3600}).encode()).decode()
    return f"{corpo}.{_assinatura(corpo)}"


def conferir(texto: str | None) -> dict | None:
    corpo, _, assinatura = (texto or "").partition(".")
    if not corpo or not hmac.compare_digest(assinatura, _assinatura(corpo)):
        return None
    dados = json.loads(base64.urlsafe_b64decode(corpo))
    return dados if dados["vale_ate"] > time.time() else None


_vezes: dict[str, deque] = defaultdict(deque)


def _de_onde(request: Request) -> str:
    """Endereço de internet de quem pediu. O Render e o túnel ficam atrás da Cloudflare, que informa o endereço verdadeiro neste cabeçalho."""
    return request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "")


def _recentes(chave: str, segundos: int) -> deque:
    """As vezes em que isto aconteceu há pouco."""
    fila = _vezes[chave]
    while fila and time.monotonic() - fila[0] > segundos:
        fila.popleft()
    return fila


def limitar(request: Request, o_que: str, vezes: int, segundos: int) -> None:
    """Barra quem repete demais a mesma ação, pelo endereço de internet."""
    fila = _recentes(f"{o_que}:{_de_onde(request)}", segundos)
    if len(fila) >= vezes:
        raise HTTPException(429, "Muitas tentativas. Espere um minuto e tente de novo.")
    fila.append(time.monotonic())


ERROS_POR_DIA = 10


def telefone_confere(paciente: dict, escrito: str) -> bool | None:
    """Os 4 últimos números do telefone dado na UPA. Sem isso, bastaria uma foto do cartão para falar no lugar da pessoa.

    Devolve None se já houve erros demais com este cartão. São 10 mil combinações e 10 tentativas por dia.
    """
    erros = _recentes(f"telefone:{banco.identidade()}:{paciente['id']}", 24 * 3600)
    if len(erros) >= ERROS_POR_DIA:
        return None
    certo, dado = (re.sub("[^0-9]", "", t)[-4:] for t in (paciente["telefone"], escrito))
    if len(dado) == 4 and hmac.compare_digest(dado, certo):
        return True
    erros.append(time.monotonic())
    return False


CABECALHOS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; media-src 'self' blob:; object-src 'none'; "
                               "base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "Permissions-Policy": "camera=(self), microphone=(self), geolocation=()",
    "Referrer-Policy": "no-referrer",               # o endereço da página tem o código do cartão
    "X-Content-Type-Options": "nosniff",
    "Strict-Transport-Security": "max-age=31536000",
}


async def proteger(request: Request, seguir):
    """Roda em todo pedido: recusa formulário enviado por outro site e põe os cabeçalhos."""
    if request.method != "GET" and request.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
        raise HTTPException(403, "Pedido de outro site")
    resposta = await seguir(request)
    for nome, valor in CABECALHOS.items():
        resposta.headers.setdefault(nome, valor)
    if request.url.path.startswith(("/api", "/c/", "/v/")):
        resposta.headers["Cache-Control"] = "no-store"
    return resposta
