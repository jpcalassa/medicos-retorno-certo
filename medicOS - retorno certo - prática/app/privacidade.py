"""Tira do texto o que identifica a pessoa, antes de mandar para a IA."""
import re

from .protocolo import sem_acento

_PADROES = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email]"),
    (re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"), "[documento]"),                     # CPF
    (re.compile(r"\b\d{3}[ .]?\d{4}[ .]?\d{4}[ .]?\d{4}\b"), "[documento]"),              # cartão do SUS
    (re.compile(r"(\+?55[ -]?)?\(?\b\d{2}\)?[ -]?9?[ -]?\d{4}[ -]?\d{4}\b"), "[telefone]"),
    (re.compile(r"\b9?\d{4}-\d{4}\b"), "[telefone]"),
    (re.compile(r"\b\d{5}-\d{3}\b"), "[endereço]"),                                       # CEP
    (re.compile(r"\b(rua|avenida|av\.|alameda|travessa|quadra|qd\.?|lote|lt\.?)\s+[\wÀ-ÿ.]+(\s+[\wÀ-ÿ.]+){0,3}?(?=[,.;]|\s+(n[º°o.]|\d)|$)(,?\s*(n[º°o.]*\s*)?\d+)?", re.I), "[endereço]"),
]

# Sobrenomes e nomes que também são palavras comuns só saem com inicial maiúscula.
_PEQUENAS = {"dos", "das", "del", "von", "seu", "dona"}


def tirar_identificacao(texto: str, nomes: list[str] = ()) -> str:
    for padrao, troca in _PADROES:
        texto = padrao.sub(troca, texto)

    partes = {p for nome in nomes for p in re.findall(r"[\wÀ-ÿ]+", nome) if len(p) >= 3 and p.lower() not in _PEQUENAS}
    alvos = {sem_acento(p) for p in partes}
    if not alvos:
        return texto
    return re.sub(r"[\wÀ-ÿ]+", lambda m: "[nome]" if sem_acento(m.group()) in alvos else m.group(), texto)
