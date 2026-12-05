"""As regras que dão a cor do alerta. São comparações simples, sem IA.

A IA só separa o que a pessoa disse. Quem dá a cor é este arquivo, seguindo o
protocolo do Ministério da Saúde. Quem decide o que fazer é o profissional.

As cores e os nomes são os da classificação de risco do Ministério da Saúde (manual
clínico de 2024, Quadro 2; manual de enfermagem de 2026, Quadro 2):
vermelho: emergência, atendimento imediato (sinal de gravidade)
amarelo:  urgência, atendimento o mais rápido possível (sinal de alarme, ou a dúvida)
verde:    prioridade não urgente (falar com a pessoa hoje)
azul:     conforme horário de chegada: segue o plano que o profissional marcou (nunca "está tudo bem")
Amarelo e vermelho pedem que a equipe fale com a pessoa agora.
"""
import re
from datetime import datetime, timedelta

from .modelos import PESO, URGENTES, Achados, Avaliacao, Caso, Motivo
from .protocolo import Protocolo

MANUAL_A, MANUAL_B = "Manual de dengue do Ministério da Saúde, p. 28", "Manual de dengue do Ministério da Saúde, p. 31 e 32"
EQUIPE = "Regra proposta pela equipe MedicOS"


def dia_da_doenca(caso: Caso, agora: datetime) -> int:
    """O dia em que os sintomas começaram é o 1º dia."""
    return max(1, (agora.date() - caso.inicio_sintomas).days + 1)


def ritmo(p: Protocolo, grupo: str) -> str:
    """A alta do Grupo C segue o ritmo do Grupo B."""
    return p.grupos[grupo].segue


def _frases(campo) -> list[str]:
    return [campo.frase] if campo.frase else []


# ---------------------------------------------------------------- o que a pessoa contou

def motivos_do_relato(p: Protocolo, achados: Achados, caso: Caso, agora: datetime,
                      perguntados: set[str] | None = None) -> list[Motivo]:
    """perguntados: o que o assistente já perguntou nesta conversa.

    Enquanto a pergunta de um sinal não foi feita, a dúvida espera por ela.
    Com None, a conversa acabou e nenhuma dúvida espera mais.
    """
    motivos: list[Motivo] = []

    def ainda_vai_perguntar(id_do_sinal: str) -> bool:
        return perguntados is not None and f"sinal.{id_do_sinal}" not in perguntados

    for sinal in p.sinais.values():
        achado = achados.sinal(sinal.id)
        fonte = p.titulo_da_fonte(sinal.fonte)
        comum = {"regra": f"sinal.{sinal.id}", "frases": achado.frases, "fonte": fonte, "sem": sinal.sem}

        if achado.situacao == "presente":
            motivos.append(Motivo(cor=sinal.cor, texto=sinal.nome, **comum))
        elif achado.situacao == "duvida" and not ainda_vai_perguntar(sinal.id):
            motivos.append(Motivo(cor=sinal.cor, texto=f"Na dúvida: {sinal.nome.lower()}", **comum,
                                  duvida="Uma leitura viu este sinal e a outra não. Na dúvida, o alerta sobe."))
        elif achado.situacao == "falta_saber" and not ainda_vai_perguntar(sinal.id):
            motivos.append(Motivo(cor="verde", texto=f"A confirmar: {sinal.nome.lower()}", **comum,
                                  duvida="A pessoa falou disso, mas falta um detalhe."))
        elif achado.situacao == "parcial":
            motivos.append(Motivo(cor=sinal.cor_se_parcial, texto=sinal.resumo_parcial.capitalize(), **comum))

    if achados.apareceu_sem_dizer_qual and (perguntados is None or "qual_sinal" in perguntados):
        motivos.append(Motivo(regra="lista", cor="amarelo", texto="Disse que apareceu um sinal de perigo, sem dizer qual", sem="essa dúvida",
                              fonte=p.titulo_da_fonte("cartao"), duvida="Não deu para entender qual sinal. Na dúvida, o alerta sobe."))

    motivos += _motivos_da_febre(p, achados, caso, agora)

    if achados.liquidos.valor == "nao_consegue":
        motivos.append(Motivo(regra="liquidos", cor="amarelo", texto="Não consegue beber líquido", frases=_frases(achados.liquidos),
                              fonte="Manual de dengue do Ministério da Saúde, p. 43", sem="a dificuldade de beber líquido"))
    elif achados.liquidos.valor == "pouco":
        motivos.append(Motivo(regra="liquidos", cor="verde", texto="Está bebendo pouco líquido",
                              frases=_frases(achados.liquidos), fonte=EQUIPE))
    if achados.vai_ao_retorno.valor == "nao":
        motivos.append(Motivo(regra="nao_vai", cor="verde", texto="Disse que não vai ao retorno", frases=_frases(achados.vai_ao_retorno),
                              fonte=MANUAL_A if ritmo(p, caso.grupo) == "A" else MANUAL_B))
    if achados.disposicao.valor == "pior":
        motivos.append(Motivo(regra="pior", cor="verde", texto="Disse que está pior", frases=_frases(achados.disposicao), fonte=EQUIPE))
    if achados.pergunta_para_equipe:
        motivos.append(Motivo(regra="pergunta", cor="verde", texto="Fez uma pergunta para a equipe",
                              frases=[achados.pergunta_para_equipe], fonte=EQUIPE))
    if achados.quer_falar_com_pessoa:
        motivos.append(Motivo(regra="quer_pessoa", cor="verde", texto="Pediu para falar com uma pessoa", fonte=EQUIPE))

    if achados.ia_desligada:
        motivos.append(Motivo(regra="ia", cor="verde", texto="A IA está desligada: leia a conversa", fonte=EQUIPE,
                              duvida="O relato foi lido só por uma lista de palavras."))
    elif achados.leituras_que_falharam:
        quantas = "As duas leituras falharam" if len(achados.leituras_que_falharam) == 2 else "Uma das duas leituras falhou"
        motivos.append(Motivo(regra="ia", cor="verde", texto="A IA falhou: leia a conversa", fonte=EQUIPE, duvida=quantas + "."))
    return motivos


def _motivos_da_febre(p: Protocolo, achados: Achados, caso: Caso, agora: datetime) -> list[Motivo]:
    if achados.febre.valor != "nao":
        return []
    examinada_sem_febre = caso.examinado_em and caso.sem_febre_desde and caso.examinado_em >= caso.sem_febre_desde
    if examinada_sem_febre:
        return []
    grupo_a = ritmo(p, caso.grupo) == "A"
    return [Motivo(
        regra="febre_acabou", cor="verde",
        texto="A febre acabou: precisa de nova avaliação hoje", frases=_frases(achados.febre),
        fonte=f"{p.titulo_da_fonte('cartao')}; {'p. 28' if grupo_a else 'p. 31 e 32'}",
        duvida="Tomou remédio para febre há pouco. A febre pode estar só escondida." if achados.remedio_febre.valor == "sim" else "",
    )]


# ---------------------------------------------------------------- o que o tempo e os exames mostram

def motivos_do_caso(p: Protocolo, caso: Caso, agora: datetime) -> list[Motivo]:
    motivos = []
    if motivo := _hematocrito(p, caso):
        motivos.append(motivo)

    tolerancia = timedelta(minutes=p.prazos["minutos_de_tolerancia_do_retorno"])
    if caso.retorno and agora > caso.retorno + tolerancia:
        marcado = f"{caso.retorno:%d/%m}, às {hora(caso.retorno)}"
        if ritmo(p, caso.grupo) == "A":
            motivos.append(Motivo(regra="faltou", quando=f"{caso.retorno:%Y-%m-%d %H:%M}", cor="verde", fonte=MANUAL_A,
                                  texto=f"{dia_da_doenca(caso, agora)}º dia da doença sem nova avaliação (retorno era {marcado})"))
        else:
            motivos.append(Motivo(regra="faltou", quando=f"{caso.retorno:%Y-%m-%d %H:%M}", cor="verde", texto=f"Faltou ao retorno de {marcado}", fonte=MANUAL_B))

    prazo = timedelta(hours=p.prazos["horas_sem_febre_para_encerrar"])
    if caso.sem_febre_desde and agora >= caso.sem_febre_desde + prazo and caso.examinado_em and caso.examinado_em >= caso.sem_febre_desde:
        motivos.append(Motivo(regra="encerrar", quando=f"{agora:%Y-%m-%d}", cor="verde", fonte=MANUAL_B,
                              texto=f"{p.prazos['horas_sem_febre_para_encerrar']} horas sem febre: avaliar se encerra o acompanhamento"))
    return motivos


def _hematocrito(p: Protocolo, caso: Caso) -> Motivo | None:
    """Compara o último hematócrito com o primeiro, que é o valor de base."""
    exames = [e for e in sorted(caso.exames, key=lambda e: e.quando) if e.hematocrito]
    if len(exames) < 2:
        return None
    base, ultimo = exames[0].hematocrito, exames[-1].hematocrito
    aumento = round((ultimo / base - 1) * 100, 6)      # sem o round, 44 sobre 40 daria 10,000000000000009
    if aumento <= p.prazos["aumento_do_hematocrito"]:
        return None
    return Motivo(regra="hematocrito", quando=f"{exames[-1].quando:%Y-%m-%d %H:%M}", cor="amarelo", sem="a subida do hematócrito",
                  texto=f"Hematócrito subiu {aumento:.0f}% (de {numero(base)}% para {numero(ultimo)}%)",
                  fonte="Manual de enfermagem do Ministério da Saúde, 2026, p. 44 e 104: conduta do Grupo C e avaliação médica imediata")


def motivo_parou_de_responder(p: Protocolo, ids_dos_sinais: list[str], achados: Achados) -> Motivo:
    nomes = juntar([p.sinais[i].nome.lower() for i in ids_dos_sinais])
    return Motivo(
        regra="parou_no_sinal", cor=max((p.sinais[i].cor for i in ids_dos_sinais), key=PESO.get, default="amarelo"), texto=f"Falou de {nomes} e parou de responder", fonte=EQUIPE,
        frases=[f for i in ids_dos_sinais for f in achados.sinal(i).frases], sem="o silêncio depois de falar de um sinal",
        duvida="Sem a resposta, não dá para saber se é sinal de alarme. Na dúvida, o alerta sobe.",
    )


def motivo_silencio(tentativas: int) -> Motivo:
    return Motivo(regra="silencio", cor="verde", texto=f"Não respondeu a {tentativas} tentativas de contato", fonte=EQUIPE)


def motivo_nao_comecou(horas: int) -> Motivo:
    return Motivo(regra="nao_comecou", cor="verde", texto=f"Saiu da UPA há mais de {horas} horas e ainda não falou com o assistente", fonte=EQUIPE)


def motivo_visita_pedida(quem: str, pedido: str) -> Motivo:
    return Motivo(regra="visita_pedida", cor="verde", texto=f"{quem} pediu uma visita: {pedido}", fonte=EQUIPE)


def motivo_visita_precisa(quem: str, encontrou: str) -> Motivo:
    """O agente comunitário não avalia sinal de alarme. Se ele pede a equipe, o alerta sobe."""
    return Motivo(regra="visita_precisa", cor="amarelo", texto=f"{quem} fez a visita e pediu a equipe: {encontrou}", fonte=EQUIPE, sem="o pedido feito na visita")


def motivo_erro_do_sistema() -> Motivo:
    return Motivo(regra="erro", cor="verde", texto="O sistema falhou no meio da conversa: leia e responda", fonte=EQUIPE)


def motivo_corrigiu(vezes: int) -> Motivo:
    return Motivo(regra="corrigiu", cor="verde", texto=f"Disse {vezes} vezes que o resumo estava errado: leia a conversa", fonte=EQUIPE)


def motivo_sem_assistente(recusou: bool) -> Motivo:
    texto = "Não quis o assistente: acompanhar por telefone ou visita" if recusou else "Pediu para parar o assistente: acompanhar por telefone ou visita"
    return Motivo(regra="sem_assistente", cor="verde", texto=texto, fonte=EQUIPE)


def motivo_antes_de_autorizar(p: Protocolo, ids_dos_sinais: list[str], frases: list[str]) -> Motivo:
    """Antes da permissão, nada vai para a IA. Só a lista de palavras, que roda aqui mesmo, olha o texto."""
    return Motivo(
        regra="antes_de_autorizar", cor=max((p.sinais[i].cor for i in ids_dos_sinais), key=PESO.get, default="amarelo"), texto=f"Pode ter um sinal: {juntar([p.sinais[i].nome.lower() for i in ids_dos_sinais])}",
        frases=frases, fonte=p.titulo_da_fonte("cartao"), sem="essa dúvida",
        duvida="A pessoa escreveu isto antes de autorizar o assistente. A IA não leu. Na dúvida, o alerta sobe.",
    )


def motivo_escreveu_a_caminho(texto: str, cor: str = "amarelo") -> Motivo:
    """Fica com a cor em que a pessoa foi encaminhada: vermelho continua vermelho. Nunca abaixo de amarelo."""
    return Motivo(regra="escreveu_a_caminho", cor=max(cor, "amarelo", key=PESO.get), texto="Mandou mensagem depois do encaminhamento e ainda não chegou à UPA", frases=[texto],
                  fonte=EQUIPE, sem="essa mensagem", duvida="Pode não estar conseguindo ir. A IA não leu esta mensagem.")


def motivo_nao_chegou(unidade: str, horas: int, cor: str = "amarelo") -> Motivo:
    """Volta com a cor que tinha quando foi encaminhada: vermelho continua vermelho. Nunca abaixo de amarelo."""
    return Motivo(regra="nao_chegou", cor=max(cor, "amarelo", key=PESO.get), texto=f"Encaminhamento para {unidade} há {horas} horas, e ainda não chegou",
                  fonte=EQUIPE, sem="o atraso na chegada à UPA")


# ---------------------------------------------------------------- resultado

def fechar(motivos: list[Motivo], dia: int) -> Avaliacao:
    """A cor é a do motivo mais grave."""
    motivos = sorted(motivos, key=lambda m: -PESO[m.cor])
    cor = motivos[0].cor if motivos else "azul"
    return Avaliacao(cor=cor, motivos=motivos, dia_da_doenca=dia, o_que_mudaria=o_que_mudaria(motivos, cor))


def o_que_mudaria(motivos: list[Motivo], cor: str) -> str:
    """Ajuda o profissional a conferir o motivo da cor, em vez de só confiar nela."""
    if cor not in URGENTES:
        return "Passaria a amarelo com um sinal de alarme, e a vermelho com um sinal de gravidade."
    resto = max((m.cor for m in motivos if PESO[m.cor] < PESO[cor]), key=PESO.get, default="azul")
    return f"Sem {juntar([m.sem for m in motivos if m.cor == cor])}, seria {resto}."


def juntar(partes: list[str]) -> str:
    """["a", "b", "c"] vira "a, b e c"."""
    partes = list(dict.fromkeys(x for x in partes if x))
    return " e ".join([", ".join(partes[:-1]), partes[-1]] if len(partes) > 1 else partes)


def numero(valor: float) -> str:
    return f"{valor:g}".replace(".", ",")


def hora(momento: datetime) -> str:
    """9h, 9h30 ou 0h05."""
    return f"{momento.hour}h{momento:%M}".removesuffix("00") if momento.hour else f"0h{momento:%M}"


def minusculas(texto: str) -> str:
    """"Doença do coração" vira "doença do coração", mas "DPOC" continua "DPOC"."""
    return re.sub(r"\b[A-ZÀ-Ý][a-zà-ÿ]+", lambda m: m.group().lower(), texto)
