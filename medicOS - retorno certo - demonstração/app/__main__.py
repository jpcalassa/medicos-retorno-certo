"""python -m app            liga o sistema
python -m app conferir   diz em palavras simples o que está pronto e o que falta"""
import os
import sys

from . import config, protocolo

try:
    protocolo.carregar()
except protocolo.ProtocoloErrado as e:
    sys.exit(f"\n{e}\n")

if sys.argv[1:] == ["conferir"]:
    from .conferir import conferir
    sys.exit(conferir())

import uvicorn

porta = int(os.environ.get("PORT", "8000"))
print(f"\n  Retorno Certo\n  Neste computador: http://localhost:{porta}\n  Endereço dos cartões: {config.ENDERECO}\n  PIN da equipe: {config.PIN_EQUIPE}\n", flush=True)
# A hospedagem recebe o pedido e repassa para cá. Estes dois ajustes fazem o endereço de quem pediu chegar certo.
uvicorn.run("app.main:app", host="0.0.0.0", port=porta, proxy_headers=True, forwarded_allow_ips="*", log_level="warning")
