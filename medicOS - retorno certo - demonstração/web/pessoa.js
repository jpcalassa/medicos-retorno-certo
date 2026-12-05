// Página do cartão e aplicativo instalável no celular.
// Na primeira vez em cada celular, ela digita os 4 últimos números do telefone que deu na UPA.
import { html, render, useState, useEffect, useRef, api, Icone, dia, diaDaSemana, gravar, podeGravar, ouvirPeloNavegador, comAudio } from "./comum.js";

const codigo = decodeURIComponent(location.pathname.split("/")[2] || "");
const manifesto = document.createElement("link");
manifesto.rel = "manifest";
manifesto.href = `/manifest/${encodeURIComponent(codigo)}.webmanifest`;
document.head.append(manifesto);
const registroPush = navigator.serviceWorker?.register("/sw.js").catch(() => null);
let instalarPendente = null;
addEventListener("beforeinstallprompt", (evento) => { evento.preventDefault(); instalarPendente = evento; dispatchEvent(new Event("instalacao-disponivel")); });
const MENSAGENS_GRAVES = ["sinal_de_alarme", "na_duvida", "encaminhar_urgencia"];

// ------------------------------------------------------------------ leitura em voz alta

const voz = {
  ligada: localStorage.getItem("ler em voz alta") !== "nao",
  falar(texto) {
    if (!window.speechSynthesis) return;
    speechSynthesis.cancel();
    const fala = new SpeechSynthesisUtterance(texto.replace("UPA", "Úpa"));
    fala.lang = "pt-BR";
    fala.rate = 0.95;
    fala.voice = speechSynthesis.getVoices().find((v) => v.lang.replace("_", "-") === "pt-BR") || null;
    speechSynthesis.speak(fala);
  },
  calar() { window.speechSynthesis?.cancel(); },
  guardar(ligada) { this.ligada = ligada; localStorage.setItem("ler em voz alta", ligada ? "sim" : "nao"); if (!ligada) this.calar(); },
};

// ------------------------------------------------------------------ partes

const Topo = ({ posto }) => html`
  <header class="topo"><img src="/web/icone.svg" alt="" />
    <div><b>Retorno Certo</b><span>${posto ? `Assistente da ${posto.nome}. É uma inteligência artificial.` : "Acompanhamento da dengue"}</span></div>
  </header>`;

const Prototipo = () => html`<p class="prototipo">Protótipo de competição, sem validação clínica. Só usa dados fictícios. Não substitui o atendimento.</p>`;

function Alarme({ urgencia }) {
  return html`<div class="alarme">
    <b>Apareceu um sinal de alarme do cartão?</b> Não espere resposta: vá agora à ${urgencia.nome}, ${urgencia.endereco}.
    <a class="botao perigo" href="tel:192"><${Icone} nome="telefone" /> Ligar 192</a>
  </div>`;
}

const CAMINHO_DA_VOZ = {
  groq: "O áudio vira texto na Groq, uma empresa dos Estados Unidos. Aqui, ele não fica guardado.",
  local: "O áudio vira texto dentro do sistema e não fica guardado.",
};

/** Sem isto, quem tivesse uma foto do cartão poderia falar no lugar da pessoa. */
function QuemE({ abrir, erro, voltar, ensaio }) {
  const [final, setFinal] = useState(ensaio ? "0001" : "");
  return html`<form class="quem" onSubmit=${(e) => { e.preventDefault(); abrir(final); }}>
    <h1>Confirme que é você</h1>
    <label for="final">Digite os 4 últimos números do telefone que você deu na UPA.</label>
    <input id="final" inputmode="numeric" pattern="[0-9]{4}" maxlength="4" autocomplete="off" autofocus required value=${final} onInput=${(e) => setFinal(e.target.value = e.target.value.replace(/[^0-9]/g, ""))} />
    ${erro && html`<p class="erro" role="alert">${erro}</p>`}
    <button class="cheio" disabled=${final.length < 4}>Continuar</button>
    <button type="button" class="leve" onClick=${voltar}>Voltar</button>
    <p class="ajuda">Você confirma ao abrir uma nova sessão neste aparelho.</p>
  </form>`;
}

function Chegada({ cartao, abrir, erro }) {
  const [ler, setLer] = useState(voz.ligada);
  const [conferindo, setConferindo] = useState(cartao.ensaio && cartao.ativo);
  if (conferindo) return html`<main class="chegada"><${QuemE} ensaio=${cartao.ensaio} abrir=${abrir} erro=${erro} voltar=${() => setConferindo(false)} /><${Alarme} urgencia=${cartao.urgencia} /></main><${Prototipo} />`;
  return html`<main class="chegada">
    ${cartao.equipe && location.hash !== "#celular" && html`<div class="equipe">
      <span>Você entrou como equipe de saúde.</span>
      <a class="botao" href=${cartao.ativo ? `/ubs#/pessoa/${cartao.paciente_id}` : `/upa#/saida/${cartao.codigo}`}>${cartao.ativo ? "Abrir a ficha" : "Cadastrar este cartão"}</a>
    </div>`}
    ${!cartao.ativo && html`<h1>Este cartão não está ativo</h1><p>Peça ajuda à equipe de enfermagem. Se aparecer um sinal de alarme do cartão, não espere: procure uma unidade de saúde ou ligue 192.</p>`}
    ${cartao.ativo && html`
      <h1>Como você está hoje?</h1>
      <p>Conte com as suas palavras. A resposta vai para a equipe da UBS.</p>
      <${Instalacao} />
      <button class="cheio" onClick=${() => setConferindo(true)}><${Icone} nome="microfone" /> Falar por aqui</button>
      <label class="escolha"><input type="checkbox" checked=${ler} onChange=${(e) => { setLer(e.target.checked); voz.guardar(e.target.checked); }} /> Ler as perguntas em voz alta</label>
      <${Alarme} urgencia=${cartao.urgencia} />
      <details><summary class="abre">O que acontece com o que eu conto?</summary><ul>
        <li>A enfermagem da UBS lê a conversa. A UPA acompanha o recebimento do primeiro relato e recebe um resumo em caso de encaminhamento.</li>
        <li>${CAMINHO_DA_VOZ[cartao.voz] || "O navegador do seu celular transforma a voz em texto. O áudio não chega aqui."}</li>
        <li>Uma inteligência artificial separa os sinais da dengue no texto. Antes disso, o sistema apaga nome, telefone e documento.</li>
        <li>O cartão não guarda nada seu. Quem achar o cartão não lê suas conversas nem fala por você.</li>
        <li>Para parar, escreva PARAR. Para apagar seus dados, peça à UBS. Você continua com direito ao atendimento.</li>
        <li><a href="/privacidade">Ver tudo sobre os dados</a></li>
      </ul></details>`}
  </main><${Prototipo} />`;
}

function Instalacao() {
  const [disponivel, setDisponivel] = useState(Boolean(instalarPendente));
  const [ajuda, setAjuda] = useState(false);
  useEffect(() => {
    const atualizar = () => setDisponivel(true);
    addEventListener("instalacao-disponivel", atualizar);
    return () => removeEventListener("instalacao-disponivel", atualizar);
  }, []);
  if (matchMedia("(display-mode: standalone)").matches || navigator.standalone) return null;
  async function instalar() {
    if (instalarPendente) {
      await instalarPendente.prompt();
      instalarPendente = null;
      setDisponivel(false);
    } else setAjuda(true);
  }
  return html`<section class="instalar">
    <p><b>Coloque a conversa na tela inicial do celular</b></p>
    <button type="button" onClick=${instalar}>${disponivel ? "Instalar aplicativo" : "Como instalar"}</button>
    ${ajuda && html`<p>Abra o menu do navegador e escolha “Adicionar à Tela de Início” ou “Instalar aplicativo”. No iPhone, toque em Compartilhar e depois em “Adicionar à Tela de Início”. Abra o ícone criado para receber avisos.</p>`}
  </section>`;
}

function Notificacoes() {
  const [estado, setEstado] = useState("");
  const suporta = Boolean(registroPush && "PushManager" in window && "Notification" in window);
  useEffect(() => {
    if (!suporta || Notification.permission !== "granted") return;
    let ativo = true;
    async function conferir() {
      const registro = await registroPush;
      const inscricao = await registro?.pushManager.getSubscription();
      if (!ativo || !inscricao) return;
      const r = await api("/push/estado", { endpoint: inscricao.endpoint });
      if (ativo && r.ativa) setEstado("ativas");
    }
    conferir().catch(() => {});
    return () => { ativo = false; };
  }, []);
  if (!suporta) return null;
  async function ativar() {
    try {
      const perm = await Notification.requestPermission();
      if (perm !== "granted") return setEstado("bloqueadas");
      const chave = (await api("/push/chave")).chave;
      const bytes = Uint8Array.from(atob(chave.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
      if (!await registroPush) return setEstado("erro");
      const registro = await navigator.serviceWorker.ready;
      const inscricao = await registro.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: bytes });
      await api("/push/inscricao", inscricao.toJSON());
      setEstado("ativas");
    } catch { setEstado("erro"); }
  }
  if (estado === "ativas") return html`<p class="notificacoes" role="status">Notificações da UBS ativadas neste celular.</p>`;
  return html`<div class="notificacoes"><p><b>Receba avisos da UBS neste celular</b></p>
    <button onClick=${ativar}>Ativar notificações</button>
    ${estado === "bloqueadas" && html`<p>Permita as notificações nas configurações do celular.</p>`}
    ${estado === "erro" && html`<p>Abra este aplicativo pela tela inicial do celular e tente de novo.</p>`}
  </div>`;
}

function Fala({ m }) {
  const grave = m.autor === "assistente" && MENSAGENS_GRAVES.includes(m.frase);
  return html`<div class="fala ${m.autor} ${grave ? "grave" : ""} ${m.esperando ? "esperando" : ""}">
    ${m.autor === "pessoa" && m.tipo === "audio" && html`<small><${Icone} nome="microfone" /> Seu áudio</small>`}
    ${m.texto}
    ${m.link && html`<a class="botao cheio" href=${new URL(m.link).pathname}><${Icone} nome="video" /> Abrir o vídeo</a>`}
    ${m.autor === "assistente" && m.texto.includes("192") && html`<a class="botao perigo" href="tel:192"><${Icone} nome="telefone" /> Ligar 192</a>`}
    ${m.autor === "assistente" && window.speechSynthesis && html`<br /><button class="ouvir" onClick=${() => voz.falar(m.texto)}><${Icone} nome="som" /> Ouvir</button>`}
  </div>`;
}

/** Nada do que a pessoa contou se perde: fica aqui até ser enviado ou apagado. Telefone funciona sem internet, por isso o 192. */
function NaoEnviada({ item, enviar, apagar }) {
  return html`<div class="fala pessoa falhou" role="alert">
    ${item.texto || "Seu áudio"}
    <p class="erro">Ainda não foi enviado. ${item.motivo}</p>
    <button class="cheio" onClick=${() => enviar(item)}><${Icone} nome="enviar" /> Enviar de novo</button>
    <button onClick=${apagar}>Apagar</button>
    <p>Se for um sinal de alarme do cartão, não espere a internet.</p>
    <a class="botao perigo" href="tel:192"><${Icone} nome="telefone" /> Ligar 192</a>
  </div>`;
}

function Barra({ cartao, enviar, enviando, semAudio }) {
  const [modo, setModo] = useState("parada");                 // parada, gravando ou escrevendo
  const [texto, setTexto] = useState("");
  const [segundos, setSegundos] = useState(0);
  const [aviso, setAviso] = useState("");
  const [ler, setLer] = useState(voz.ligada);
  const gravacao = useRef(null);
  const peloNavegador = !cartao.voz_no_servidor;
  const temVoz = peloNavegador ? Boolean(window.SpeechRecognition || window.webkitSpeechRecognition) : podeGravar();

  useEffect(() => {
    if (modo !== "gravando") return;
    setSegundos(0);
    const relogio = setInterval(() => setSegundos((s) => s + 1), 1000);
    return () => clearInterval(relogio);
  }, [modo]);
  useEffect(() => { if (modo === "gravando" && segundos >= 120) terminar(); }, [segundos]);

  async function comecar() {
    voz.calar();
    setAviso("");
    try {
      gravacao.current = peloNavegador ? ouvirPeloNavegador(setTexto) : await gravar();
      setModo("gravando");
    } catch {
      setAviso("O microfone está bloqueado. Libere o microfone para este site ou escreva.");
      setModo("escrevendo");
    }
  }
  async function terminar() {
    setModo("parada");
    const resultado = await gravacao.current.parar();
    setTexto("");
    if (peloNavegador && resultado) enviar({ caminho: "texto", corpo: { texto: resultado, por_voz: true }, texto: resultado });
    else if (!peloNavegador && resultado.size) enviar({ caminho: "audio", corpo: comAudio(resultado), texto: "" });
    else setAviso("Não ouvi nada. Toque em falar e tente de novo.");
  }
  function mandarTexto() {
    if (!texto.trim()) return;
    enviar({ caminho: "texto", corpo: { texto: texto.trim() }, texto: texto.trim() });
    setTexto("");
    setAviso("");
    setModo("parada");
  }

  if (modo === "gravando") {
    return html`<footer class="barra gravando"><div>
      <button class="leve" onClick=${() => { gravacao.current.cancelar(); setTexto(""); setModo("parada"); }}>Cancelar</button>
      <span class="tempo" aria-live="off"><i></i>${Math.floor(segundos / 60)}:${String(segundos % 60).padStart(2, "0")}</span>
      <button class="cheio" onClick=${terminar}><${Icone} nome="enviar" /> Enviar</button>
    </div>${texto && html`<p class="aviso">${texto}</p>`}</footer>`;
  }
  return html`<footer class="barra">
    ${cartao.ensaio && !semAudio && html`<details class="falas-ensaio"><summary>Falas da Dona Lúcia</summary>
      ${["Estou com febre e o corpo todo doendo, mas estou bebendo bastante água.",
         "Hoje acordei sem febre, graças a Deus. Nem vou no posto hoje. Só essa dor na barriga que não larga.",
         "É forte e não para."].map((fala) => html`<button key=${fala} disabled=${enviando} onClick=${(e) => {
           e.currentTarget.closest("details").open = false;
           setTexto(fala); setModo("escrevendo");
         }}>${fala}</button>`)}
    </details>`}
    ${aviso && html`<p class="aviso erro" role="alert">${aviso}</p>`}
    ${modo === "escrevendo"
      ? html`<div class="escrever">
          <button class="lado" onClick=${() => setModo("parada")} aria-label="Voltar"><${Icone} nome="voltar" /></button>
          <textarea rows="2" aria-label="Escreva aqui" placeholder="Escreva aqui" value=${texto} onInput=${(e) => setTexto(e.target.value)} autofocus maxlength="2000"></textarea>
          <button class="cheio" disabled=${enviando} onClick=${mandarTexto} aria-label="Enviar"><${Icone} nome="enviar" /></button>
        </div>`
      : html`<div>
          <button class="lado" onClick=${() => setModo("escrevendo")}><${Icone} nome="teclado" /> Escrever</button>
          ${temVoz && !semAudio && html`<button class="falar cheio" disabled=${enviando} onClick=${comecar}><${Icone} nome="microfone" /> Toque para falar</button>`}
          <button class="lado" aria-pressed=${ler} onClick=${() => { voz.guardar(!ler); setLer(!ler); }}><${Icone} nome=${ler ? "som" : "semSom"} /> ${ler ? "Voz ligada" : "Voz desligada"}</button>
        </div>`}
  </footer>`;
}

function Conversa({ cartao, recomecar }) {
  const [mensagens, setMensagens] = useState([]);
  const [ocupado, setOcupado] = useState(false);
  const [pendente, setPendente] = useState(null);             // o que a pessoa mandou e ainda não apareceu na conversa. estado: enviando, entregue ou falhou
  const [erro, setErro] = useState("");
  const [autorizouAudio, setAutorizouAudio] = useState(false);
  const ultimoId = useRef(0);

  useEffect(() => {
    let ativo = true;
    async function buscar() {
      try {
        const r = await api(`/conversa?depois=${ultimoId.current}`);
        if (!ativo) return;
        const novas = r.mensagens.filter((m) => m.id > ultimoId.current);
        if (novas.length) {
          const primeiraCarga = ultimoId.current === 0 && novas.length > 1;
          ultimoId.current = novas.at(-1).id;
          setMensagens((antes) => [...antes, ...novas]);
          const chegou = novas.some((m) => m.autor === "pessoa");
          setPendente((p) => (p?.estado === "falhou" && !chegou ? p : null));
          const falas = novas.filter((m) => m.autor === "assistente");
          if (voz.ligada && falas.length && !primeiraCarga) voz.falar(falas.at(-1).texto);
        }
        setOcupado(r.ocupado);
        setAutorizouAudio(r.autorizou_audio);
        setErro("");
      } catch (e) {
        if (e.codigo === 401) return recomecar();
        setErro(e.message);
      }
      if (ativo) setTimeout(buscar, 1200);
    }
    buscar();
    return () => { ativo = false; voz.calar(); };
  }, []);
  useEffect(() => { scrollTo({ top: document.documentElement.scrollHeight, behavior: "smooth" }); }, [mensagens.length, ocupado, pendente]);

  async function enviar(item) {
    voz.calar();
    setPendente({ ...item, estado: "enviando" });
    try {
      await api(`/conversa/${item.caminho}`, item.corpo);
      setPendente((p) => p && { ...p, estado: "entregue" });
    } catch (e) {
      if (e.codigo === 401) return recomecar();
      setPendente({ ...item, estado: "falhou", motivo: e.message });
    }
  }
  const falhou = pendente?.estado === "falhou";
  useEffect(() => {
    if (!falhou) return;
    const tentar = () => enviar(pendente);                     // a internet voltou: envia sozinho
    addEventListener("online", tentar);
    return () => removeEventListener("online", tentar);
  }, [pendente]);

  const ultima = mensagens.at(-1);
  const opcoes = !pendente && !ocupado && ultima?.autor === "assistente" ? ultima.opcoes || [] : [];
  return html`
    <main class="conversa" aria-live="polite">
      <${Instalacao} />
      <${Notificacoes} />
      ${mensagens.map((m, n) => html`
        ${m.quando.slice(0, 10) !== mensagens[n - 1]?.quando.slice(0, 10) && html`<span class="dia" key=${"dia" + m.id}>${diaDaSemana(m.quando)}, ${dia(m.quando)}</span>`}
        <${Fala} key=${m.id} m=${m} />`)}
      ${pendente && !falhou && html`<${Fala} m=${{ autor: "pessoa", tipo: pendente.caminho, texto: pendente.texto || "Enviando o áudio…", esperando: true }} />`}
      ${falhou && html`<${NaoEnviada} item=${pendente} enviar=${enviar} apagar=${() => setPendente(null)} />`}
      ${(ocupado || (pendente && !falhou)) && html`<div class="escrevendo" role="status" aria-label="O assistente está lendo"><i></i><i></i><i></i></div>`}
      ${opcoes.length > 0 && html`<div class="opcoes">${opcoes.map((o) => html`<button key=${o.id} onClick=${() => enviar({ caminho: "botao", corpo: { id: o.id }, texto: o.texto })}>${o.texto}</button>`)}</div>`}
      ${erro && !falhou && html`<p class="erro" role="alert">${erro}</p>`}
    </main>
    ${!falhou && html`<${Barra} cartao=${cartao} enviar=${enviar} enviando=${pendente?.estado === "enviando"} semAudio=${!autorizouAudio} />`}`;
}

function Tela() {
  const [cartao, setCartao] = useState(null);
  const [conversando, setConversando] = useState(false);
  const [erro, setErro] = useState("");

  const carregar = () => api(`/cartao/${encodeURIComponent(codigo)}`).then((c) => { setCartao({ ...c, ensaio: c.ensaio && location.hash === "#celular" }); setConversando(c.em_conversa); }).catch((e) => setErro(e.message));
  useEffect(() => { carregar(); }, []);

  useEffect(() => {
    if (!cartao?.ensaio || cartao.ativo) return;
    const timer = setInterval(carregar, 3000);
    return () => clearInterval(timer);
  }, [cartao?.ensaio, cartao?.ativo]);

  async function abrir(final) {
    if (voz.ligada) voz.falar(" ");                           // o celular só deixa falar depois de um toque
    setErro("");
    try {
      await api("/conversa/abrir", { codigo, final });
      setConversando(true);
    } catch (e) {
      setErro(e.message);
    }
  }

  if (!cartao) return html`<${Topo} /><main class="chegada">${erro && html`<h1>${erro}</h1><p>Se aparecer um sinal de alarme do cartão, não espere: vá à unidade indicada nele ou ligue 192.</p><a class="botao" href="/">Digitar o código</a>`}</main>`;
  if (cartao.ensaio && !cartao.ativo) return html`<${Topo} /><main class="chegada">
    <h1>Aguardando o cadastro da Dona Lúcia</h1><p>Na aba da UPA, clique em Mandar para a UBS. Esta página abre o cartão automaticamente.</p></main>`;
  return html`<${Topo} posto=${cartao.posto} />
    ${conversando ? html`<${Conversa} cartao=${cartao} recomecar=${() => { setConversando(false); carregar(); }} />` : html`<${Chegada} cartao=${cartao} abrir=${abrir} erro=${erro} />`}`;
}

render(html`<${Tela} />`, document.getElementById("tela"));
