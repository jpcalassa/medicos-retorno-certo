"""Lê e confere o arquivo do protocolo (protocolos/dengue.yaml).

A equipe de saúde edita aquele arquivo. Aqui o sistema garante que nada essencial
foi apagado e confere as frases e opções de resposta.
"""
import re
import string
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import config

LIMITE_DE_BOTOES = 3
LIMITE_DE_LETRAS_NO_BOTAO = 20

# Chaves que o sistema sabe preencher dentro das frases.
CHAVES = {"saudacao", "resumo", "urgencia", "abre", "quando", "posto", "profissional"}

FRASES_OBRIGATORIAS = {
    "boas_vindas", "como_esta", "aceitou", "recusou", "parou", "conferir", "corrigir",
    "sinal_de_alarme", "na_duvida", "febre_passou", "sem_sinal_novo_a", "sem_sinal_novo_b",
    "pergunta_para_equipe", "falar_com_pessoa", "sem_resposta", "nao_entendi", "audio_falhou",
    "ja_avisei", "chamada_de_video",
    "encaminhar_urgencia", "novo_retorno", "encerrado", "saiu", "ia_fora_do_ar",
}

# Frases que contam com alguém do posto para responder. Fora do horário, vale o texto "fechado" delas, que diz aonde ir.
PRECISAM_DO_POSTO = ("sinal_de_alarme", "na_duvida", "pergunta_para_equipe", "falar_com_pessoa", "ja_avisei", "ia_fora_do_ar")

PRAZOS_OBRIGATORIOS = (
    "minutos_para_assumir_alerta", "minutos_sem_resposta_a_sinal", "horas_para_comecar", "horas_ate_segunda_tentativa",
    "horas_ate_virar_visita", "minutos_de_tolerancia_do_retorno", "dia_limite_sem_reavaliacao", "horas_sem_febre_para_encerrar",
    "aumento_do_hematocrito", "horas_para_chegar_na_urgencia", "maximo_de_perguntas",
)

# Frases com botões fixos: o sistema conta com esta quantidade, nesta ordem.
BOTOES_FIXOS = {"boas_vindas": 3, "conferir": 2, "sem_resposta": 2}

# O assistente nunca pode tranquilizar sozinho nem indicar remédio.
PROIBIDO = re.compile(r"(est[aá]|fica|ficar) tudo bem|n[aã]o [eé] nada|n[aã]o precisa (ir|voltar)|pode tomar|\btome\b", re.I)


@dataclass(frozen=True)
class Botao:
    texto: str
    vale: str


@dataclass(frozen=True)
class Pergunta:
    id: str
    texto: str
    botoes: tuple[Botao, ...] = ()


@dataclass(frozen=True)
class Sinal:
    id: str
    cartao: str
    nome: str
    resumo: str
    resumo_parcial: str
    sem: str
    cor: str                  # amarelo: sinal de alarme; vermelho: sinal de gravidade
    cor_se_parcial: str
    fonte: str
    para_a_ia: str
    palavras: tuple[re.Pattern, ...]
    pergunta: Pergunta


@dataclass(frozen=True)
class Frase:
    texto: str
    botoes: tuple[str, ...] = ()
    fechado: str = ""   # o texto que vale com o posto fechado

    def preencher(self, fechado: bool = False, **valores) -> str:
        return (self.fechado if fechado and self.fechado else self.texto).format(**valores)


@dataclass(frozen=True)
class Grupo:
    id: str
    nome: str
    descricao: str
    retorno: str
    contatos: tuple[str, ...]
    fonte: str
    segue: str          # grupo cujo ritmo é usado ("C" segue o "B")


@dataclass
class Protocolo:
    doenca: str
    versao: str
    revisado_por: str
    fontes: dict
    prazos: dict
    publico: tuple[str, ...]        # grupos que podem ser cadastrados
    consentimento: str              # o texto que a enfermagem lê para a pessoa
    grupos: dict[str, Grupo]
    condicoes: dict
    sinais: dict[str, Sinal]
    febre: dict
    perguntas: dict[str, Pergunta]
    resumos: dict
    frases: dict[str, Frase]
    bruto: dict = field(repr=False, default_factory=dict)

    def titulo_da_fonte(self, fonte: str) -> str:
        return self.fontes.get(fonte, {}).get("titulo", fonte)

    def pergunta(self, id_da_pergunta: str) -> Pergunta:
        """Aceita "febre" (pergunta do dia) ou "sinal.tontura" (pergunta de um sinal)."""
        if id_da_pergunta.startswith("sinal."):
            return self.sinais[id_da_pergunta.removeprefix("sinal.")].pergunta
        return self.perguntas[id_da_pergunta]


def sem_acento(texto: str) -> str:
    """Minúsculas, sem acento e sem espaço repetido. Usado para comparar textos."""
    texto = unicodedata.normalize("NFD", texto.lower())
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", texto).strip()


def _botoes(lista) -> tuple[Botao, ...]:
    return tuple(Botao(b["texto"], b["vale"]) for b in lista or ())


class ProtocoloErrado(Exception):
    """O arquivo tem um problema que a equipe consegue corrigir. A mensagem já vem pronta para mostrar."""


def carregar(caminho: Path | None = None) -> Protocolo:
    caminho = caminho or config.PROTOCOLO
    try:
        protocolo = _montar(yaml.safe_load(caminho.read_text(encoding="utf-8")))
        erros = conferir(protocolo)
    except yaml.YAMLError as e:
        marca = getattr(e, "problem_mark", None)
        linha = marca.line + 1 if marca else "?"
        erros = [f"não deu para ler perto da linha {linha}. Veja, nela e um pouco antes, se falta fechar aspas ou se o começo da linha saiu do lugar"]
    except (KeyError, TypeError, AttributeError, ValueError, re.error) as e:
        erros = [f"uma parte obrigatória foi apagada ou está escrita de outro jeito: {e}"]
    if erros:
        raise ProtocoloErrado(f"O arquivo {caminho.name} precisa de correção:\n- " + "\n- ".join(erros))
    return protocolo


def _montar(bruto: dict) -> Protocolo:
    compilar = lambda lista: tuple(re.compile(p) for p in lista)

    sinais = {}
    for s in bruto["sinais"]:
        sinais[s["id"]] = Sinal(
            id=s["id"], cartao=s["cartao"], nome=s["nome"], resumo=s["resumo"],
            resumo_parcial=s["resumo_parcial"], sem=s["sem"], fonte=s["fonte"],
            cor=s["cor"], cor_se_parcial=s.get("cor_se_parcial", "verde"),
            para_a_ia=" ".join(s["para_a_ia"].split()), palavras=compilar(s["palavras"]),
            pergunta=Pergunta(f"sinal.{s['id']}", s["pergunta"], _botoes(s["botoes"])),
        )

    febre = dict(bruto["febre"])
    febre["para_a_ia"] = " ".join(febre["para_a_ia"].split())
    febre["palavras_sim"] = compilar(febre["palavras_sim"])
    febre["palavras_nao"] = compilar(febre["palavras_nao"])

    return Protocolo(
        doenca=bruto["doenca"], versao=str(bruto["versao"]), revisado_por=bruto.get("revisado_por") or "",
        fontes=bruto["fontes"], prazos=bruto["prazos"], publico=tuple(bruto["publico"]), consentimento=" ".join(bruto["consentimento"].split()),
        grupos={
            k: Grupo(k, g["nome"], g["descricao"], g["retorno"], tuple(g["contatos"]), g["fonte"], g.get("segue", k))
            for k, g in bruto["grupos"].items()
        },
        condicoes=bruto["condicoes_de_risco"], sinais=sinais, febre=febre,
        perguntas={k: Pergunta(k, p["texto"], _botoes(p["botoes"])) for k, p in bruto["perguntas"].items()},
        resumos=bruto["resumos"],
        frases={
            k: Frase(f["texto"], tuple(f.get("botoes", ())), f.get("fechado", ""))
            for k, f in bruto["frases"].items()
        },
        bruto=bruto,
    )


def conferir(p: Protocolo) -> list[str]:
    """Devolve a lista de problemas do arquivo. Vazia quer dizer que está certo."""
    erros = []

    if faltam := FRASES_OBRIGATORIAS - p.frases.keys():
        erros.append(f"faltam frases: {', '.join(sorted(faltam))}")

    for nome in PRAZOS_OBRIGATORIOS:
        if type(p.prazos.get(nome)) not in (int, float) or p.prazos[nome] < 0:
            erros.append(f"prazo {nome}: precisa ser um número")

    if not p.publico or set(p.publico) - p.grupos.keys():
        erros.append("publico: escreva os grupos que podem ser cadastrados, como [B]")
    if not p.consentimento:
        erros.append("consentimento: escreva o texto que a enfermagem lê para a pessoa")

    for nome, quantos in BOTOES_FIXOS.items():
        if nome in p.frases and len(p.frases[nome].botoes) != quantos:
            erros.append(f"frase {nome}: precisa ter {quantos} botões, na mesma ordem")

    for nome in PRECISAM_DO_POSTO:
        if nome in p.frases and "{urgencia}" not in p.frases[nome].fechado:
            erros.append(f'frase {nome}: precisa do texto "fechado", com {{urgencia}}, para quando o posto não está aberto')

    for nome, frase in p.frases.items():
        usadas = {c for _, c, _, _ in string.Formatter().parse(f"{frase.texto} {frase.fechado}") if c}
        if estranhas := usadas - CHAVES:
            erros.append(f"frase {nome}: o sistema não sabe preencher {sorted(estranhas)}")

    textos = [(f"frase {n}", f"{f.texto} {f.fechado}", [b for b in f.botoes]) for n, f in p.frases.items()]
    perguntas = [s.pergunta for s in p.sinais.values()] + list(p.perguntas.values())
    textos += [(f"pergunta {q.id}", q.texto, [b.texto for b in q.botoes]) for q in perguntas]
    for onde, texto, botoes in textos:
        if PROIBIDO.search(texto):
            erros.append(f"{onde}: o assistente não pode tranquilizar nem indicar remédio")
        if len(botoes) > LIMITE_DE_BOTOES:
            erros.append(f"{onde}: no máximo {LIMITE_DE_BOTOES} botões")
        erros += [f"{onde}: o botão “{b}” passa de {LIMITE_DE_LETRAS_NO_BOTAO} letras"
                  for b in botoes if len(b) > LIMITE_DE_LETRAS_NO_BOTAO]

    for s in p.sinais.values():
        if s.cor not in ("amarelo", "vermelho"):
            erros.append(f"sinal {s.id}: cor deve ser amarelo (sinal de alarme) ou vermelho (sinal de gravidade)")
        if s.cor_se_parcial not in ("azul", "verde"):
            erros.append(f"sinal {s.id}: cor_se_parcial deve ser azul ou verde")
        for b in s.pergunta.botoes:
            if b.vale not in ("presente", "falta_saber", "parcial", "negado"):
                erros.append(f"sinal {s.id}: o botão “{b.texto}” vale “{b.vale}”, que não existe")
    for g in p.grupos.values():
        if g.segue not in p.grupos:
            erros.append(f"grupo {g.id}: segue um grupo que não existe")
        if not g.contatos or not all(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(h)) for h in g.contatos):
            erros.append(f'grupo {g.id}: escreva os horários de contato entre aspas, como "08:00"')
    return erros
