// Telas da equipe. Cada lugar tem a sua parte do sistema, com endereço e menu próprios: /upa (saída e chegada),
// /ubs (a fila da enfermagem) e /acs (as visitas do agente comunitário). A pessoa com dengue usa o cartão.
// Cada tela fica em um arquivo da pasta equipe.
import { html, render, useState, useEffect, useRef, api, useBusca, trabalharEm, Icone, faz } from "./comum.js";
import { Fila, Legenda } from "./equipe/fila.js";
import { Ficha } from "./equipe/ficha.js";
import { Saida, Chegada } from "./equipe/saida.js";
import { Visitas } from "./equipe/visitas.js";
import { Controle } from "./equipe/controle.js";

const LUGAR = location.pathname.split("/")[1];                  // a parte: upa, ubs ou acs
// Cada tela busca só o que é dela. O servidor confere o perfil e barra o resto.
const TELAS = [
  { id: "saida", nome: "Saída da UPA", lugar: "upa", busca: "/equipe/agora" },
  { id: "chegada", nome: "Chegada à UPA", lugar: "upa", busca: "/equipe/chegada" },
  { id: "fila", nome: "Fila da UBS", lugar: "ubs", busca: "/equipe/fila" },
  { id: "visitas", nome: "Visitas do ACS", lugar: "acs", busca: "/equipe/visitas" },
].filter((t) => t.lugar === LUGAR);
document.title = `Retorno Certo: ${LUGAR.toUpperCase()}`;
trabalharEm(LUGAR);
const entrar = () => { location.href = "/entrar?para=" + encodeURIComponent(location.pathname + location.hash); };
let menu = null;                                                // o último relógio e as últimas contagens: a barra não pisca ao trocar de tela

/** "#/pessoa/3" vira ["pessoa", "3"] */
function useCaminho() {
  const ler = () => location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  const [caminho, setCaminho] = useState(ler);
  useEffect(() => {
    const mudou = () => setCaminho(ler());
    addEventListener("hashchange", mudou);
    mudou(); // o endereço pode ter mudado enquanto a tela carregava
    return () => removeEventListener("hashchange", mudou);
  }, []);
  return caminho;
}

/** Toque curto quando chega um alerta amarelo ou vermelho. Não depende de arquivo de som. */
function tocar() {
  try {
    const som = new AudioContext();
    [880, 1175].forEach((nota, n) => {
      const o = som.createOscillator(), volume = som.createGain(), inicio = som.currentTime + n * 0.18;
      o.frequency.value = nota;
      volume.gain.setValueAtTime(0.25, inicio);
      volume.gain.exponentialRampToValueAtTime(0.001, inicio + 0.35);
      o.connect(volume).connect(som.destination);
      o.start(inicio);
      o.stop(inicio + 0.4);
    });
  } catch { /* sem som, o aviso continua na tela */ }
}

function Equipe() {
  const [sistema, setSistema] = useState(null);
  const [historia, setHistoria] = useState(0);                 // muda a cada cena, para todas as telas começarem limpas
  const [nome = "", id] = useCaminho();
  useEffect(() => {
    const buscar = () => api("/equipe/eu").then(setSistema).catch((e) => (e.codigo === 401 ? entrar() : setTimeout(buscar, 2000)));
    buscar();
  }, []);
  if (!sistema) return null;

  // Quem entrou por outra parte precisa entrar nesta. Na demonstração, um PIN só abre as três, e vem uma pessoa de cada.
  const pessoa = sistema.pessoas.find((p) => p.lugar === LUGAR);
  if (!pessoa) { entrar(); return null; }
  const tela = TELAS.find((t) => t.id === (nome === "pessoa" ? "fila" : nome)) || TELAS[0];
  // Uma cena de outra parte só muda o relógio: a tela continua nesta parte.
  const irPara = (proxima) => { if (TELAS.some((t) => t.id === proxima)) location.hash = "#/" + proxima; setHistoria((h) => h + 1); };
  return html`<${Dentro} key=${historia} eu=${{ ...sistema, ...pessoa }} telas=${TELAS} tela=${tela} id=${id} irPara=${irPara} />`;
}

function Dentro({ eu, telas, tela, id, irPara }) {
  const [dados, erro, buscar] = useBusca(tela.busca, 2.5);
  const urgentes = useRef(null);
  const naFila = dados?.pessoas || [];
  if (dados) menu = dados;
  const { agora, contagem } = menu || { agora: eu.agora, contagem: {} };

  useEffect(() => { if (erro?.codigo === 401) entrar(); }, [erro]);
  useEffect(() => {
    if (!dados?.pessoas) return;
    const esperando = naFila.filter((p) => ["amarelo", "vermelho"].includes(p.alerta?.cor) && !p.alerta.assumido_em).map((p) => p.alerta.id);
    if (urgentes.current && esperando.some((a) => !urgentes.current.includes(a))) tocar();
    urgentes.current = esperando;
  }, [dados]);

  return html`
    <header class="cabeca">
      <a class="marca" href="/" aria-label="Ir para a página inicial"><img src="/web/icone.svg" alt="" /><span>Retorno Certo</span></a>
      <nav>${telas.map((t) => html`<a key=${t.id} href=${"#/" + t.id} aria-current=${t === tela ? "page" : null}>${t.nome}${contagem[t.id] > 0 && html`<b>${contagem[t.id]}</b>`}</a>`)}</nav>
      <${Controle} eu=${eu} agora=${agora} buscar=${buscar} irPara=${irPara} />
    </header>
    ${naFila.filter((p) => p.alerta?.passou_em && !p.alerta.assumido_em).map((p) => html`<div class="faixa chamada" key=${p.id} role="alert"><${Icone} nome="alerta" />
      ${p.alerta.dono}, o alerta de ${p.nome} passou para você. Está esperando ${faz(p.alerta.desde, agora)}. <a href=${`#/pessoa/${p.id}`}>Abrir</a></div>`)}
    ${dados?.abre && html`<div class="faixa"><${Icone} nome="relogio" /> A UBS está fechada e abre ${dados.abre}. Quem escreve agora recebe a orientação de procurar a UPA.</div>`}
    ${!eu.ia_ligada && html`<div class="faixa">A IA está desligada: os relatos são lidos só por uma lista de palavras. Leia as conversas.</div>`}
    ${erro && erro.codigo !== 401 && html`<div class="faixa chamada" role="alert">${erro.message}</div>`}
    ${tela.id === "saida" ? html`<${Saida} key=${id} eu=${eu} codigo=${id} agora=${agora} />`
      : tela.id === "visitas" ? html`<${Visitas} visitas=${dados?.visitas} buscar=${buscar} />`
      : tela.id === "chegada" ? html`<${Chegada} lista=${dados?.a_caminho} agora=${agora} buscar=${buscar} />`
      : html`<div class="mesa ${id ? "com-ficha" : ""}">
          <${Fila} pessoas=${dados?.pessoas} agora=${agora} aberta=${+id} />
          <div class="lado">${id ? html`<${Ficha} key=${id} id=${id} eu=${eu} atualizarFila=${buscar} />` : html`<${Legenda} voltaram=${dados?.voltaram} />`}<${Rodape} /></div>
        </div>`}
    ${tela.id !== "fila" && html`<${Rodape} />`}`;
}

const Rodape = () => html`<p class="prototipo rodape">Protótipo sem validação clínica. Pessoas e datas fictícias. <a href="/ia">O que a inteligência artificial faz aqui</a></p>`;

render(html`<${Equipe} />`, document.getElementById("tela"));
