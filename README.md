<img src="medicOS - retorno certo - demonstração/web/icone.svg" width="96" alt="Logo do Retorno Certo: um mosquito dentro de uma seta que volta">

# Retorno Certo

**A febre passou. O cuidado, não.**

Equipe MedicOS, 1º IA Med Challenge 2026, Trilha 1 (Desafio Conecta APS).

Todo dia, um assistente de IA pergunta como está quem saiu da UPA com suspeita de dengue. A pessoa responde por áudio ou texto, pelo QR Code do cartão. Quando ela conta um sinal de perigo, a UBS do bairro recebe um alerta na cor da classificação de risco do Ministério da Saúde, com a frase exata que ela disse. O objetivo é que a pessoa volte à UBS no dia em que a febre some, que é quando a dengue pode piorar.

**Protótipo sem validação clínica. Só usa dados fictícios.**

**Para ver funcionando:** https://medicos-retorno-certo.onrender.com (a versão de demonstração). No plano grátis, o site leva cerca de 1 minuto para acordar.

**PIN da equipe: 628096.** Ele abre as três partes da equipe: UPA (`/upa`), UBS (`/ubs`) e agente comunitário (`/acs`). O paciente entra pelo QR Code do cartão, sem PIN. No canto de cima da tela da equipe, clique no nome e no relógio para ir às cenas da demonstração.

## As duas pastas

| Pasta | O que é |
|---|---|
| [`medicOS - retorno certo - demonstração`](medicOS%20-%20retorno%20certo%20-%20demonstração/) | A versão que está no ar e aparece no vídeo. Já vem com UPA, UBS, equipe e pessoas fictícias, duas cenas prontas e um botão para adiantar o relógio |
| [`medicOS - retorno certo - prática`](medicOS%20-%20retorno%20certo%20-%20prática/) | Como o sistema funcionaria na cidade: abre vazia, com o relógio de verdade. A UPA, a UBS e a equipe vêm do arquivo `unidades.yaml`, e cada profissional entra com o próprio nome |

O README de cada pasta explica como ligar, o que a IA faz e o que ela não faz, de onde vêm as regras, a privacidade, os limites e o que foi testado.

## Como ligar

Precisa do Python 3.12 ou mais novo. Em uma das duas pastas:

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app
```

Abra `http://localhost:8000`. O PIN da equipe aparece no terminal. Sem chaves de IA, o sistema funciona e lê os relatos só por uma lista de palavras. Para ligar a IA e a voz, veja `docs/CONTAS.md` dentro da pasta.

## Transparência tecnológica

| O quê | Quais |
|---|---|
| Tecnologias | Python, FastAPI, SQLite, HTML, CSS e JavaScript, com Preact e htm. Vídeo por WebRTC |
| Modelos de IA | Claude Opus 5.5 e Claude Sonnet 5.5, da Anthropic, para ler os relatos. Whisper large v3, pela Groq, para transformar voz em texto |
| APIs e serviços | Claude API, Groq, Jitsi Meet (sala reserva), servidor STUN do Google (conexão do vídeo) e Render (hospedagem) |
| Fontes de dados | Nenhum dado de paciente. As regras vêm de publicações do Ministério da Saúde (manual de manejo clínico da dengue, 6ª edição, 2024, e manual de enfermagem da dengue, 3ª edição revisada, 2026). Pessoas, unidades, exames e relatos foram inventados |
| Componentes que já existiam | As bibliotecas de `requirements.txt`, Preact e htm (`web/vendor/`) e a fonte Fira Sans (`web/fontes/`), todos com licença aberta. As marcas da FM, do INF e da UFG (`web/marcas/`) vêm dos sites oficiais e pertencem à UFG |
| Feito durante a competição | Todo o resto: código, telas, protocolo em arquivo, frases do assistente e documentos, a partir de 4 de dezembro de 2026 |
| IA na programação | O código e os documentos foram escritos com o Claude Code (modelo Claude Opus 5.5), a partir das decisões da equipe. A revisão do código e das regras de saúde é responsabilidade da equipe |
