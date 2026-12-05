"""Junta as leituras em uma ficha só. Regra geral: na dúvida, o sinal não some.

| Leitura 1   | Leitura 2   | Resultado                                            |
|-------------|-------------|------------------------------------------------------|
| presente    | presente    | presente                                             |
| presente    | outra coisa | duvida: o assistente pergunta; se continuar, sobe    |
| falta_saber | qualquer    | falta_saber: o assistente pergunta                   |
| não falou   | não falou   | falta_saber, se a lista de palavras achou o sinal    |
"""
import re

from ..modelos import AchadoDeSinal, Achados, Campo, Fala
from ..protocolo import Protocolo, sem_acento

_ORDEM = {"nao_falou": 0, "negado": 1, "parcial": 2, "falta_saber": 3, "presente": 4}


def _so_letras(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", sem_acento(texto)).strip()


def frase_existe(frase: str, falas: list[Fala]) -> bool:
    """A IA só pode citar o que a pessoa disse. Aqui o código confere, letra por letra."""
    alvo = _so_letras(frase)
    return bool(alvo) and any(alvo in _so_letras(f.resposta) for f in falas)


def frase_com(trecho: str, falas: list[Fala]) -> str:
    """Acha, na fala original, a frase em que a lista de palavras encontrou o sinal."""
    for fala in falas:
        for frase in re.split(r"(?<=[.!?;\n])\s+", fala.resposta):
            if trecho and trecho in sem_acento(frase):
                return frase.strip(" .")
    return trecho


def juntar_situacao(leitura_1: str | None, leitura_2: str | None, lista_achou: bool) -> str:
    """None quer dizer que aquela leitura falhou ou está desligada."""
    leituras = [x for x in (leitura_1, leitura_2) if x is not None]
    if not leituras:
        return "falta_saber" if lista_achou else "nao_falou"
    maior, menor = max(leituras, key=_ORDEM.get), min(leituras, key=_ORDEM.get)
    if maior == "presente":
        return "presente" if menor == "presente" else "duvida"
    if maior == "nao_falou" and lista_achou:
        return "falta_saber"
    return maior


def _do_leitor(saida: dict | None, id_do_sinal: str, falas: list[Fala]) -> tuple[str | None, list[str]]:
    """Situação e frases de um leitor, já sem as frases que a pessoa não disse."""
    if saida is None:
        return None, []
    item = saida["sinais"].get(id_do_sinal)
    if not item:
        return "nao_falou", []
    situacao = item["situacao"]
    frases = [f for f in item["frases"] if frase_existe(f, falas)]
    if not frases and situacao == "presente":
        return "falta_saber", []          # sem frase que sustente, vira pergunta
    if not frases and situacao in ("falta_saber", "parcial"):
        return "nao_falou", []
    return situacao, frases


def _juntar_febre(leituras: list[dict | None], lista: dict, falas: list[Fala]) -> Campo:
    da_ia = [x["febre"] for x in leituras if x is not None]
    if not da_ia:
        return Campo(valor=lista["febre"]["valor"], frase=frase_com(lista["febre"]["trecho"], falas))
    ditas = [f for f in da_ia if f["valor"] != "nao_falou"]
    if not ditas or len({f["valor"] for f in ditas}) > 1:
        return Campo()                    # ninguém viu, ou discordaram: o assistente pergunta
    return Campo(valor=ditas[0]["valor"], frase=next((f["frase"] for f in ditas if frase_existe(f["frase"], falas)), ""))


def juntar(protocolo: Protocolo, falas: list[Fala], leitura_1: dict | None, leitura_2: dict | None,
           lista: dict, botoes: dict[str, int], ia_desligada: bool = False) -> Achados:
    """botoes: em cada pergunta, o número do botão que a pessoa tocou. O botão vale mais que a leitura."""
    achados = Achados(ia_desligada=ia_desligada)
    for nome, saida in (("ia_1", leitura_1), ("ia_2", leitura_2)):
        if saida is None:
            achados.leituras_que_falharam.append(nome)

    for id_do_sinal in protocolo.sinais:
        s1, frases_1 = _do_leitor(leitura_1, id_do_sinal, falas)
        s2, frases_2 = _do_leitor(leitura_2, id_do_sinal, falas)
        na_lista = lista["sinais"].get(id_do_sinal, {})
        situacao = juntar_situacao(s1, s2, bool(na_lista.get("achou")))

        frases = []
        for f in sorted(frases_1 + frases_2, key=len, reverse=True):
            if not any(_so_letras(f) in _so_letras(g) for g in frases):
                frases.append(f)
        if not frases and na_lista.get("achou") and situacao != "nao_falou":
            frases = [frase_com(na_lista["trecho"], falas)]
        ordem = " ".join(_so_letras(f.resposta) for f in falas)
        frases.sort(key=lambda f: ordem.find(_so_letras(f)))

        achados.sinais[id_do_sinal] = AchadoDeSinal(
            situacao=situacao, frases=frases[:3],
            leituras={"ia_1": s1 or "falhou", "ia_2": s2 or "falhou", "palavras": "achou" if na_lista.get("achou") else "nao_achou"},
        )

    achados.febre = _juntar_febre([leitura_1, leitura_2], lista, falas)
    if leitura_1:
        for campo in ("remedio_febre", "liquidos", "disposicao", "vai_ao_retorno"):
            lido = leitura_1[campo]
            if lido["valor"] != "nao_falou" and frase_existe(lido["frase"], falas):
                setattr(achados, campo, Campo(**lido))
        if frase_existe(leitura_1["pergunta_para_equipe"], falas):
            achados.pergunta_para_equipe = leitura_1["pergunta_para_equipe"]
        achados.quer_falar_com_pessoa = leitura_1["quer_falar_com_pessoa"]

    aplicar_botoes(protocolo, achados, botoes)
    if "lista" in botoes and protocolo.perguntas["lista"].botoes[botoes["lista"]].vale == "apareceu":
        achados.apareceu_sem_dizer_qual = not _disse_qual(protocolo, achados, falas)
    return achados


def _disse_qual(protocolo: Protocolo, achados: Achados, falas: list[Fala]) -> bool:
    """Depois de tocar em "Apareceu", algum sinal foi encontrado na resposta a "Qual deles?"."""
    respostas = [f for f in falas if f.pergunta.endswith(protocolo.perguntas["qual_sinal"].texto)]
    achou = achados.com_situacao("presente", "duvida", "falta_saber", "parcial")
    return any(frase_existe(frase, respostas) for i in achou for frase in achados.sinal(i).frases)


def aplicar_botoes(protocolo: Protocolo, achados: Achados, botoes: dict[str, int]) -> None:
    for pergunta, numero in botoes.items():
        botao = protocolo.pergunta(pergunta).botoes[numero]
        texto, valor = botao.texto, botao.vale
        if pergunta.startswith("sinal."):
            atual = achados.sinais.setdefault(pergunta.removeprefix("sinal."), AchadoDeSinal())
            atual.situacao, atual.pelo_botao = valor, True
            if texto not in atual.frases:
                atual.frases.append(texto)
        elif pergunta == "lista" and valor == "nenhum":
            for id_do_sinal in protocolo.sinais:
                atual = achados.sinais.setdefault(id_do_sinal, AchadoDeSinal())
                if atual.situacao == "nao_falou":
                    atual.situacao, atual.pelo_botao, atual.frases = "negado", True, [texto]
        elif pergunta in ("febre", "remedio_febre", "liquidos"):
            setattr(achados, pergunta, Campo(valor=valor, frase=texto))
