"""A conversa do assistente. Pela página do cartão.

A IA só lê o que a pessoa disse (pasta leitura). O caminho da conversa é código, e o
assistente só fala frases que estão no arquivo do protocolo.
"""
import asyncio
from collections import defaultdict
from datetime import timedelta

from . import agenda, alertas, banco, regras, relogio, push
from .leitura.ia import LeitorDeRelatos
from .leitura import palavras
from .leitura.relato import ler_conversa
from .modelos import Achados, Fala, Motivo
from .protocolo import Protocolo, sem_acento

# O que a pessoa pode escrever no lugar de tocar em um botão.
PARAR = {"parar", "pare", "sair", "cancelar", "stop"}
SIM = {"sim", "pode", "pode sim", "claro", "ok", "aceito", "quero", "quero sim", "autorizo", "pode perguntar", "beleza", "ta bom"}
NAO = {"nao", "nao quero", "nao obrigado", "nao obrigada", "agora nao", "nao aceito"}
CERTO = {"sim", "certo", "ta certo", "esta certo", "isso", "isso mesmo", "correto", "ok", "e isso"}

# Botões das frases fixas. Os das perguntas vêm do protocolo.
BOTOES_FIXOS = {"boas_vindas": "consentimento", "conferir": "conferir", "sem_resposta": "ligar"}
PODE, NAO_QUERO, PESSOA = 0, 1, 2
ESTA_CERTO, CORRIGIR = 0, 1
QUERO_LIGACAO, RESPONDO_AQUI = 0, 1

# Por quanto tempo uma mensagem nova ainda faz parte da conversa que terminou.
JANELA_DA_CONVERSA = timedelta(hours=2)


def proximo_passo(p: Protocolo, achados: Achados, perguntados: list[str]) -> str:
    """Devolve "alarme", "na_duvida", "conferir" ou o nome da próxima pergunta."""
    if achados.com_situacao("presente"):
        return "alarme"

    pode_perguntar = len(perguntados) < p.prazos["maximo_de_perguntas"]
    if pode_perguntar:
        for id_do_sinal in p.sinais:                                    # na ordem do cartão
            if achados.sinal(id_do_sinal).situacao in ("duvida", "falta_saber") and f"sinal.{id_do_sinal}" not in perguntados:
                return f"sinal.{id_do_sinal}"

    if achados.com_situacao("duvida") or achados.liquidos.valor == "nao_consegue":
        return "na_duvida"
    if achados.apareceu_sem_dizer_qual:
        return "na_duvida" if "qual_sinal" in perguntados else "qual_sinal"

    if pode_perguntar:
        falta = {
            "febre": achados.febre.valor == "nao_falou",
            "remedio_febre": achados.febre.valor == "nao" and achados.remedio_febre.valor == "nao_falou",
            "lista": any(achados.sinal(i).situacao == "nao_falou" for i in p.sinais),
            "liquidos": achados.liquidos.valor == "nao_falou",
        }
        for pergunta, precisa in falta.items():
            if precisa and pergunta not in perguntados:
                return pergunta
    return "conferir"


def resumo_para_conferir(p: Protocolo, achados: Achados) -> str:
    """Completa "Entendi assim: ...". Só junta pedaços escritos no protocolo."""
    partes = [p.resumos["febre"].get(achados.febre.valor)]
    for s in p.sinais.values():
        situacao = achados.sinal(s.id).situacao
        if situacao == "presente":
            partes.append(s.resumo)
        elif situacao == "parcial":
            partes.append(s.resumo_parcial)
        elif situacao in ("duvida", "falta_saber"):
            partes.append(p.resumos["duvida"].format(sinal=s.nome.lower()))
    if all(achados.sinal(i).situacao == "negado" for i in p.sinais):
        partes.append(p.resumos["nenhum_sinal"])
    for campo in ("liquidos", "disposicao", "vai_ao_retorno"):
        partes.append(p.resumos[campo].get(getattr(achados, campo).valor))
    return "; ".join(dict.fromkeys(x for x in partes if x)) or p.resumos["nada"]


class Assistente:
    def __init__(self, p: Protocolo, leitor: LeitorDeRelatos):
        self.p, self.leitor = p, leitor
        self.travas: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)     # uma mensagem por vez, por pessoa
        self.lendo: set[int] = set()                                         # para mostrar "escrevendo..."

    # ------------------------------------------------------------ entradas

    async def cumprimentar(self, paciente_id: int) -> None:
        """A pessoa abriu a página do cartão.

        Na página, nunca repete o que já foi conversado: quem achar o cartão na rua não pode ler nada.
        """
        async with self.travas[paciente_id]:
            paciente = self._paciente(paciente_id)
            if paciente["situacao"] == "encerrado":
                return await self.dizer(paciente, "encerrado")
            if paciente["assistente"] != "aceitou":
                return await self.dizer(paciente, "boas_vindas")
            contato = self._contato(paciente)
            if not contato or contato["terminado_em"] or contato["falas"]:
                contato = self._novo_contato(paciente, "paciente")
            await self._perguntar_como_esta(paciente, contato)

    async def receber(self, paciente_id: int, tipo: str, texto: str = "", botao: str = "") -> None:
        """tipo: texto, audio (já transcrito) ou botao."""
        async with self.travas[paciente_id]:
            paciente = self._paciente(paciente_id)
            if paciente["situacao"] == "saiu":                               # retirou o consentimento: nada mais é guardado
                return
            contato = self._contato(paciente)
            pergunta_feita = self._ultima_fala_do_assistente(contato)
            escolha, texto = self._entender_botao(paciente, contato, botao, texto)
            banco.inserir("mensagens", paciente_id=paciente_id, contato_id=contato and contato["id"], quando=relogio.agora(), autor="pessoa",
                          canal="pagina", sessao=paciente["sessao"], tipo=tipo, texto=texto)

            if sem_acento(texto) in PARAR:
                return await self._parar(paciente, contato, recusou=False)
            if paciente["situacao"] == "encerrado":
                return await self.dizer(paciente, "encerrado")
            if paciente["situacao"] == "na_urgencia":
                self._avisar_se_ainda_nao_chegou(paciente, texto)
                return await self.dizer(paciente, "ja_avisei")
            if paciente["assistente"] != "aceitou":
                return await self._pedir_permissao(paciente, escolha, tipo, texto)
            if tipo == "botao" and escolha is None:                          # tocou em um botão de outro dia
                return await self._perguntar_como_esta(paciente, contato or self._novo_contato(paciente, "paciente"))

            if not contato or (contato["terminado_em"] and not contato["falas"]):     # respondeu tarde: começa de novo
                contato = self._novo_contato(paciente, "paciente")
            contato["ultima_fala"] = relogio.agora()

            match escolha:
                case ("ligar", n):
                    if n == QUERO_LIGACAO:
                        return await self._quer_pessoa(paciente, contato)
                    return await self._perguntar_como_esta(paciente, contato)
                case ("conferir", n):
                    if n == ESTA_CERTO:
                        return await self._despedir(paciente, contato)
                    contato |= {"etapa": "corrigir", "botoes": {}, "correcoes": contato["correcoes"] + 1}
                    self._guardar(contato)
                    return await self.dizer(paciente, "corrigir", contato)
                case (pergunta, n):
                    contato["botoes"][pergunta] = n
                    contato["falas"].append(Fala(pergunta=pergunta_feita, resposta=texto, tipo="botao").model_dump())
                case None:
                    if tipo != "audio" and contato["etapa"] == "relato" and not any(c.isalpha() for c in texto):
                        return await self.dizer(paciente, "nao_entendi", contato)     # só emoji ou pontuação
                    contato["falas"].append(Fala(pergunta=pergunta_feita, resposta=texto, tipo=tipo).model_dump())
            await self._ler_e_responder(paciente, contato)

    async def avisar_que_nao_entendeu(self, paciente_id: int, frase: str) -> None:
        """Áudio que não deu para ouvir, figurinha, foto: pede para falar de outro jeito."""
        paciente = self._paciente(paciente_id)
        if paciente["assistente"] != "aceitou":
            frase = "boas_vindas"
        await self.dizer(paciente, frase, self._contato(paciente))

    async def falhou(self, paciente_id: int) -> None:
        """Erro inesperado no sistema: a mensagem da pessoa já está guardada, e a equipe é avisada."""
        paciente = banco.por_id("pacientes", paciente_id)
        self._alertar(paciente, [regras.motivo_erro_do_sistema()], f"{relogio.agora():%Y-%m-%d}")
        await self.dizer(paciente, "ia_fora_do_ar")

    # ------------------------------------------------------------ permissão

    async def _pedir_permissao(self, paciente: dict, escolha, tipo: str, texto: str) -> None:
        """Antes do "Pode", nada do que a pessoa escreve vai para a IA nem para a transcrição."""
        resposta = escolha[1] if escolha and escolha[0] == "consentimento" else None
        if resposta == PODE:
            banco.atualizar("pacientes", paciente["id"], assistente="aceitou")
            alertas.registrar("paciente", "autorizou o assistente", paciente["id"])
            return await self.dizer(paciente, "aceitou", self._novo_contato(paciente, "paciente"))
        if resposta == NAO_QUERO:
            return await self._parar(paciente, None, recusou=True)
        if resposta == PESSOA:
            self._alertar(paciente, [Motivo(regra="quer_pessoa", cor="verde", texto="Pediu para falar com uma pessoa", fonte=regras.EQUIPE)], "permissão")
            return await self.dizer(paciente, "falar_com_pessoa")

        lista = palavras.ler(self.p, [Fala(resposta=texto)]) if tipo == "texto" else {"sinais": {}}
        if achou := [i for i, s in lista["sinais"].items() if s["achou"]]:
            self._alertar(paciente, [regras.motivo_antes_de_autorizar(self.p, achou, [texto])], "permissão")
            return await self.dizer(paciente, "na_duvida")
        await self.dizer(paciente, "boas_vindas")

    async def _parar(self, paciente: dict, contato: dict | None, recusou: bool) -> None:
        banco.atualizar("pacientes", paciente["id"], assistente="recusou" if recusou else "parou")
        alertas.registrar("paciente", "não quis o assistente" if recusou else "pediu para parar o assistente", paciente["id"])
        self._alertar(paciente, [regras.motivo_sem_assistente(recusou)], f"{relogio.agora():%Y-%m-%d}")
        if contato and not contato["terminado_em"]:
            self._terminar(paciente, contato)
        await self.dizer(paciente, "recusou" if recusou else "parou")

    # ------------------------------------------------------------ leitura e resposta

    async def _ler_e_responder(self, paciente: dict, contato: dict) -> None:
        falas = [Fala(**f) for f in contato["falas"]]
        self.lendo.add(paciente["id"])
        try:
            achados, feitas = await ler_conversa(self.p, self.leitor, falas, contato["botoes"], [paciente["nome"]])
        finally:
            self.lendo.discard(paciente["id"])

        agora = relogio.agora()
        rodada = len(falas)
        for f in feitas:
            banco.inserir("leituras", contato_id=contato["id"], quando=agora, rodada=rodada, **f.model_dump())
        self._anotar_febre(paciente, achados)
        contato["achados"] = achados.model_dump(mode="json")
        self.avaliar(paciente, contato, terminou=False)
        self._guardar(contato)
        await self._continuar(paciente, contato, achados)

    def avaliar(self, paciente: dict, contato: dict, terminou: bool, extras: list[Motivo] = ()) -> None:
        """Aplica as regras ao relato e ao caso, guarda o resultado e atualiza o alerta."""
        agora, caso = relogio.agora(), alertas.caso_de(paciente)
        achados = Achados(**(contato["achados"] or {}))
        motivos = regras.motivos_do_relato(self.p, achados, caso, agora, None if terminou else set(contato["perguntados"])) + list(extras)
        if contato["correcoes"] >= 2:
            motivos.append(regras.motivo_corrigiu(contato["correcoes"]))
        for m in motivos:
            m.quando = m.quando or f"contato {contato['id']}"
        motivos += regras.motivos_do_caso(self.p, caso, agora)
        avaliacao = regras.fechar(motivos, regras.dia_da_doenca(caso, agora))
        contato["avaliacao"] = avaliacao.model_dump(mode="json")
        self._guardar(contato)
        alertas.somar(paciente["id"], avaliacao.motivos)

    async def _continuar(self, paciente: dict, contato: dict, achados: Achados) -> None:
        passo = proximo_passo(self.p, achados, contato["perguntados"])
        ja_tinha_terminado = contato["etapa"] in ("alarme", "fim")

        if passo == "alarme" and contato["etapa"] != "alarme":
            self._terminar(paciente, contato, "alarme")
            return await self.dizer(paciente, "sinal_de_alarme", contato)
        antes = self._aviso_de_pergunta(paciente, contato, achados)
        if passo.startswith("sinal.") or (passo == "qual_sinal" and not ja_tinha_terminado):
            return await self._perguntar(paciente, contato, passo, antes)
        if ja_tinha_terminado:
            return await self.dizer(paciente, "ja_avisei", contato, antes=antes)
        if passo == "na_duvida":
            self._terminar(paciente, contato)
            return await self.dizer(paciente, "na_duvida", contato)
        if achados.quer_falar_com_pessoa:
            return await self._quer_pessoa(paciente, contato)
        if passo != "conferir":
            return await self._perguntar(paciente, contato, passo, antes)
        if contato["correcoes"] >= 2:                                        # não insiste no resumo: a equipe lê a conversa
            return await self._despedir(paciente, contato, antes)
        if len(achados.leituras_que_falharam) == 2:                          # sem IA, não finge que entendeu
            self._terminar(paciente, contato)
            return await self.dizer(paciente, "ia_fora_do_ar", contato)
        contato["etapa"] = "conferir"
        self._guardar(contato)
        await self.dizer(paciente, "conferir", contato, antes=antes, resumo=resumo_para_conferir(self.p, achados))

    async def _perguntar(self, paciente: dict, contato: dict, id_da_pergunta: str, antes: str = "") -> None:
        pergunta = self.p.pergunta(id_da_pergunta)
        if id_da_pergunta not in contato["perguntados"]:
            contato["perguntados"].append(id_da_pergunta)
        contato |= {"etapa": "pergunta", "pergunta": id_da_pergunta, "terminado_em": None}
        self._guardar(contato)
        opcoes = [{"id": f"{contato['id']}|{id_da_pergunta}|{n}", "texto": b.texto} for n, b in enumerate(pergunta.botoes)]
        await self._enviar(paciente, contato, f"pergunta.{id_da_pergunta}", antes + pergunta.texto, opcoes)

    async def _quer_pessoa(self, paciente: dict, contato: dict) -> None:
        self._alertar(paciente, [Motivo(regra="quer_pessoa", cor="verde", texto="Pediu para falar com uma pessoa", fonte=regras.EQUIPE)],
                      f"contato {contato['id']}")
        self._terminar(paciente, contato)
        await self.dizer(paciente, "falar_com_pessoa", contato)

    async def _perguntar_como_esta(self, paciente: dict, contato: dict) -> None:
        contato["etapa"] = "relato"
        self._guardar(contato)
        await self.dizer(paciente, "como_esta", contato, saudacao=agenda.saudacao(relogio.agora()))

    async def _despedir(self, paciente: dict, contato: dict, antes: str = "") -> None:
        """Fecha a conversa do dia com a data do próximo retorno."""
        agora, achados = relogio.agora(), Achados(**(contato["achados"] or {}))
        caso = alertas.caso_de(paciente)
        febre_passou = any(m.regra == "febre_acabou" for m in regras.motivos_do_relato(self.p, achados, caso, agora))

        retorno = paciente["retorno"]
        perdeu_o_retorno = not retorno or retorno < agora
        if perdeu_o_retorno or (febre_passou and retorno.date() != agora.date()):      # em qualquer grupo: o quanto antes
            retorno = agenda.proximo_horario(paciente["posto_id"], agora + timedelta(hours=1), paciente["id"])
        if retorno != paciente["retorno"]:
            banco.atualizar("pacientes", paciente["id"], retorno=retorno)
            alertas.registrar("sistema", f"marcou o retorno para {agenda.falar(retorno, agora)}", paciente["id"])

        self._terminar(banco.por_id("pacientes", paciente["id"]), contato)
        frase = "febre_passou" if febre_passou else "sem_sinal_novo_a" if regras.ritmo(self.p, paciente["grupo"]) == "A" else "sem_sinal_novo_b"
        await self.dizer(paciente, frase, contato, antes=antes, quando=agenda.falar(retorno, agora), posto=self.posto(paciente))

    def _anotar_febre(self, paciente: dict, achados: Achados) -> None:
        if achados.febre.valor == "nao" and not paciente["sem_febre_desde"]:
            paciente["sem_febre_desde"] = relogio.agora()
        elif achados.febre.valor == "sim":
            paciente["sem_febre_desde"] = None
        banco.atualizar("pacientes", paciente["id"], sem_febre_desde=paciente["sem_febre_desde"])

    def _aviso_de_pergunta(self, paciente: dict, contato: dict, achados: Achados) -> str:
        """Se a pessoa perguntou de remédio ou diagnóstico, avisa uma vez que a equipe responde."""
        if not achados.pergunta_para_equipe or contato["avisou"]:
            return ""
        contato["avisou"] = 1
        self._guardar(contato)
        return self._texto(paciente, "pergunta_para_equipe") + "\n\n"

    # ------------------------------------------------------------ rotina (chamada pelo relógio, em rotina.py)

    async def chamar(self, paciente_id: int) -> None:
        async with self.travas[paciente_id]:
            paciente = banco.por_id("pacientes", paciente_id)
            contato = self._novo_contato(paciente, "rotina")
            contato |= {"tentativas": 1, "ultima_tentativa": relogio.agora(), "etapa": "relato"}
            self._guardar(contato)
            await self.dizer(paciente, "como_esta", contato, saudacao=agenda.saudacao(relogio.agora()))

    async def insistir(self, contato_id: int) -> None:
        contato = banco.por_id("contatos", contato_id)
        async with self.travas[contato["paciente_id"]]:
            contato = banco.por_id("contatos", contato_id)
            if contato["ultima_fala"] or contato["terminado_em"]:
                return
            contato |= {"tentativas": contato["tentativas"] + 1, "ultima_tentativa": relogio.agora()}
            self._guardar(contato)
            await self.dizer(banco.por_id("pacientes", contato["paciente_id"]), "sem_resposta", contato)

    def desistir(self, contato_id: int) -> None:
        """Ninguém respondeu: o próximo passo é a visita do agente comunitário."""
        contato = banco.por_id("contatos", contato_id)
        paciente = banco.por_id("pacientes", contato["paciente_id"])
        self._terminar(paciente, contato, extras=[regras.motivo_silencio(contato["tentativas"])])

    def parou_de_responder(self, contato_id: int) -> None:
        """Parou no meio. Se a pergunta era sobre um sinal, o alerta sobe. Senão, vale o que já foi dito."""
        contato = banco.por_id("contatos", contato_id)
        paciente = banco.por_id("pacientes", contato["paciente_id"])
        achados = Achados(**(contato["achados"] or {}))
        sinais = achados.com_situacao("duvida", "falta_saber") if contato["pergunta"].startswith("sinal.") else []
        self._terminar(paciente, contato, extras=[regras.motivo_parou_de_responder(self.p, sinais, achados)] if sinais else [])

    # ------------------------------------------------------------ falar

    async def dizer(self, paciente: dict, nome: str, contato: dict | None = None, antes: str = "", link: str = "", **valores) -> None:
        """Manda uma frase aprovada. Não existe outro jeito de o assistente falar."""
        frase = self.p.frases[nome]
        opcoes = [{"id": f"{contato['id'] if contato else 0}|{BOTOES_FIXOS[nome]}|{n}", "texto": t} for n, t in enumerate(frase.botoes)]
        await self._enviar(paciente, contato, nome, antes + self._texto(paciente, nome, **valores), opcoes, link)

    def _texto(self, paciente: dict, nome: str, **valores) -> str:
        """Fora do horário do posto, vale o outro texto da frase, que manda procurar a UPA."""
        agora, u = relogio.agora(), banco.por_id("unidades", paciente["urgencia_id"])
        return self.p.frases[nome].preencher(fechado=not agenda.aberto(agora), urgencia=f"{u['nome']}, {u['endereco']}",
                                             abre=agenda.falar(agenda.abertura(agora), agora), **valores)

    async def _enviar(self, paciente: dict, contato: dict | None, nome: str, texto: str, opcoes: list[dict], link: str = "") -> None:
        mensagem = {"paciente_id": paciente["id"], "contato_id": contato and contato["id"], "quando": relogio.agora(), "autor": "assistente", "canal": "pagina",
                    "sessao": paciente["sessao"], "tipo": "texto", "frase": nome, "texto": texto, "opcoes": opcoes, "link": link}
        banco.inserir("mensagens", **mensagem)
        asyncio.create_task(push.avisar(paciente["id"], nome))

    # ------------------------------------------------------------ apoio

    def _paciente(self, paciente_id: int) -> dict:
        banco.atualizar("pacientes", paciente_id, canal="pagina")
        return banco.por_id("pacientes", paciente_id)

    def _contato(self, paciente: dict) -> dict | None:
        """A conversa em andamento, ou a que terminou há pouco."""
        contato = banco.um("SELECT * FROM contatos WHERE paciente_id = ? ORDER BY id DESC", paciente["id"])
        if contato and contato["terminado_em"] and relogio.agora() - contato["terminado_em"] > JANELA_DA_CONVERSA:
            return None
        return contato

    def _novo_contato(self, paciente: dict, origem: str) -> dict:
        for aberto in banco.todos("SELECT * FROM contatos WHERE paciente_id = ? AND terminado_em IS NULL", paciente["id"]):
            self._terminar(paciente, aberto)
        return banco.por_id("contatos", banco.inserir(
            "contatos", paciente_id=paciente["id"], criado_em=relogio.agora(), origem=origem, etapa="relato", perguntados=[], falas=[], botoes={}))

    def _guardar(self, contato: dict) -> None:
        banco.atualizar("contatos", contato["id"], **{k: v for k, v in contato.items() if k not in ("id", "paciente_id", "criado_em", "origem")})

    def _terminar(self, paciente: dict, contato: dict, etapa: str = "fim", extras: list[Motivo] = ()) -> None:
        """Fecha a conversa. As dúvidas que sobraram passam a contar para a cor."""
        contato |= {"etapa": etapa, "pergunta": "", "terminado_em": relogio.agora()}
        if contato["falas"] or extras:
            self.avaliar(paciente, contato, terminou=True, extras=extras)
        self._guardar(contato)

    def _ultima_fala_do_assistente(self, contato: dict | None) -> str:
        ultima = contato and banco.um("SELECT texto FROM mensagens WHERE contato_id = ? AND autor = 'assistente' ORDER BY id DESC", contato["id"])
        return ultima["texto"] if ultima else ""

    def _entender_botao(self, paciente: dict, contato: dict | None, botao: str, texto: str) -> tuple[tuple[str, int] | None, str]:
        """Devolve (pergunta, número do botão) e o texto do botão. Também aceita a resposta escrita por extenso."""
        if botao:
            dono, pergunta, numero = botao.split("|")
            nome = next((f for f, q in BOTOES_FIXOS.items() if q == pergunta), None)
            textos = self.p.frases[nome].botoes if nome else [b.texto for b in self.p.pergunta(pergunta).botoes]
            vale = pergunta == "consentimento" or (contato and int(dono) == contato["id"])
            return ((pergunta, int(numero)) if vale else None), textos[int(numero)]

        escrito = sem_acento(texto).strip(" .!")
        if paciente["assistente"] != "aceitou":
            return ("consentimento", PODE) if escrito in SIM else ("consentimento", NAO_QUERO) if escrito in NAO else None, texto
        if contato and contato["etapa"] == "conferir" and escrito in CERTO:
            return ("conferir", ESTA_CERTO), texto
        if contato and contato["etapa"] == "pergunta":
            for n, b in enumerate(self.p.pergunta(contato["pergunta"]).botoes):
                if escrito == sem_acento(b.texto):
                    return (contato["pergunta"], n), b.texto
        return None, texto

    def _avisar_se_ainda_nao_chegou(self, paciente: dict, texto: str) -> None:
        """Quem foi encaminhada e escreve antes de chegar pode estar sem conseguir ir."""
        if e := banco.um("SELECT id FROM encaminhamentos WHERE paciente_id = ? AND chegou_em IS NULL ORDER BY id DESC", paciente["id"]):
            self._alertar(paciente, [regras.motivo_escreveu_a_caminho(texto, alertas.cor_do_encaminhamento(paciente["id"]))], f"encaminhamento {e['id']}")

    def _alertar(self, paciente: dict, motivos: list[Motivo], quando: str) -> None:
        for m in motivos:
            m.quando = quando
        alertas.somar(paciente["id"], motivos)

    def posto(self, paciente: dict) -> str:
        return banco.por_id("unidades", paciente["posto_id"])["nome"].removeprefix("UBS ")
