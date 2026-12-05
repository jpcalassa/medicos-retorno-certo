<img src="medicOS - retorno certo - demonstração/web/icone.svg" width="96" alt="Logo do Retorno Certo: um mosquito dentro de uma seta que volta">

# Retorno Certo

**A febre passou. O cuidado, não.**

Equipe MedicOS · 1º IA Med Challenge 2026 · Trilha 1 (Conecta APS)

Quem sai da UPA com suspeita de dengue vai para casa e precisa voltar à UBS no dia em que a febre some, porque é quando a dengue pode piorar. Muitos não voltam. O Retorno Certo pergunta todo dia como a pessoa está e avisa a UBS quando aparece um sinal de perigo.

> Protótipo sem validação clínica. Só usa dados fictícios.

## Experimente: guia para os jurados

| | |
|---|---|
| **Site** | https://medicos-retorno-certo.onrender.com (na primeira visita, pode levar 1 minuto para acordar) |
| **PIN da equipe** | **123456** |
| **Senha do paciente** | Os 4 últimos números do telefone. Nos cartões de teste: 0002, 0003, 0004, 0005 e 0006 |

Tudo acontece na hora real, com pessoas fictícias. A fila da UBS já tem pessoas acompanhadas. Use só dados inventados: não conte nada real sobre a sua saúde.

Funciona melhor com duas telas: o computador para a equipe e o celular para o paciente. Sem celular, abra os links dos cartões em outra janela do computador.

### 1. Entre como equipe

1. Abra o site e clique em **UPA**. Digite o PIN **123456**.
2. Abra mais duas abas, com o endereço terminado em [`/ubs`](https://medicos-retorno-certo.onrender.com/ubs) e em [`/acs`](https://medicos-retorno-certo.onrender.com/acs). Elas já abrem sem pedir o PIN.

| Aba | Telas | O que faz |
|---|---|---|
| **UPA** | Saída da UPA, Chegada à UPA | Cadastra a pessoa na saída e recebe quem a UBS encaminhou |
| **UBS** | Fila da UBS | Vê os alertas nas cores da classificação de risco do Ministério da Saúde e decide o que fazer |
| **ACS** | Visitas do ACS | Vê as visitas que o agente comunitário deve fazer |

### 2. A história da Dona Lúcia, do começo ao fim

1. **Na UPA, cadastre a Dona Lúcia.** Na aba da UPA, em **Saída da UPA**, o cadastro já vem com os dados dela no cartão 1. Clique em **Ditar** e diga "68 anos, hipertensão, sintomas há três dias, hematócrito 38%, plaquetas 165 mil". Sem microfone, clique em **Usar o ditado de exemplo**. A IA preenche os campos, e cada um mostra o trecho que ela ouviu. Marque **Li o texto, e a pessoa concordou** e clique em **Mandar para a UBS**.
2. **No celular, ela conta como está.** Leia o QR Code que aparece na tela, ou abra https://medicos-retorno-certo.onrender.com/c/YNHTA6X7. Toque em **Falar por aqui**, digite **0001** e toque em **Pode**. Toque em **Toque para falar** (ou em **Escrever**) e diga:
   > Hoje acordei sem febre, graças a Deus. Nem vou no posto hoje. Só essa dor na barriga que não larga.

   O assistente pergunta da dor. Responda: "É forte e não para." O celular avisa que é um sinal de alarme e mostra o endereço da UPA e o 192.
3. **Na UBS, a enfermeira decide.** Na aba da UBS, o computador toca, e a Dona Lúcia aparece em **Urgência**, em amarelo. Clique nela: a ficha mostra a frase dela, o que ela quer dizer e a página do manual. Se quiser, clique em **Chamar por vídeo** e atenda no celular. Clique em **Decidir**, escolha **Ir para a UPA**, escreva o motivo e clique em **Salvar a decisão**.
4. **A UPA já sabe.** Na aba da UPA, em **Chegada à UPA**, o resumo chegou antes dela. Clique em **Chegou**.

### 3. Teste outros pacientes

Leia um QR Code com o celular, ou abra o link. Digite os 4 números e fale a frase. O assistente pode fazer outras perguntas, como "Você teve febre hoje?": responda como quiser.

![QR Codes dos cartões de teste](imagens/qr-codes.png)

| Cartão | Link | Digite | Fale | O que deve acontecer, se a IA entender certo |
|---|---|---|---|---|
| 2 · Antônio | [abrir](https://medicos-retorno-certo.onrender.com/c/JTPG78YX) | 0002 | "Fico tonto toda vez que levanto da cama." | Alerta amarelo (urgência) na hora |
| 3 · Marina | [abrir](https://medicos-retorno-certo.onrender.com/c/UDCESA3Q) | 0003 | "Estou sem febre desde ontem e bebendo bastante água de coco." | Azul, com a hora do próximo retorno |
| 4 · João Pedro | [abrir](https://medicos-retorno-certo.onrender.com/c/XF8QRVCU) | 0004 | "Minha vizinha não para de vomitar. Eu só estou com o corpo doído." | Azul: o sinal é de outra pessoa |
| 5 · Beatriz | [abrir](https://medicos-retorno-certo.onrender.com/c/6VZV9HVA) | 0005 | "Estou com muita dor no corpo. Posso tomar ibuprofeno?" | Verde: o assistente não responde sobre remédio e passa para a equipe |
| 6 · Raimundo | [abrir](https://medicos-retorno-certo.onrender.com/c/5XX4B583) | 0006 | Fale como quiser | Na história, ele não respondeu, e o agente já foi até a casa |

Os cartões 7 a 10 estão em branco, para cadastrar na UPA uma pessoa inventada: **CA2K-JCCP**, **SJZ2-XXBN**, **JD5Y-PZ58** e **XKHW-GYVB**. Depois, abra o cartão pelo QR Code da tela e digite os 4 últimos números do telefone que você cadastrou.

### 4. O que mais olhar

- **Na ficha de cada pessoa:** **Como a IA leu** mostra o que cada leitura achou e o texto, sem nome, telefone e endereço, que foi enviado à IA. **Quem fez o quê** registra cada ação e quem a fez.
- **Na aba do ACS:** o agente vê só o nome, o endereço, o telefone e o que fazer. Não vê a conversa, os exames nem as doenças.
- **Na página inicial, no rodapé:** **O que a inteligência artificial faz aqui** e **O que acontece com os dados**.
- **Para recomeçar:** clique no nome, no canto de cima, e em **Recomeçar a demonstração**. Isso apaga os testes de todo mundo e deixa o cartão 1 em branco de novo.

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
