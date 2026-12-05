"""Os dados que circulam entre a leitura, as regras e a conversa."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

# Da menos à mais preocupante. "duvida" só aparece depois de juntar as leituras:
# uma delas viu o sinal, e a outra não.
Situacao = Literal["nao_falou", "negado", "parcial", "falta_saber", "duvida", "presente"]

# Classificação de risco do Ministério da Saúde (manual clínico de 2024 e manual de enfermagem de 2026,
# Quadro 2), da menos à mais urgente: azul, conforme horário de chegada; verde, prioridade não urgente;
# amarelo, urgência; vermelho, emergência.
Cor = Literal["azul", "verde", "amarelo", "vermelho"]
PESO = {"azul": 0, "verde": 1, "amarelo": 2, "vermelho": 3}
URGENTES = ("amarelo", "vermelho")       # a equipe fala com a pessoa agora


class AchadoDeSinal(BaseModel):
    situacao: Situacao = "nao_falou"
    frases: list[str] = []                 # trechos exatos da fala da pessoa
    leituras: dict[str, str] = {}          # o que cada leitor achou
    pelo_botao: bool = False


class Campo(BaseModel):
    valor: str = "nao_falou"
    frase: str = ""


class Achados(BaseModel):
    """O que se entendeu de um contato. É a ficha que as regras leem."""
    sinais: dict[str, AchadoDeSinal] = {}
    febre: Campo = Campo()                 # sim, nao, nao_sabe, nao_falou
    remedio_febre: Campo = Campo()         # sim, nao, nao_sabe, nao_falou
    liquidos: Campo = Campo()              # bem, pouco, nao_consegue, nao_falou
    disposicao: Campo = Campo()            # melhor, igual, pior, nao_falou
    vai_ao_retorno: Campo = Campo()        # sim, nao, nao_falou
    pergunta_para_equipe: str = ""         # trecho em que a pessoa pergunta de remédio, exame ou diagnóstico
    quer_falar_com_pessoa: bool = False
    apareceu_sem_dizer_qual: bool = False  # tocou em "Apareceu", e não deu para entender qual sinal
    leituras_que_falharam: list[str] = []  # "ia_1", "ia_2"
    ia_desligada: bool = False

    def sinal(self, id_do_sinal: str) -> AchadoDeSinal:
        return self.sinais.get(id_do_sinal, AchadoDeSinal())

    def com_situacao(self, *situacoes: str) -> list[str]:
        return [i for i, a in self.sinais.items() if a.situacao in situacoes]


class Exame(BaseModel):
    quando: datetime
    hematocrito: float | None = None
    plaquetas: int | None = None


class Caso(BaseModel):
    """O que as regras precisam saber da pessoa, além do relato de hoje."""
    grupo: str
    inicio_sintomas: date
    retorno: datetime | None = None             # retorno marcado e ainda não cumprido
    examinado_em: datetime | None = None        # última vez em que voltou a uma unidade depois da alta
    sem_febre_desde: datetime | None = None
    exames: list[Exame] = []


class Motivo(BaseModel):
    regra: str
    quando: str = ""                       # qual contato, retorno ou exame disparou a regra
    cor: Cor
    texto: str
    frases: list[str] = []
    fonte: str = ""
    sem: str = ""                          # completa "Sem ..., seria verde"
    duvida: str = ""                       # por que a regra subiu a cor mesmo sem certeza

    @property
    def chave(self) -> str:
        """Identifica a ocorrência. Um alerta já resolvido não reabre pela mesma ocorrência."""
        return f"{self.regra}@{self.quando}"


class Avaliacao(BaseModel):
    cor: Cor = "azul"
    motivos: list[Motivo] = []
    o_que_mudaria: str = ""
    dia_da_doenca: int = 1


class Fala(BaseModel):
    """Uma resposta da pessoa, com a pergunta que veio antes."""
    pergunta: str = ""
    resposta: str
    tipo: Literal["texto", "audio", "botao"] = "texto"


class LeituraFeita(BaseModel):
    """Registro de uma leitura, para o quadro "Como a IA leu", na ficha."""
    leitor: str                            # ia_1, ia_2, palavras
    modelo: str = ""
    entrada: str = ""                      # texto exato enviado, já sem dados pessoais
    saida: dict = Field(default_factory=dict)
    segundos: float = 0
    tokens_entrada: int = 0
    tokens_saida: int = 0
    erro: str = ""
