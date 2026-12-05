"""Transforma áudio em texto com o Whisper, pela internet (Groq) ou neste computador.

O áudio nunca é gravado em disco nem no banco: some da memória depois de virar texto.
"""
import asyncio
import io
import logging
from functools import cache

import httpx

from . import config
from .protocolo import sem_acento

ENDERECO_GROQ = "https://api.groq.com/openai/v1/audio/transcriptions"
TAMANHO_MAXIMO = 20 * 1024 * 1024

# Dica de vocabulário: melhora a escrita de palavras que o Whisper costuma trocar.
VOCABULARIO = {
    "relato": "Relato de uma pessoa com suspeita de dengue: febre, dor na barriga, vômito, gengiva sangrando, tontura, xixi, falta de ar, "
              "suor frio, dipirona, soro caseiro, posto, UPA.",
    "ditado": "Ditado da enfermagem na saída da UPA: paciente com suspeita de dengue, hipertensa, diabético, gestante, sintomas desde sábado, "
              "hematócrito 38, plaquetas 160 mil, UBS, retorno.",
}
EXTENSOES = {"audio/ogg": "ogg", "audio/webm": "webm", "audio/mp4": "m4a", "audio/mpeg": "mp3", "audio/wav": "wav", "audio/x-wav": "wav", "audio/aac": "m4a"}

# Textos que o Whisper inventa quando o áudio está em silêncio. O do site apareceu nos nossos testes, em 04/12/2026.
INVENCOES = ("amara.org", "legendas pela comunidade", "inscreva-se", "obrigado por assistir", "obrigada por assistir", "e ai, pessoal", "acesse o nosso site", "www.")


def ligada() -> bool:
    return config.VOZ in ("groq", "local")


async def transcrever(audio: bytes, tipo: str, assunto: str = "relato") -> str:
    """Devolve o texto, ou vazio se não deu para ouvir."""
    if not ligada() or not audio or len(audio) > TAMANHO_MAXIMO:
        return ""
    try:
        if config.VOZ == "groq":
            texto = await pela_internet(audio, tipo, VOCABULARIO[assunto])
        else:
            texto = await asyncio.to_thread(neste_computador, audio, VOCABULARIO[assunto])
    except Exception as e:
        logging.error("A transcrição falhou: %s", e)
        return ""
    texto = texto.strip()
    inventado = any(x in sem_acento(texto) for x in INVENCOES)
    return "" if inventado or not any(c.isalnum() for c in texto) else texto


async def pela_internet(audio: bytes, tipo: str, vocabulario: str) -> str:
    tipo = tipo.split(";")[0].strip().lower()
    arquivo = (f"audio.{EXTENSOES.get(tipo, 'ogg')}", audio, tipo)
    async with httpx.AsyncClient(timeout=30) as cliente:
        resposta = await cliente.post(
            ENDERECO_GROQ, headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"}, files={"file": arquivo},
            data={"model": config.MODELO_VOZ, "language": "pt", "temperature": "0", "response_format": "verbose_json", "prompt": vocabulario})
    if resposta.is_error:
        raise RuntimeError(f"Groq respondeu {resposta.status_code}: {resposta.text[:200]}")
    dados = resposta.json()
    trechos = dados.get("segments") or []
    # Com barulho e ninguém falando, ele chuta uma frase. Certeza abaixo de -1 é o limite que o próprio Whisper usa para não confiar.
    if trechos and all(t.get("no_speech_prob", 0) > 0.8 or t.get("avg_logprob", 0) < -1 for t in trechos):
        return ""
    return dados["text"]


@cache
def _modelo():
    from faster_whisper import WhisperModel          # opcional: pip install faster-whisper
    return WhisperModel(config.MODELO_VOZ, device="cpu", compute_type="int8")


def neste_computador(audio: bytes, vocabulario: str) -> str:
    trechos, _ = _modelo().transcribe(io.BytesIO(audio), language="pt", initial_prompt=vocabulario, vad_filter=True)
    return " ".join(t.text.strip() for t in trechos)
