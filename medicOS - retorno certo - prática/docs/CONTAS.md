# As contas que o Retorno Certo usa

O sistema já abre e funciona sem nenhuma conta, mas aí lê os relatos só por uma lista de palavras. Para usar tudo, faça os passos 1, 2 e 3. O passo 4 explica como imprimir os cartões.

**Regra para todos os passos:** uma chave é como uma senha. Ela vai só para o arquivo `.env` deste computador e para o painel do Render. Não envie por mensagem, não cole em conversa com IA e não ponha no GitHub.

Para saber o que já está certo, rode a qualquer momento:

```
.venv/bin/python -m app conferir
```

---

## 1. Claude, a IA que lê os relatos (cerca de 10 minutos)

1. Entre em [platform.claude.com](https://platform.claude.com) e crie uma conta. Ela é separada do claude.ai, com créditos próprios.
2. Em [platform.claude.com/settings/billing](https://platform.claude.com/settings/billing), clique em **Buy credits** e coloque crédito. Sugestão: US$ 15. Não ligue a recarga automática (**auto-reload**): assim, o gasto não passa do que você colocou.
   - Em 04/12/2026, cada relato lido custou até US$ 0,03, e o teste com 40 falas, US$ 1,17. O custo medido aparece na página **O que a inteligência artificial faz aqui** (`/ia`).
   - Quem assina o claude.ai nos planos Max, Ultra ou Team pode ter créditos para resgatar em claude.ai, em **Settings > Billing**. Os planos Free e Pro não têm.
3. Para usar **neste computador**, há dois jeitos:
   - **Pelo navegador, sem chave:** instale o programa `ant` ([instruções](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart)) e rode `ant auth login` no seu terminal.
     Se você usa o Claude Code e ele avisar que o login dele vai vencer ou venceu, rode `/login` antes de continuar. Senão, ele pode passar a usar esta conta, e cobrar dela, sem perguntar.
   - **Com chave:** em [platform.claude.com/keys/api-keys](https://platform.claude.com/keys/api-keys), clique em **Create key**. Se a tela oferecer outros jeitos de conectar, escolha **Continue with an API key**. Em **Expires**, marque 7 dias. Em **Scope**, escolha o espaço **Default**. Com **Organization**, o sistema dá erro. Copie a chave, que só aparece uma vez, e cole em `ANTHROPIC_API_KEY`, no arquivo `.env`.
4. Para o **Render** (passo 3), só a chave funciona. Crie uma só para isso e apague quando não precisar mais.

**Pronto quando:** `conferir` mostra "as duas leituras viram a dor na barriga da frase de teste".

## 2. Groq, que transforma voz em texto (5 minutos, grátis)

1. Entre em [console.groq.com/keys](https://console.groq.com/keys), crie a conta e clique em **Create API Key**.
2. Cole em `GROQ_API_KEY`, no `.env`.
3. Em [console.groq.com/settings/data-controls](https://console.groq.com/settings/data-controls), ligue **Zero Data Retention**. Assim, a Groq não guarda nenhum áudio, nem para investigar erros.

O plano grátis tem um limite de pedidos por minuto. O da sua conta aparece em [console.groq.com/settings/limits](https://console.groq.com/settings/limits). Sem esta chave, o celular usa o reconhecimento de voz do próprio navegador, quando ele existe.

**Pronto quando:** `conferir` mostra "transcrição ligada".

## 3. GitHub e Render, para o sistema ter um endereço na internet (20 minutos, grátis)

O celular só libera o microfone e a câmera em endereços que começam com `https`. Por isso, este passo é necessário para testar pelo celular.

**Ter o código no GitHub**

O Render lê o código de um repositório do GitHub, que pode ser **privado**. Antes do primeiro envio, rode `git status`: o arquivo `.env` e a pasta `dados` **não podem** estar na lista.

**Publicar no Render**

1. Entre em [render.com](https://render.com) com a conta do GitHub.
2. Clique em **New > Blueprint** e escolha o repositório. O Render lê o arquivo `render.yaml` sozinho.
3. Dê um nome qualquer, preencha o que ele pedir (as duas chaves e um PIN para a equipe, com 6 números ou mais) e clique em **Deploy Blueprint**.
4. Espere terminar e abra o endereço, parecido com `https://retorno-certo.onrender.com`.

**Três coisas para saber sobre o plano grátis do Render**

- Sem visita por 15 minutos, o sistema dorme e leva cerca de 1 minuto para acordar. Enquanto dorme, ele não manda as perguntas do dia.
- Quando ele dorme ou recebe código novo, os cadastros e as conversas somem. Os códigos dos cartões e o PIN continuam valendo.
- Por isso, o plano grátis serve só para testar. Para acompanhar pessoas, use um plano pago com disco (no Render, um "Persistent Disk" e a variável `PASTA_DE_DADOS` apontando para ele).

**Pronto quando:** você abre o endereço no celular, toca em **Falar por aqui**, digita os 4 números e o navegador pede o microfone.

### Se quiser testar no celular antes, sem conta nenhuma

O [cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/) cria um endereço temporário que leva até este computador:

1. Em um terminal, rode `cloudflared tunnel --url http://localhost:8000` e copie o endereço que terminar em `trycloudflare.com`.
2. Coloque esse endereço em `ENDERECO_PUBLICO`, no `.env`.
3. Em outro terminal, rode `.venv/bin/python -m app`.

O endereço muda cada vez que o programa é ligado, então **não imprima os cartões com ele**.

## 4. Imprimir os cartões, só depois do passo 3

1. Abra o **endereço público**, entre como equipe, clique no canto de cima, onde estão o nome e o relógio, e em **Imprimir os cartões**. Se a página mostrar um aviso em vermelho, ainda não é hora.
2. Imprima em A4, tamanho real (100%), frente e verso, virando pela borda longa.
3. Antes de recortar, leia dois ou três códigos com celulares diferentes.

Os cartões valem enquanto a `CHAVE_SECRETA` e o endereço do Render forem os mesmos.
