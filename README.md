<img src="medicOS - retorno certo - demonstração/web/icone.svg" width="96" alt="Logo do Retorno Certo: um mosquito dentro de uma seta que volta">

# Retorno Certo

**A febre passou. O cuidado, não.**

Equipe MedicOS · 1º IA Med Challenge 2026 · Trilha 1 (Conecta APS)

Quem sai da UPA com suspeita de dengue vai para casa e precisa voltar à UBS no dia em que a febre some, porque é quando a dengue pode piorar. Muitos não voltam. O Retorno Certo pergunta todo dia como a pessoa está e avisa a UBS quando aparece um sinal de perigo.

> Protótipo sem validação clínica. Só usa dados fictícios.

## Experimente

- **Site:** https://medicos-retorno-certo.onrender.com (pode levar 1 minuto para acordar)
- **PIN da equipe:** 628096

| Quem | Onde entrar | O que vê |
|---|---|---|
| UPA | **UPA** | Cadastra a pessoa na saída e recebe quem a UBS encaminhou |
| UBS | **UBS** | A fila de alertas, nas cores da classificação de risco do Ministério da Saúde |
| Agente comunitário | **ACS** | As visitas a fazer |
| Paciente | **Sou paciente** | A conversa com o assistente, pelo QR Code do cartão |

A história já começa pronta, na hora real: a Dona Lúcia saiu da UPA e está em casa. Para apagar os testes, clique no nome, no canto de cima, e em **Recomeçar a demonstração**.

## Como funciona

1. **Na saída da UPA**, a enfermagem cadastra a pessoa e entrega um cartão com QR Code.
2. **Todo dia**, o assistente pergunta como ela está. Ela responde por áudio ou texto.
3. **A IA marca os sinais de perigo** na fala. Regras escritas, sem IA, dão a cor do alerta.
4. **A UBS decide:** liga, chama por vídeo, manda à UPA ou pede a visita do agente comunitário.

A IA **não** dá diagnóstico, não escolhe a cor do alerta e não escreve para a pessoa. O assistente só usa frases aprovadas.

## O que tem aqui

| Pasta | O que é |
|---|---|
| [`medicOS - retorno certo - demonstração`](medicOS%20-%20retorno%20certo%20-%20demonstração/) | A versão do site e do vídeo, com pessoas fictícias e a história pronta |
| [`medicOS - retorno certo - prática`](medicOS%20-%20retorno%20certo%20-%20prática/) | Como funcionaria na cidade: começa vazia, e a UPA, a UBS e a equipe vêm do arquivo `unidades.yaml` |

O README de cada pasta tem os detalhes: regras e fontes, privacidade, limites e o que foi testado.

## Rodar no computador

Precisa do Python 3.12 ou mais novo. Dentro de uma das pastas:

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app
```

Abra http://localhost:8000. O PIN aparece no terminal. Sem chaves de IA, o sistema funciona, mas lê os relatos só por uma lista de palavras. Para ligar a IA e a voz, veja `docs/CONTAS.md`.

## Transparência tecnológica

| | |
|---|---|
| **Tecnologias** | Python, FastAPI, SQLite, HTML, CSS e JavaScript (Preact e htm). Vídeo por WebRTC |
| **Modelos de IA** | Claude Opus 5.5 e Claude Sonnet 5.5 (Anthropic) leem os relatos. Whisper large v3 (Groq) transforma voz em texto |
| **APIs e serviços** | Claude API, Groq, Jitsi Meet (vídeo reserva), STUN do Google (vídeo) e Render (hospedagem) |
| **Fontes de dados** | Nenhum dado de paciente. Regras do Ministério da Saúde: manual de manejo clínico da dengue (2024) e manual de enfermagem da dengue (2026). Pessoas e relatos inventados |
| **Já existiam** | As bibliotecas de `requirements.txt`, Preact, htm e a fonte Fira Sans, todos com licença aberta. As marcas da FM, do INF e da UFG pertencem à UFG |
| **Feito na competição** | Todo o resto: código, telas, regras em arquivo, frases do assistente e documentos, a partir de 04/12/2026 |
| **IA na programação** | Código e documentos escritos com o Claude Code (Claude Opus 5.5), a partir das decisões da equipe, que revisa o código e as regras de saúde |
