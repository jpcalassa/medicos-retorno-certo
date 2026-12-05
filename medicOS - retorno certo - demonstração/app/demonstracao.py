"""Dados fictícios e a história da demonstração. Todas as pessoas, telefones e unidades daqui são inventados.

No site, a história acontece na hora real: ao abrir, o que vai de domingo até terça, 8h, já passou (veja recomecar).
As duas cenas com relógio simulado ficaram só para os testes, que conferem datas fixas.
"""
from datetime import date, datetime, timedelta

from . import agenda, alertas, banco, cartoes, painel, regras, relogio
from .modelos import Achados, AchadoDeSinal, Campo, Fala
from .protocolo import Protocolo

UNIDADES = [
    ("upa", "upa", "UPA Central", "Avenida Central, 1000", "(62) 3000-0001"),
    ("flores", "ubs", "UBS Jardim das Flores", "Rua das Rosas, 50", "(62) 3000-0002"),
]
PROFISSIONAIS = [
    ("paula", "Enf. Paula", "enfermagem", "upa"),
    ("carla", "Enf. Carla", "enfermagem", "flores"),
    ("rita", "Enf. Rita", "enfermagem", "flores"),          # recebe o alerta que a Enf. Carla não atendeu
    ("jorge", "ACS Jorge", "acs", "flores"),
]
# Uma pessoa só apresenta tudo: cada tela abre com o login de quem trabalha naquele lugar.
QUEM_TRABALHA = {"upa": "paula", "ubs": "carla", "acs": "jorge"}

DOMINGO, SEGUNDA, TERCA = (datetime(2026, 12, d) for d in (6, 7, 8))
CENAS = [
    {"id": "domingo", "quando": DOMINGO.replace(hour=20), "nome": "Domingo, 20h: saída da UPA", "tela": "saida"},
    {"id": "terca", "quando": TERCA.replace(hour=8), "nome": "Terça, 8h: em casa", "tela": "fila"},
]

# Cartões 1 a 6: os personagens. A frase de cada um vai no verso do cartão, para quem quiser testar.
PERSONAGENS = {
    1: ("Lúcia Andrade", "Hoje acordei sem febre, graças a Deus. Nem vou no posto hoje. Só essa dor na barriga que não larga."),
    2: ("Antônio Barros", "Fico tonto toda vez que levanto da cama."),
    3: ("Marina Lopes", "Estou sem febre desde ontem e bebendo bastante água de coco."),
    4: ("João Pedro Nunes", "Minha vizinha não para de vomitar. Eu só estou com o corpo doído."),
    5: ("Beatriz Souza", "Estou com muita dor no corpo. Posso tomar ibuprofeno?"),
    6: ("Raimundo Teles", ""),
}
CARTOES = 10                    # uma folha A4. Do 7 ao 10 ficam em branco, para cadastrar à vontade


def telefone(numero: int) -> str:
    """O do cartão 2 termina em 0002. A pessoa digita esses 4 números na primeira vez que abre o cartão."""
    return f"(62) 90000-{numero:04d}"


def reiniciar() -> None:
    banco.limpar()
    for id_, tipo, nome, endereco, telefone in UNIDADES:
        banco.inserir("unidades", id=id_, tipo=tipo, nome=nome, endereco=endereco, telefone=telefone)
    ordem: dict[str, int] = {}
    for id_, nome, papel, unidade in PROFISSIONAIS:
        ordem[unidade] = ordem.get(unidade, 0) + 1
        banco.inserir("profissionais", id=id_, nome=nome, papel=papel, unidade_id=unidade, ordem=ordem[unidade])
    cartoes.criar(CARTOES)


def preparar(p: Protocolo) -> None:
    """Na primeira vez que o sistema abre, ou quando a lista de profissionais daqui mudou, monta a história."""
    if {x["id"] for x in banco.todos("SELECT id FROM profissionais")} != {x[0] for x in PROFISSIONAIS}:
        recomecar(p)


def recomecar(p: Protocolo) -> None:
    """A história no relógio de verdade, sem cenas: o que aconteceu de domingo até terça, 8h, termina agora.

    Tudo é adiantado pelo mesmo tanto. Assim, os prazos e o dia da doença ficam como na história.
    A Dona Lúcia fica de fora: a UPA a cadastra ao vivo, no cartão 1, e logo depois ela conta como está.
    """
    reiniciar()
    real = relogio.agora()
    agora = real.replace(minute=real.minute // 30 * 30, second=0)        # horários redondos, como os da agenda
    desloc = agora - TERCA.replace(hour=8)
    for nome, quando, acontecer in _acontecimentos(p, desloc):
        if nome.startswith("lucia"):
            continue
        relogio.ir_para(quando)
        acontecer()
    banco.guardar_ajuste("avanco_do_relogio", "0")
    alertas.ver()                     # tudo começa visto: o que acontecer daqui em diante aparece como novo na fila


def ir_para_cena(p: Protocolo, id_da_cena: str) -> None:
    cena = next(c for c in CENAS if c["id"] == id_da_cena)
    if id_da_cena == "domingo" or not banco.um("SELECT id FROM unidades") or relogio.agora() > cena["quando"]:
        reiniciar()
    # Uma conversa que ficou aberta antes do salto não pode virar "parou de responder".
    banco.executar("UPDATE contatos SET terminado_em = ?, etapa = 'fim' WHERE terminado_em IS NULL", relogio.agora())
    for nome, quando, acontecer in _acontecimentos(p):
        if quando <= cena["quando"] and not banco.ajuste(f"aconteceu {nome}"):
            relogio.ir_para(quando)
            acontecer()
            banco.guardar_ajuste(f"aconteceu {nome}", "sim")
    relogio.ir_para(cena["quando"])
    alertas.ver()                     # a cena começa com tudo visto: o que acontecer daqui em diante aparece como novo na fila


# ---------------------------------------------------------------- o que acontece em cada hora

def _acontecimentos(p: Protocolo, desloc: timedelta = timedelta()):
    """(nome, quando, função). A ordem é a do tempo. O deslocamento leva a história para o relógio de verdade."""
    dias = timedelta(days=((TERCA.replace(hour=8) + desloc).date() - TERCA.date()).days)

    def as_(dia: datetime, horario: str) -> datetime:
        return datetime.combine(dia.date(), datetime.strptime(horario, "%H:%M").time()) + desloc

    def inicio(dia: date) -> date:                  # o início dos sintomas anda os mesmos dias que a terça
        return dia + dias

    def fazer(acao, *dados, **campos):
        return lambda: acao(p, *dados, **campos)

    com_febre = Achados(febre=Campo(valor="sim", frase="febre"), liquidos=Campo(valor="bem", frase="bebendo bastante água"))
    sem_febre = Achados(febre=Campo(valor="nao", frase="A febre passou"))

    lista = [
        # Antônio: a febre sumiu, e ele não voltou ao posto. O agente vai até a casa.
        ("antonio", as_(DOMINGO, "09:00"), fazer(_cadastrar, 2, 71, ["diabetes"], inicio(date(2026, 12, 4)), "Rua dos Ipês, 33", 41, 150000, as_(SEGUNDA, "16:30"))),
        ("antonio segunda", as_(SEGUNDA, "07:38"), fazer(_conversar, 2, sem_febre, "A febre passou. Já estou bem melhor.")),
        ("antonio faltou", as_(SEGUNDA, "17:50"), fazer(_faltar, 2)),
        ("antonio visita", as_(TERCA, "07:40"), fazer(_pedir_visita, 2, "Faltou ao retorno e não atende o telefone.")),
        # Raimundo: não respondeu na segunda, e o agente já foi até a casa.
        ("raimundo", as_(DOMINGO, "16:00"), fazer(_cadastrar, 6, 66, ["hipertensao"], inicio(date(2026, 12, 5)), "Rua dos Lírios, 210", 42, 158000, as_(SEGUNDA, "11:00"))),
        ("raimundo sumiu", as_(SEGUNDA, "11:30"), fazer(_nao_responder, 6)),
        ("raimundo visita", as_(SEGUNDA, "15:10"), fazer(_visitar, 6, "Estava com o celular desligado. Sem sinais de perigo. Avisei do novo retorno.", as_(TERCA, "11:00"))),
        # Marina: a febre sumiu, e ela voltou ao posto no mesmo dia.
        ("marina", as_(DOMINGO, "17:30"), fazer(_cadastrar, 3, 24, ["pulmonar"], inicio(date(2026, 12, 4)), "Rua das Violetas, 5", 37, 201000, as_(SEGUNDA, "10:30"))),
        ("marina segunda", as_(SEGUNDA, "07:41"), fazer(_conversar, 3, sem_febre, "A febre passou hoje cedo. Vou ao posto daqui a pouco.")),
        ("marina exame", as_(SEGUNDA, "09:35"), fazer(_examinar, 3, 38, 192000, as_(TERCA, "14:00"), as_(SEGUNDA, "00:00"))),
        # Dona Lúcia. O cadastro e o primeiro áudio só acontecem aqui se não foram feitos ao vivo.
        ("lucia", as_(DOMINGO, "20:05"), fazer(_cadastrar, 1, 68, ["hipertensao"], inicio(date(2026, 12, 5)), "Rua das Acácias, 120", 38, 165000, as_(SEGUNDA, "09:00"))),
        ("lucia primeiro audio", as_(DOMINGO, "20:10"), fazer(_primeiro_audio, 1, com_febre, "Estou com febre e o corpo todo doendo, mas estou bebendo bastante água.")),
        ("lucia segunda", as_(SEGUNDA, "07:34"), fazer(_conversar, 1, com_febre, "Tive febre a noite toda, mas estou bebendo bastante água.")),
        ("lucia exame", as_(SEGUNDA, "09:15"), fazer(_examinar, 1, 39, 148000, as_(TERCA, "10:00"), as_(SEGUNDA, "00:00"))),
        # João Pedro e Beatriz ainda não abriram o cartão: ficam para quem quiser testar.
        ("joao", as_(SEGUNDA, "14:00"), fazer(_cadastrar, 4, 35, ["acido_peptica"], inicio(date(2026, 12, 6)), "Rua das Hortênsias, 91", 44, 188000, as_(TERCA, "13:30"), novo=True)),
        ("beatriz", as_(SEGUNDA, "17:00"), fazer(_cadastrar, 5, 29, ["gestante"], inicio(date(2026, 12, 6)), "Rua das Camélias, 17", 35, 179000, as_(TERCA, "09:30"), novo=True)),
    ]
    return sorted(lista, key=lambda x: x[1])


def _id(numero: int) -> int | None:
    return banco.um("SELECT paciente_id FROM cartoes WHERE numero = ?", numero)["paciente_id"]


def _profissional(id_: str) -> dict:
    return banco.por_id("profissionais", id_)


def _cadastrar(p: Protocolo, numero, idade, condicoes, inicio, endereco, hematocrito, plaquetas, retorno, novo=False) -> None:
    if _id(numero):
        return
    agora = relogio.agora()
    id_ = banco.inserir(
        "pacientes", nome=PERSONAGENS[numero][0], idade=idade, telefone=telefone(numero), endereco=endereco, grupo="B",
        condicoes=condicoes, inicio_sintomas=inicio, urgencia_id="upa", posto_id="flores", alta_em=agora, retorno=retorno,
        assistente="novo" if novo else "aceitou")
    banco.inserir("exames", paciente_id=id_, quando=agora, unidade_id="upa", hematocrito=hematocrito, plaquetas=plaquetas, anotacao="Na saída da UPA")
    banco.executar("UPDATE cartoes SET paciente_id = ? WHERE numero = ?", id_, numero)
    alertas.registrar("Enf. Paula", alertas.CONSENTIU, id_, p.consentimento)
    alertas.registrar("Enf. Paula", "cadastrou na saída da UPA", id_, "Grupo B, escolhido pelo profissional")


def _primeiro_audio(p: Protocolo, numero: int, achados: Achados, fala: str) -> None:
    if not painel.primeiro_audio(banco.por_id("pacientes", _id(numero)))["falou"]:
        banco.atualizar("pacientes", _id(numero), assistente="aceitou")
        _conversar(p, numero, achados, fala)


def _conversar(p: Protocolo, numero: int, achados: Achados, fala: str) -> None:
    """Conversa pronta, para a tela ter histórico. Não passou pela IA, e a tela diz isso."""
    id_, agora = _id(numero), relogio.agora()
    paciente = banco.por_id("pacientes", id_)
    achados = achados.model_copy(update={"sinais": {i: AchadoDeSinal(situacao="negado", pelo_botao=True, frases=["Nenhum deles"]) for i in p.sinais}})
    sem_febre = achados.febre.valor == "nao"
    banco.atualizar("pacientes", id_, sem_febre_desde=agora if sem_febre else None)
    caso = alertas.caso_de(banco.por_id("pacientes", id_))
    avaliacao = regras.fechar(regras.motivos_do_relato(p, achados, caso, agora), regras.dia_da_doenca(caso, agora))
    contato = banco.inserir("contatos", paciente_id=id_, criado_em=agora, origem="rotina", etapa="fim", perguntados=["lista"], falas=[Fala(resposta=fala, tipo="audio").model_dump()],
                            botoes={"lista": 0}, achados=achados, avaliacao=avaliacao, tentativas=1, ultima_tentativa=agora, ultima_fala=agora, terminado_em=agora)
    final = "febre_passou" if sem_febre else "sem_sinal_novo_b"
    posto = banco.por_id("unidades", paciente["posto_id"])["nome"].removeprefix("UBS ")
    for autor, tipo, frase, texto in [
        ("assistente", "texto", "como_esta", p.frases["como_esta"].preencher(saudacao=agenda.saudacao(agora))),
        ("pessoa", "audio", "", fala),
        ("assistente", "texto", final, p.frases[final].preencher(quando=agenda.falar(paciente["retorno"], agora), posto=posto)),
    ]:
        banco.inserir("mensagens", paciente_id=id_, contato_id=contato, quando=agora, autor=autor, tipo=tipo, frase=frase, texto=texto)
    alertas.somar(id_, [m.model_copy(update={"quando": f"contato {contato}"}) for m in avaliacao.motivos])


def _examinar(p: Protocolo, numero: int, hematocrito: float, plaquetas: int, retorno: datetime, desde: datetime) -> None:
    id_, agora = _id(numero), relogio.agora()
    if banco.um("SELECT id FROM exames WHERE paciente_id = ? AND unidade_id = 'flores' AND quando >= ?", id_, desde):
        return
    banco.inserir("exames", paciente_id=id_, quando=agora, unidade_id="flores", hematocrito=hematocrito, plaquetas=plaquetas, anotacao="Sem sinal de alarme no exame")
    banco.atualizar("pacientes", id_, examinado_em=agora, retorno=retorno)
    alertas.registrar("Enf. Carla", "registrou o retorno à UBS", id_, f"Próximo retorno: {agenda.falar(retorno, agora)}")
    if alerta := alertas.aberto(id_):
        alertas.resolver(alerta, _profissional("carla"), "plano", "Voltou à UBS. Sem sinal de alarme no exame.")


def _faltar(p: Protocolo, numero: int) -> None:
    alerta = alertas.somar(_id(numero), regras.motivos_do_caso(p, alertas.caso_de(banco.por_id("pacientes", _id(numero))), relogio.agora()))
    alertas.assumir(alerta, _profissional("carla"))


def _pedir_visita(p: Protocolo, numero: int, pedido: str) -> None:
    alerta, carla = alertas.aberto(_id(numero)), _profissional("carla")
    alertas.resolver(alerta, carla, "visita", pedido)
    alertas.somar(_id(numero), [regras.motivo_visita_pedida(carla["nome"], pedido).model_copy(update={"quando": f"alerta {alerta['id']}"})])


def _nao_responder(p: Protocolo, numero: int) -> None:
    agora = relogio.agora()
    contato = banco.inserir("contatos", paciente_id=_id(numero), criado_em=agora - timedelta(hours=4), origem="rotina", etapa="fim", perguntados=[], falas=[], botoes={},
                            tentativas=2, ultima_tentativa=agora - timedelta(hours=2), terminado_em=agora)
    alertas.somar(_id(numero), [regras.motivo_silencio(2).model_copy(update={"quando": f"contato {contato}"})])


def _visitar(p: Protocolo, numero: int, encontrou: str, retorno: datetime) -> None:
    jorge = _profissional("jorge")
    alertas.resolver(alertas.aberto(_id(numero)), jorge, "visita_feita", encontrou)
    banco.atualizar("pacientes", _id(numero), retorno=retorno)
    alertas.registrar(jorge["nome"], f"marcou o retorno para {agenda.falar(retorno, relogio.agora())}", _id(numero))
