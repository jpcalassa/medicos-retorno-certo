"""Configuração do sistema.

No computador, os valores vêm do arquivo .env. No ar, vêm do painel da hospedagem.
Nenhuma chave fica escrita no código.
"""
import hashlib
import hmac
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
DADOS = Path(os.environ.get("PASTA_DE_DADOS", RAIZ / "dados"))
DADOS.mkdir(parents=True, exist_ok=True)
load_dotenv(RAIZ / ".env")


def _ler(nome: str, padrao: str = "") -> str:
    return os.environ.get(nome, "").strip() or padrao


def _chave_secreta() -> str:
    """Usa a variável de ambiente. Sem ela, cria uma chave e guarda na pasta de dados."""
    if valor := _ler("CHAVE_SECRETA"):
        return valor
    caminho = DADOS / "chave.txt"
    if not caminho.exists():
        caminho.write_text(secrets.token_hex(32), encoding="utf-8")
        caminho.chmod(0o600)
    return caminho.read_text(encoding="utf-8").strip()


def derivar(para_que: str) -> int:
    """Um número que depende só da chave secreta. Continua igual mesmo se o banco for apagado."""
    return int.from_bytes(hmac.new(CHAVE_SECRETA.encode(), para_que.encode(), hashlib.sha256).digest())


# Endereço público. O QR Code do cartão aponta para cá, então ele não pode mudar
# depois que os cartões forem impressos.
ENDERECO = _ler("ENDERECO_PUBLICO", _ler("RENDER_EXTERNAL_URL", "http://localhost:8000")).rstrip("/")

# A chave assina os logins e gera os códigos dos cartões e o PIN da equipe.
CHAVE_SECRETA = _chave_secreta()
PIN_EQUIPE = _ler("PIN_EQUIPE", f"{derivar('pin da equipe') % 10**6:06d}")

# Modo de demonstração: cenas prontas, pacientes fictícios e botão de avançar o tempo.
DEMONSTRACAO = _ler("MODO_DEMONSTRACAO", "sim").lower() in ("sim", "s", "1", "true")

# Inteligência artificial (Claude). Sem chave, o sistema lê só por palavras e avisa na tela.
# Quem lê esta variável é a biblioteca da Anthropic. Aqui só saem o espaço e a quebra de linha que vêm junto ao colar.
if "ANTHROPIC_API_KEY" in os.environ:
    os.environ["ANTHROPIC_API_KEY"] = _ler("ANTHROPIC_API_KEY")
MODELO_LEITURA_1 = _ler("MODELO_LEITURA_1", "claude-opus-5-5")
MODELO_LEITURA_2 = _ler("MODELO_LEITURA_2", "claude-sonnet-5-5")
SEGUNDOS_DE_ESPERA_DA_IA = float(_ler("SEGUNDOS_DE_ESPERA_DA_IA", "25"))

# Voz: "groq" usa o Whisper pela internet. "local" usa o Whisper neste computador.
GROQ_API_KEY = _ler("GROQ_API_KEY")
VOZ = _ler("VOZ", "groq" if GROQ_API_KEY else "")
MODELO_VOZ = _ler("MODELO_VOZ", "whisper-large-v3" if VOZ == "groq" else "small")

# Vídeo. Em redes fechadas, o vídeo direto entre dois aparelhos precisa de um servidor TURN.
STUN = _ler("STUN", "stun:stun.l.google.com:19302")
TURN = _ler("TURN")
TURN_USUARIO = _ler("TURN_USUARIO")
TURN_SENHA = _ler("TURN_SENHA")
VIDEO_RESERVA = _ler("VIDEO_RESERVA", "https://meet.jit.si/RetornoCerto")

# Mudou uma tabela em banco.py? Mude também o número daqui: o sistema cria um banco novo e não tropeça no antigo.
BANCO = DADOS / _ler("ARQUIVO_DO_BANCO", "retorno-certo-2.db")
PROTOCOLO = RAIZ / "protocolos" / _ler("PROTOCOLO", "dengue.yaml")
