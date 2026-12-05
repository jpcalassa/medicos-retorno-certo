"""Leitura por palavras: procura os sinais com uma lista de expressões do protocolo.

Serve para três coisas:
1. conferir as leituras da IA (se a lista achou e a IA não, o sistema pergunta);
2. manter o sistema de pé se a IA falhar;
3. ser a comparação do teste: "por que não uma busca simples?".
"""
import re

from ..modelos import Fala
from ..protocolo import Protocolo, sem_acento

# "não", "sem" ou "nem" até 3 palavras antes do sinal, na mesma parte da frase.
_NEGACAO = re.compile(r"\b(nao|sem|nem|nenhum|nenhuma|nunca|nada de)\b(\W+\w+){0,3}\W*$")
_QUEBRA = re.compile(r"[.!?;,:\n]|\b(mas|porem|so|agora|so que)\b")


def _negado(antes: str) -> bool:
    """Olha só o pedaço da frase que vem logo antes do sinal."""
    partes = _QUEBRA.split(antes)
    ultima = next((p for p in reversed(partes) if p), "") if not antes.rstrip().endswith((",", ".", ";")) else ""
    return bool(_NEGACAO.search(ultima))


def _procurar(padroes, texto: str) -> tuple[str, bool] | None:
    """Devolve (trecho, negado). Prefere um trecho afirmado a um negado."""
    achado = None
    for padrao in padroes:
        for m in padrao.finditer(texto):
            # "não estou conseguindo respirar" já traz o "não" dentro da expressão
            negado = not m.group().startswith(("nao ", "sem ", "quase nao")) and _negado(texto[:m.start()])
            if not negado:
                return m.group(), False
            achado = achado or (m.group(), True)
    return achado


def ler(protocolo: Protocolo, falas: list[Fala]) -> dict:
    """Lê só o que a pessoa disse, nunca as perguntas do assistente."""
    texto = sem_acento(" . ".join(f.resposta for f in falas if f.tipo != "botao"))
    sinais = {}
    for sinal in protocolo.sinais.values():
        if achado := _procurar(sinal.palavras, texto):
            trecho, negado = achado
            sinais[sinal.id] = {"achou": not negado, "trecho": trecho}

    febre, trecho = "nao_falou", ""
    if achado := _procurar(protocolo.febre["palavras_nao"], texto):
        febre, trecho = "nao", achado[0]
    elif (achado := _procurar(protocolo.febre["palavras_sim"], texto)) and not achado[1]:
        febre, trecho = "sim", achado[0]
    return {"sinais": sinais, "febre": {"valor": febre, "trecho": trecho}}
