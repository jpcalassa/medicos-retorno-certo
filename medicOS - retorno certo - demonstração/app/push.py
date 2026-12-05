"""Avisos do cartão por Web Push, sem dados clínicos no alerta do celular."""
import asyncio
import base64
import hashlib
import json
import logging
import re

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from py_vapid import Vapid
from pywebpush import WebPushException, webpush

from . import banco, config

ORDEM_P256 = int("ffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551", 16)
SEGREDO = int.from_bytes(hashlib.sha256((config.CHAVE_SECRETA + " web push").encode()).digest(), "big") % (ORDEM_P256 - 1) + 1
CHAVE = ec.derive_private_key(SEGREDO, ec.SECP256R1())


def chave_publica() -> str:
    dados = CHAVE.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(dados).decode().rstrip("=")


# Destinos HTTPS dos serviços de notificações dos navegadores suportados.
DESTINO = re.compile(
    r"https://(?:fcm\.googleapis\.com|(?:[a-z0-9-]+\.)*push\.apple\.com|"
    r"(?:[a-z0-9-]+\.)*push\.services\.mozilla\.com|(?:[a-z0-9-]+\.)*notify\.windows\.com)"
    r"/[^\s\\#]+", re.ASCII
)


def _enviar(inscricao: dict, aviso: str, caminho: str) -> None:
    if not DESTINO.fullmatch(inscricao["endpoint"]):
        return
    try:
        webpush(subscription_info=inscricao["dados"], data=json.dumps({"titulo": "Retorno Certo", "texto": aviso, "url": caminho}),
                vapid_private_key=Vapid(private_key=CHAVE), timeout=10,
                vapid_claims={"sub": config.ENDERECO if config.ENDERECO.startswith("https://") else "mailto:teste@example.org"}, ttl=86400)
    except WebPushException as erro:
        if erro.response is not None and erro.response.status_code in (404, 410):
            banco.executar("DELETE FROM inscricoes_push WHERE endpoint = ? AND dados = ?", inscricao["endpoint"], inscricao["dados"])
        else:
            logging.warning("O serviço de notificações recusou o envio (HTTP %s)", erro.response.status_code if erro.response is not None else "desconhecido")
    except Exception:
        logging.exception("Erro ao enviar notificação")


async def avisar(paciente_id: int, frase: str) -> None:
    inscricoes = banco.todos("SELECT endpoint, dados FROM inscricoes_push WHERE paciente_id = ?", paciente_id)
    if not inscricoes:
        return
    cartao = banco.um("SELECT codigo FROM cartoes WHERE paciente_id = ?", paciente_id)
    if not cartao:
        return
    avisos = {
        "como_esta": "A UBS quer saber como você está hoje.",
        "sem_resposta": "A UBS está esperando sua resposta.",
        "novo_retorno": "Há uma atualização sobre seu retorno.",
        "chamada_de_video": "A equipe convidou você para uma chamada de vídeo.",
        "encaminhar_urgencia": "Há uma orientação importante da equipe. Abra o aplicativo.",
    }
    texto = avisos.get(frase, "Há uma nova mensagem na sua conversa.")
    await asyncio.gather(*(asyncio.to_thread(_enviar, i, texto, f"/c/{cartao['codigo']}") for i in inscricoes))
