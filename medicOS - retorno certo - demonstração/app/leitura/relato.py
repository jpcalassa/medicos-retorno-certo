"""Lê a conversa: tira o que identifica a pessoa, faz as três leituras e junta tudo em uma ficha."""
from ..modelos import Achados, Fala, LeituraFeita
from ..privacidade import tirar_identificacao
from ..protocolo import Protocolo
from . import ia, palavras
from .juntar import juntar

_NADA = {"valor": "nao_falou", "frase": ""}
LEITURA_VAZIA = {"sinais": {}, "febre": _NADA, "remedio_febre": _NADA, "liquidos": _NADA, "disposicao": _NADA,
                 "vai_ao_retorno": _NADA, "pergunta_para_equipe": "", "quer_falar_com_pessoa": False}


async def ler_conversa(p: Protocolo, leitor: ia.LeitorDeRelatos, falas: list[Fala], botoes: dict[str, int],
                       nomes: list[str]) -> tuple[Achados, list[LeituraFeita]]:
    """nomes: nome da pessoa e de quem mais possa aparecer na fala, para apagar antes de enviar."""
    falas = [f.model_copy(update={"resposta": tirar_identificacao(f.resposta, nomes)}) for f in falas]

    lista = palavras.ler(p, falas)
    feitas = [LeituraFeita(leitor="palavras", modelo="lista de palavras do protocolo", saida=lista)]

    # Se a pessoa só tocou em botões, não há nada para a IA interpretar.
    if all(f.tipo == "botao" for f in falas):
        return juntar(p, falas, LEITURA_VAZIA, LEITURA_VAZIA, lista, botoes), feitas
    if not ia.ligada():
        return juntar(p, falas, None, None, lista, botoes, ia_desligada=True), feitas

    leitura_1, leitura_2 = await leitor.ler(falas)
    feitas += [leitura_1, leitura_2]
    return juntar(p, falas, leitura_1.saida or None, leitura_2.saida or None, lista, botoes), feitas
