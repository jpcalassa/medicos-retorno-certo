"""Os cartões: um código em cada um, e nenhum dado da pessoa no papel."""
import io
import re

import segno

from . import banco, config

# Sem I, L, O, 0 e 1, que se confundem na leitura. São 8 letras: 850 bilhões de combinações.
LETRAS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODIGO = re.compile(rf"\b([{LETRAS}]{{4}})[- ]?([{LETRAS}]{{4}})\b")


def codigo_do_cartao(numero: int) -> str:
    """O código sai da chave secreta, então um cartão impresso continua valendo mesmo se o banco for apagado."""
    valor, codigo = config.derivar(f"cartão {numero}"), ""
    for _ in range(8):
        valor, resto = divmod(valor, len(LETRAS))
        codigo += LETRAS[resto]
    return codigo


def criar(quantos: int) -> None:
    for numero in range(1, quantos + 1):
        banco.executar("INSERT OR IGNORE INTO cartoes (codigo, numero) VALUES (?, ?)", codigo_do_cartao(numero), numero)


def procurar(texto: str) -> dict | None:
    """Acha o cartão pelo código, com ou sem traço, sozinho ou no meio de uma mensagem."""
    for partes in CODIGO.findall(texto.upper()):
        if cartao := banco.um("SELECT * FROM cartoes WHERE codigo = ?", "".join(partes)):
            return cartao
    return None


def bonito(codigo: str) -> str:
    return f"{codigo[:4]}-{codigo[4:]}"


def endereco(codigo: str) -> str:
    return f"{config.ENDERECO}/c/{codigo}"


def qr(codigo: str) -> bytes:
    """QR Code em SVG, com correção de erro para aguentar papel dobrado."""
    saida = io.BytesIO()
    segno.make(endereco(codigo), error="q", boost_error=False).save(saida, kind="svg", border=2, dark="#14262b", svgclass=None, lineclass=None, omitsize=True)
    return saida.getvalue()
