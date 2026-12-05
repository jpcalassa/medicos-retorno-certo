"""python -m app conferir: diz em palavras simples o que está pronto e o que falta.

Faz um teste de verdade em cada serviço que tiver chave. O da IA lê uma frase de teste e custa centavos.
"""
import asyncio
import io
import json
import os
import wave

import httpx

from . import config, protocolo, voz
from .leitura import ia
from .modelos import Fala

PRONTO, AVISO, ERRO = "  pronto ", "  falta  ", "  ERRO   "


async def _protocolo() -> tuple[str, str]:
    p = protocolo.carregar()
    if not p.revisado_por:
        return AVISO, "Revisão da saúde: ninguém assinou o protocolo. Depois de revisar protocolos/dengue.yaml, preencha “revisado_por”."
    return PRONTO, f"Protocolo versão {p.versao}, revisado por {p.revisado_por}."


# Uma frase inventada, com um sinal de alarme no meio. As duas leituras precisam achar a dor na barriga.
FRASE_DE_TESTE = "Hoje acordei sem febre, graças a Deus. Nem vou no posto hoje. Só essa dor na barriga que não larga."


async def _ia() -> tuple[str, str]:
    if not ia.ligada():
        return AVISO, "IA: sem chave. O sistema funciona, mas lê os relatos só por uma lista de palavras. Veja docs/CONTAS.md, passo 1."
    feitas = await ia.LeitorDeRelatos(protocolo.carregar()).ler([Fala(pergunta="Como você está hoje?", resposta=FRASE_DE_TESTE, tipo="audio")])
    if erros := [f"{f.modelo}: {f.erro}" for f in feitas if f.erro]:
        return ERRO, "IA: " + "; ".join(erros) + ". Se falar em crédito, adicione saldo na Claude Console. Se falar em 401, a chave está errada."
    viram = [(f.saida["sinais"].get("dor_barriga") or {}).get("situacao") not in (None, "nao_falou", "negado") for f in feitas]
    custo = sum(ia.custo_em_dolares(f.modelo, f.tokens_entrada, f.tokens_saida) for f in feitas)
    tempo = max(f.segundos for f in feitas)
    if not all(viram):
        return ERRO, f"IA: respondeu, mas não viu a dor na barriga da frase de teste em {viram.count(False)} das 2 leituras. Rode de novo."
    return PRONTO, f"IA: as duas leituras viram a dor na barriga da frase de teste, em {tempo:.0f} segundos e por cerca de US$ {custo:.3f}."


async def _voz() -> tuple[str, str]:
    if not voz.ligada():
        return AVISO, "Voz: sem chave da Groq. O celular ainda usa o reconhecimento de voz do próprio navegador, quando existe. Veja docs/CONTAS.md, passo 2."
    silencio = io.BytesIO()
    with wave.open(silencio, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000), w.writeframes(bytes(32000))
    try:
        if config.VOZ == "groq":
            await voz.pela_internet(silencio.getvalue(), "audio/wav", "Teste.")
        else:
            await asyncio.to_thread(voz.neste_computador, silencio.getvalue(), "Teste.")
    except Exception as e:
        return ERRO, f"Voz: {e}"
    return PRONTO, f"Voz: transcrição ligada ({config.VOZ}, {config.MODELO_VOZ}). Agora teste com um áudio de verdade pelo celular."


async def _endereco() -> tuple[str, str]:
    if "localhost" in config.ENDERECO or "127.0.0.1" in config.ENDERECO:
        return AVISO, f"Endereço: {config.ENDERECO} só abre neste computador. Publique o sistema antes de imprimir os cartões. Veja docs/CONTAS.md, passo 3."
    if not config.ENDERECO.startswith("https://"):
        return ERRO, f"Endereço: {config.ENDERECO} não começa com https. O celular não libera o microfone nem a câmera."
    try:
        async with httpx.AsyncClient(timeout=70) as http:                 # no plano grátis do Render, acordar leva cerca de um minuto
            no_ar = (await http.get(f"{config.ENDERECO}/saude")).status_code == 200
    except httpx.HTTPError:
        no_ar = False
    return (PRONTO, f"Endereço: {config.ENDERECO} está no ar.") if no_ar else (ERRO, f"Endereço: {config.ENDERECO} não respondeu.")


async def _chave() -> tuple[str, str]:
    if "CHAVE_SECRETA" in os.environ:
        return PRONTO, "Chave secreta: fixa. Os códigos dos cartões e o PIN não mudam."
    if "RENDER" in os.environ:
        return ERRO, "Chave secreta: falta CHAVE_SECRETA no Render. Sem ela, os cartões impressos param de valer a cada reinício."
    return PRONTO, "Chave secreta: guardada neste computador. No ar, a chave é outra, então imprima os cartões pelo endereço público."


async def _video() -> tuple[str, str]:
    if config.TURN:
        return PRONTO, "Vídeo: com servidor TURN. Teste na rede que vai usar."
    return AVISO, "Vídeo: sem servidor TURN. Funciona na maioria das redes, mas teste na rede que vai usar. Se falhar, a tela oferece a sala reserva."


async def _teste_da_ia() -> tuple[str, str]:
    arquivo = config.RAIZ / "avaliacao" / "resultados.json"
    if not arquivo.exists():
        return AVISO, "Teste da IA: o resultado não está na pasta avaliacao, e a página /ia diz que não foi testada."
    r = json.loads(arquivo.read_text(encoding="utf-8"))
    certos, total = r["metodos"][-1]["percebeu"]
    return PRONTO, f"Teste da IA: {r['relatos']} falas em {r['quando']}. Percebeu {certos} de {total} sinais."


async def _tudo() -> list[tuple[str, str]]:
    return [await parte() for parte in (_protocolo, _ia, _voz, _endereco, _chave, _video, _teste_da_ia)]


def conferir() -> int:
    """Devolve 1 se algo está errado. O que só falta não é erro: o sistema funciona sem."""
    print("\n  Conferindo o Retorno Certo\n")
    partes = asyncio.run(_tudo())
    for situacao, texto in partes:
        print(situacao, texto)
    print()
    return int(any(situacao == ERRO for situacao, _ in partes))
