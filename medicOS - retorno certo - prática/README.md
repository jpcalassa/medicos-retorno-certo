<img src="web/icone.svg" width="96" alt="Logo do Retorno Certo: um mosquito dentro de uma seta que volta">

# Retorno Certo

**A febre passou. O cuidado, não.**

O Retorno Certo quer fazer quem tem suspeita de dengue voltar à UBS (posto de saúde) no dia em que a febre some. Todo dia, um assistente pergunta como a pessoa está, ela responde por áudio ou texto, e a UBS do bairro recebe um alerta com a frase exata que ela disse e o motivo da urgência.

**Para quem:** quem vai para casa com suspeita de dengue: Grupo A, Grupo B e alta do Grupo C. O profissional escolhe o grupo, e a data de retorno acompanha.

Protótipo da equipe MedicOS para o 1º IA Med Challenge 2026, Trilha 1 (Desafio Conecta APS). **Não tem validação clínica e só usa dados fictícios.**

**Esta é a versão prática:** mostra como o sistema funcionaria na cidade. Abre vazia, sem pessoas fictícias, sem cenas e com o relógio de verdade. A UPA, a UBS e a equipe vêm do arquivo `unidades.yaml`. A versão com a história pronta fica na pasta `medicOS - retorno certo - demonstração`.

## Como funciona

1. **A pessoa sai da UPA.** A enfermagem cadastra o cartão de dengue, que tem um QR Code, e lê o consentimento. Ela pode ditar a avaliação: a IA preenche, e o profissional confere. A pessoa envia o primeiro relato por áudio ou texto, com a enfermagem ao lado.
2. **Uma vez por dia, o assistente pergunta como ela está.** A pessoa aponta a câmera para o cartão e responde por áudio, texto ou botões.
3. **O posto recebe o alerta.** A voz vira texto, a IA marca os sinais de perigo da dengue que aparecem na fala e pergunta o que falta. Regras escritas, sem IA, dão a cor da classificação de risco do Ministério da Saúde: vermelho (emergência), amarelo (urgência), verde (prioridade não urgente) ou azul (conforme horário de chegada). A enfermagem chama por vídeo ou telefone e decide.
4. **A UPA recebe o resumo antes da pessoa.** Até a UPA confirmar a chegada, a pessoa continua na fila da UBS na cor do alerta. Se ela não chega em 2 horas, o alerta volta para o posto, na mesma cor.

- **Todo alerta nasce com dono.** Se a enfermeira não atende um alerta amarelo ou vermelho em 15 minutos, ele passa para outra.
- **Com o posto fechado, a resposta é fixa:** procure a UPA ou ligue 192.
- **Quem não responde** vira uma visita do agente comunitário.
- **O que mudou sobe para o topo da cor, com uma bolinha:** a pessoa escreveu, ou o sistema ou outra pessoa da equipe mexeu no caso. A bolinha sai quando a enfermeira abre a pessoa. Cada cor e o menu mostram quantas há.
- **O resultado a medir** aparece na **Fila da UBS**: quantas pessoas voltaram no dia em que a febre sumiu.

O sistema tem uma parte para cada contexto. Cada parte tem o seu endereço e o seu menu, só com as telas de quem trabalha ali:

| Parte | Endereço | Telas | Quem usa |
|---|---|---|---|
| Paciente | `/c/` e o código, aberto pelo QR Code do cartão | A conversa com o assistente | A pessoa, em casa |
| UPA | `/upa` | **Saída da UPA** e **Chegada à UPA** | Enfermagem da UPA |
| UBS | `/ubs` | **Fila da UBS** | Enfermagem da UBS, o posto de saúde |
| ACS | `/acs` | **Visitas do ACS** | Agente comunitário de saúde (ACS) |

O QR Code abre a conversa e oferece a instalação do aplicativo na tela inicial. Depois de confirmar os 4 últimos números do telefone, a pessoa pode ativar notificações para perguntas diárias, retornos, mensagens da equipe e convites de vídeo. No iPhone, a instalação usa o menu Compartilhar. O envio usa Web Push e a chave secreta do servidor. No Render gratuito, o servidor dorme sem visitas, então os avisos programados só são gerados quando ele acorda. As inscrições se perdem quando o banco é reiniciado e a pessoa precisa ativá-las novamente.

A página inicial leva a cada parte. O servidor confere o perfil a cada pedido: UPA, UBS e agente comunitário só recebem os dados do seu trabalho. Na entrada, cada profissional escolhe o próprio nome e digita o PIN da equipe. Cada um só entra na parte do seu trabalho, e cada ação é registrada com o nome de quem fez.

## O que há em cada pasta

| Pasta | O que tem |
|---|---|
| `app/` | O servidor: a conversa, a leitura da IA, as regras e os alertas |
| `web/` | As telas |
| `protocolos/` | As regras da dengue e as frases do assistente, em um arquivo que a equipe de saúde consegue ler |
| `avaliacao/` | O resultado do teste preliminar da IA, mostrado na página `/ia` |
| `docs/` | Como criar as contas e publicar na internet |
| `unidades.yaml` | As unidades, a equipe e a quantidade de cartões. A secretaria de saúde preenche antes de ligar |

## Como ligar

Precisa do Python 3.12 ou mais novo. Testado no Linux, com as versões 3.12 e 3.14.

Antes, troque os nomes de exemplo de `unidades.yaml` pelos da sua UPA, da sua UBS e da sua equipe.

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app
```

Abra `http://localhost:8000`. O PIN da equipe aparece no terminal. Na página **Imprimir os cartões**, imprima os QR Codes depois de publicar o sistema com o endereço definitivo.

Sem nenhuma chave, o sistema abre e funciona, mas lê os relatos só pela lista de palavras e avisa isso na tela.

| Para | Use |
|---|---|
| Configurar IA e voz e publicar o site | [docs/CONTAS.md](docs/CONTAS.md) |
| Saber o que já está pronto e o que falta | `.venv/bin/python -m app conferir` |

## Por dentro

```
 celular da pessoa                                        telas da UBS, da UPA
 (página do cartão)                                     e do agente comunitário
        │                                                            ▲
        ▼                                                            │
  conversa.py  ───►  leitura/  ───►  regras.py  ───►  alertas.py  ───►  painel.py
  só fala frases     2 IAs e uma     dá a cor,        dono, prazo       fila e ficha
  aprovadas          lista de        sem IA           e histórico
        ▲            palavras
        │                │
        └── pergunta ────┘
            o que falta
```

É um programa só, com o banco de dados em um arquivo e páginas que abrem direto no navegador, sem etapa de montagem. Cabe no plano gratuito de uma hospedagem comum.

### Por onde começar a ler o código

São cerca de 3.800 linhas de Python e 1.600 de JavaScript. Nesta ordem, o que mais pesa na segurança da pessoa vem primeiro:

| Ordem | Arquivo | O que faz |
|---|---|---|
| 1 | `protocolos/dengue.yaml` | Sinais, perguntas, prazos e todas as frases do assistente. **Feito para ser revisado por quem é da saúde** |
| 2 | `app/regras.py` | A cor do alerta e o motivo de cada cor |
| 3 | `app/leitura/juntar.py` | Compara as leituras. Na dúvida, o sinal não some |
| 4 | `app/leitura/ia.py` | As instruções dadas à IA e o formato fechado da resposta |
| 5 | `app/conversa.py` | O caminho da conversa |
| 6 | `app/alertas.py` e `app/rotina.py` | Dono do alerta e o que acontece sozinho com o tempo |
| 7 | `app/seguranca.py` e `app/privacidade.py` | Login, limites e retirada de dados pessoais |
| 8 | `app/rotas_pessoa.py` e `app/rotas_equipe.py` | O que cada tela pode pedir |

O resto:

| Arquivo | O que faz |
|---|---|
| `app/main.py`, `config.py`, `banco.py`, `modelos.py`, `protocolo.py` | Liga tudo, lê as configurações, guarda os dados e confere o protocolo ao abrir |
| `app/voz.py`, `video.py`, `cartoes.py` | Voz para texto, chamada de vídeo e QR Code |
| `app/agenda.py`, `painel.py`, `relogio.py` | Horários de retorno, dados das telas e horário de Brasília |
| `app/unidades.py` | Lê `unidades.yaml` e confere se toda UBS tem enfermagem |
| `app/conferir.py` | Diz o que está pronto e o que falta |
| `web/` | As telas. A logo é um arquivo só, `web/icone.svg`. As da equipe começam em `web/equipe.js`, que abre a parte pelo endereço (`/upa`, `/ubs` ou `/acs`), e cada tela fica em `web/equipe/` |
| `avaliacao/resultados.json` | O resultado do teste preliminar da IA |

## O que a IA faz e o que ela não faz

A IA transforma voz em texto, marca os sinais de perigo da dengue que aparecem na fala e preenche a ficha a partir do ditado. Ela **não** dá diagnóstico, não receita, não escolhe o grupo, não escolhe a cor do alerta e não escreve para a pessoa.

| 1ª IA | 2ª IA | O que o sistema faz |
|---|---|---|
| Viu o sinal | Viu o sinal | Alerta amarelo (sinal de alarme) ou vermelho (sinal de gravidade) e orientação para ir à unidade indicada no cartão |
| Viu o sinal | Não viu | Pergunta à pessoa. Se a dúvida continua, o alerta fica com a cor do sinal |
| Falta um detalhe | | Pergunta à pessoa. Sem resposta em 15 minutos, o alerta fica com a cor do sinal |
| Nenhuma viu, mas a lista de palavras achou | | Pergunta à pessoa |
| Uma ou as duas falharam | | A lista de palavras continua, e a equipe é avisada para ler a conversa |

Outras travas:

- Cada trecho citado pela IA é procurado na fala original, letra por letra. Se não estiver lá, é descartado.
- O assistente só usa frases escritas no protocolo. Nenhuma delas diz "está tudo bem".
- A cor sobe sozinha, mas só um profissional baixa a cor ou resolve o alerta, sempre com um motivo por escrito.
- Na ficha, **Como a IA leu** mostra o texto exato enviado e o que cada leitura achou.

## De onde vêm as regras

**Do Ministério da Saúde**

| Regra | Fonte |
|---|---|
| Os sinais de perigo: a lista de sinais de alarme do cartão do paciente | Cartão de acompanhamento, no manual de manejo clínico da dengue (6ª edição, 2024), p. 80 |
| Cores do alerta: vermelho (emergência), amarelo (urgência), verde (prioridade não urgente) e azul (conforme horário de chegada) | Classificação de risco no mesmo manual, Quadro 2, p. 25, e no manual de enfermagem da dengue (3ª edição revisada, 2026), Quadro 2, p. 24 |
| Amarelo para sinal de alarme. Vermelho para sinal de gravidade: hemorragia, pouca urina, falta de ar e suor frio | Mesmo manual, Quadro 1 (p. 13) e Grupo D (p. 35) |
| Grupo A: retorno no dia em que a febre some ou, no máximo, no 5º dia | Mesmo manual, p. 28 |
| Grupo B: retorno todo dia, com hemograma, até 48 horas sem febre | Mesmo manual, p. 31 e 32 |
| Alta do Grupo C: segue o retorno do Grupo B | Mesmo manual, p. 35 |
| Condições de risco que costumam indicar o Grupo B | Mesmo manual, p. 27 |
| Amarelo para quem não consegue beber: a recusa de alimentos e líquidos está entre as indicações de internação | Mesmo manual, p. 43 |
| Hematócrito mais de 10% acima do primeiro: amarelo, com conduta do Grupo C e avaliação médica imediata | Manual de enfermagem da dengue (3ª edição revisada, 2026), p. 44 e 104 |

**Propostas da equipe, que ainda precisam de validação**

- Todos os prazos do sistema: 15 minutos para alguém atender um alerta amarelo ou vermelho, 15 minutos sem resposta a uma pergunta sobre sinal, 24 horas para começar a conversa, 2 horas até a segunda tentativa, mais 2 até virar visita, 1 hora de tolerância no retorno e 2 horas para chegar à UPA.
- O horário em que o assistente chama (uma vez por dia: às 8h no Grupo A e às 7h30 nos outros), o limite de 5 perguntas por conversa e o horário do posto (das 7h30 às 19h, fictício).
- A cor do sinal quando a dúvida continua depois da pergunta.
- Visita também para quem faltou ao retorno e não respondeu. Se não houver sinais, a pessoa sai da visita com o próximo horário livre.
- Amarelo quando o agente comunitário faz a visita e pede a equipe.
- Verde (prioridade não urgente) para o que pede contato no mesmo dia, sem sinal de alarme: febre que acabou, retorno perdido, falta de resposta, "bebendo pouco", "estou pior" e perguntas para a equipe. No manual, o verde é o Grupo B na recepção.
- O que o manual não define sobre a data de retorno: Grupo A examinado no 5º dia ou depois volta no dia seguinte; quem sai da UPA antes das 5h, no Grupo B ou C, volta no mesmo dia; quem perdeu o retorno e fala com o assistente recebe o próximo horário livre. O profissional pode trocar a data no cadastro e no exame.
- As palavras usadas nas perguntas e nas frases do assistente, e o texto do consentimento.

Para acompanhar menos grupos, mude a linha `publico` do protocolo.

Enquanto o campo `revisado_por` do protocolo estiver vazio, a página `/ia` mostra "rascunho ainda não revisado".

## Segurança e privacidade

- **Consentimento:** o sistema guarda o texto lido na UPA, quem leu e a hora. Para parar as mensagens, a pessoa escreve PARAR. Para apagar os dados, ela avisa o posto, que clica em **A pessoa quer sair**.
- **Cartão:** só tem um código sorteado. Na primeira vez em cada celular, a página pede os 4 últimos números do telefone dado na UPA. Uma foto do cartão não basta para falar no lugar da pessoa. Depois de 10 erros em um dia, o cartão trava.
- **Voz:** vai para a Groq, nos Estados Unidos, vira texto e não é gravada aqui. A Groq não guarda o áudio por padrão, e dá para desligar também a guarda para investigar erros ([docs/CONTAS.md](docs/CONTAS.md), passo 2). Com `VOZ=local`, a transcrição roda no próprio servidor.
- **Texto:** o sistema apaga nome, telefone, documento e endereço antes de enviar à IA.
- **Perfis:** a UPA não lê a conversa. O agente só recebe nome, endereço, telefone e o que fazer na visita. Cada vez que alguém do posto abre um relato, ficam registrados o nome e a hora.
- O vídeo vai direto de um aparelho ao outro e não é gravado.
- Login assinado, limite de tentativas e bloqueio de conteúdo de outros sites.
- As chaves ficam fora do código.

A página `/privacidade` explica isso para a pessoa e diz, para cada empresa, o que ela recebe, onde fica e por quanto tempo.

## Quanto custa e quem paga

- **Custo da IA:** estimativa de US$ 0,30 por pessoa, com um áudio por dia durante uma semana. Nos testes de 04/12/2026, cada relato lido pelas duas IAs custou até US$ 0,03. A voz cabe no plano gratuito durante o protótipo.
- **O resto:** o adesivo do cartão e a hospedagem. O posto, a enfermagem e o agente já existem.
- **Quem paga, na nossa proposta:** a secretaria municipal de saúde, que administra os serviços do SUS na cidade ([Lei 8.080/1990, art. 18](https://www.planalto.gov.br/ccivil_03/leis/l8080.htm)). O Programa SUS Digital também prevê ampliar a telemedicina no SUS ([Portaria GM/MS 3.232/2024, art. 8º](https://bvsms.saude.gov.br/bvs/saudelegis/gm/2024/prt3232_04_03_2024.html)). **Falta confirmar com a secretaria.**

## Limites

- **Nunca foi usado com pacientes.** Um piloto precisa de validação clínica e aprovação ética.
- Só enxerga o que a pessoa conta. Se ela não falar de um sinal e negar na pergunta, o sistema não tem como saber.
- Nomes de outras pessoas ditos no áudio podem passar para a IA.
- Cada profissional entra com o próprio nome, mas o PIN é o mesmo para toda a equipe. Um uso real precisa de senha individual.
- Os 4 números do telefone protegem contra quem só achou o cartão. Não protegem contra quem conhece a pessoa e o telefone dela.
- As unidades e os profissionais vêm de `unidades.yaml`. Ainda não há tela para cadastrá-los: muda-se o arquivo e liga-se o sistema de novo.
- Não há integração com o prontuário: o resumo é copiado e colado. Os horários do posto são fictícios.
- O banco é um arquivo só, e na hospedagem gratuita ele é apagado quando o sistema reinicia. Uma cidade precisa de um banco próprio, com cópia de segurança.
- O vídeo direto pode não conectar em redes muito fechadas. Nesse caso, a tela oferece uma sala reserva.
- Os sinais, perguntas, prazos e frases de outra doença cabem em um arquivo de protocolo, mas as regras de febre, grupo e hematócrito são da dengue e teriam de ser escritas de novo.

## O que foi testado

Situação em 5 de dezembro de 2026.

**Testado**

- Testes automáticos (ficam no repositório de desenvolvimento, fora desta pasta): regras, cores da classificação de risco do Ministério, data de retorno de cada grupo, comparação das leituras, conversa, prazos, perfis e partes da equipe, consentimento, dono do alerta, novidades da fila, posto fechado, falhas da IA, frases que a transcrição inventa no silêncio e erros de edição no arquivo do protocolo.
- Os testes com a IA de verdade e com voz são de 4 de dezembro, antes de as cores seguirem a classificação de risco do Ministério. A troca não muda o que a IA faz: ela só separa os sinais, e as regras dão a cor.
- **Com a IA de verdade, por texto:** a história completa, da saída da UPA à chegada, e as falas dos personagens dos cartões 2 a 5. Todas deram o resultado esperado, com respostas em 3 a 5 segundos e até US$ 0,03 de IA por conversa.
- **Com voz de verdade:** uma pessoa da equipe contou a história da Dona Lúcia pelo microfone do notebook, e o alerta chegou ao posto.
- **Teste preliminar da IA,** com 40 falas escritas pelo Claude (IA): percebeu 30 de 30 sinais de alarme (com tão poucas falas, a sensibilidade verdadeira pode ficar entre 89% e 100%), não deu alerta falso nas 12 falas sem sinal e errou a febre em uma fala. Falas de uma IA podem ser mais fáceis do que as de pacientes. Os números estão na página `/ia`.
- **Transcrição pela Groq, só com sons sem fala:** silêncio, ruído e apito. O teste achou um defeito, já corrigido: a transcrição inventava frases, e o sistema as tratava como fala da pessoa.
- A história completa em um navegador, com uma IA de mentira: cadastro com ditado, primeiro áudio na UPA, relato por áudio, alerta, vídeo dos dois lados, decisão, chegada à UPA e visita do agente comunitário.
- No navegador também: 4 números errados, cartão travado, alerta que passa para a outra enfermeira, posto fechado e pessoa que pede para sair.
- As telas da equipe em notebook (1440 × 900 e 1366 × 650), projetor (1280 × 720) e largura de celular (390).
- Cada parte da equipe no navegador: sem login, ela abre a sua própria entrada e, depois do PIN, volta para a mesma tela. As três partes abertas em abas, com um PIN só.
- Queda e volta da internet no meio de uma mensagem, microfone bloqueado e sistema sem nenhuma chave.
- Leitura dos 10 QR Codes a partir do arquivo de impressão.
- Instalação do zero no Python 3.12 e no 3.14, com as versões fixas de `requirements.txt`.

- **Esta versão prática, em 05/12/2026, sem chaves:** entrada de cada profissional na sua parte (e recusa nas outras), cadastro na saída da UPA, cartão aberto pelo paciente, conversa e alerta na fila da UBS, e todas as telas no navegador, sem erro.

**Ainda não testado**

- A IA com falas escritas por pessoas da saúde.
- Vozes de outras pessoas, com sotaque ou barulho, celulares de verdade e a hospedagem.

## Declaração exigida pelo edital (item 12)

| O quê | Quais |
|---|---|
| Tecnologias | Python, FastAPI, SQLite, HTML, CSS e JavaScript, com Preact e htm. Vídeo por WebRTC |
| Modelos de IA | Claude Opus 5.5 e Claude Sonnet 5.5, da Anthropic, para ler os relatos. Whisper large v3, pela Groq, para transformar voz em texto |
| APIs e serviços | Claude API, Groq, Jitsi Meet (sala reserva), servidor STUN do Google (conexão do vídeo) e Render (hospedagem) |
| Fontes de dados | Nenhum dado de paciente. As regras vêm das publicações do Ministério da Saúde citadas acima. Pessoas, unidades, exames e relatos foram inventados |
| Componentes que já existiam | As bibliotecas de `requirements.txt`, Preact e htm (`web/vendor/`) e a fonte Fira Sans (`web/fontes/`), todos com licença aberta. As marcas da FM, do INF e da UFG (`web/marcas/`) vêm dos sites oficiais e pertencem à UFG |
| Feito durante a competição | Todo o resto desta pasta: código, telas, protocolo em arquivo, frases, testes e documentos, a partir de 4 de dezembro de 2026 |
| IA na programação | O código e os documentos foram escritos com o Claude Code (modelo Claude Opus 5.5), a partir das decisões da equipe. A revisão do código e das regras de saúde é responsabilidade da equipe |
