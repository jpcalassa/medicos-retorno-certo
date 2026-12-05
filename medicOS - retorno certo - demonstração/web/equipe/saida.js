// As duas telas da UPA. Na saída, o cadastro cabe em uma tela: a IA pode preencher a avaliação a partir de um ditado,
// mas nome, telefone e grupo são sempre do profissional. Depois, a pessoa manda o primeiro áudio com a enfermagem ao lado.
// Na chegada, o resumo da UBS já está esperando.
import { html, useState, useEffect, useRef, api, useBusca, Icone, gravar, podeGravar, ouvirPeloNavegador, comAudio, faz, maiuscula, minusculas } from "../comum.js";

export function Saida({ eu, codigo, agora }) {
  const [pronto, setPronto] = useState(null);
  if (!pronto) return html`<${Cadastro} eu=${eu} codigo=${codigo} agora=${agora} aoSalvar=${setPronto} />`;
  return html`<${PrimeiroAudio} pronto=${pronto} outra=${() => { location.hash = "#/saida"; setPronto(null); }} />`;
}

/** Os passos se marcam sozinhos, conforme a pessoa avança no celular dela. */
function PrimeiroAudio({ pronto, outra }) {
  const [passos] = useBusca(`/equipe/saida/${pronto.id}`, 1.5);
  const { abriu, assistente, falou, alarme } = passos || {};
  const lista = [
    ["Aponta a câmera para o QR Code e digita os 4 últimos números do telefone", abriu],
    ["Toca em Pode", assistente === "aceitou"],
    ["Conta como está por áudio ou texto", falou],
  ];
  return html`<main class="pagina">
    <header><h1>${falou ? "Primeiro relato recebido" : "Primeiro relato antes da saída"}</h1></header>
    ${alarme && html`<p class="aviso-caixa alarme" role="alert"><b>Há um alerta de urgência ou emergência na ficha.</b> Reavalie a pessoa antes da alta.</p>`}
    <section class="quadro pronto">
      <img src=${`/qr/${pronto.codigo}.svg`} alt="QR Code do cartão" />
      <div>
        <p><b>${pronto.nome}</b> já está na fila da ${pronto.posto}. Retorno: ${pronto.retorno}.</p>
        <p>No celular, a pessoa:</p>
        <ol class="passos">${lista.map(([texto, feito]) => html`<li key=${texto} class=${feito ? "feito" : ""}>${texto}</li>`)}</ol>
        ${["recusou", "parou"].includes(assistente) && html`<p><b>A pessoa não quis o assistente.</b> A UBS vai acompanhar por telefone ou visita.</p>`}
        <button class=${falou ? "cheio" : ""} onClick=${outra}>Cadastrar outra pessoa</button>
      </div>
    </section></main>`;
}

/** A data de n dias antes de agora, como o campo de data pede: "2026-12-02". */
const diasAtras = (agora, n) => {
  const dia = new Date(agora.slice(0, 10) + "T12:00:00Z");
  dia.setUTCDate(dia.getUTCDate() - n);
  return dia.toISOString().slice(0, 10);
};

const VAZIO = { codigo: "", nome: "", telefone: "", endereco: "", idade: "", inicio_sintomas: "", condicoes: [], grupo: "", hematocrito: "", plaquetas: "", posto_id: "", retorno: "", autorizou: false };

function Cadastro({ eu, codigo, agora, aoSalvar }) {
  const [c, setC] = useState({ ...VAZIO, codigo: codigo || "", posto_id: eu.postos[0].id });
  const [daIa, setDaIa] = useState({});                        // campo: trecho do ditado que sustenta
  const [cartoes, setCartoes] = useState([]);
  const [todasAsCondicoes, setTodasAsCondicoes] = useState(false);
  const [retornoManual, setRetornoManual] = useState(false);
  const [erro, setErro] = useState("");
  const ensaio = Boolean(eu.celular);                          // na demonstração, o cartão 1 em branco já vem com a Dona Lúcia
  useEffect(() => {
    let ativo = true;
    api("/equipe/cartoes").then(({ cartoes }) => {
      if (!ativo) return;
      setCartoes(cartoes);
      const primeiro = cartoes.find((item) => item.numero === 1 && item.em_branco);
      if (ensaio && primeiro && (!codigo || codigo.replace("-", "") === primeiro.codigo)) {
        setC((anterior) => anterior.nome || anterior.telefone ? anterior : {
          ...anterior, codigo: primeiro.bonito, nome: "Lúcia Andrade", telefone: "(62) 90000-0001",
          endereco: "Rua das Acácias, 120", idade: "68", inicio_sintomas: diasAtras(agora, 3),
          condicoes: ["hipertensao"], grupo: "B", hematocrito: "38", plaquetas: "165000",
        });
      }
    }).catch(() => {});
    return () => { ativo = false; };
  }, [ensaio, codigo]);

  function mudar(nome, valor) {
    if (nome === "retorno") setRetornoManual(true);
    setDaIa((d) => ({ ...d, [nome]: undefined }));              // o profissional conferiu este campo
    setC((x) => ({ ...x, [nome]: valor }));
  }
  const campo = (nome) => ({ value: c[nome], class: daIa[nome] ? "da-ia" : "", onInput: (e) => mudar(nome, e.target.value) });
  const Ouviu = ({ nome }) => daIa[nome] && html`<small>Ouviu: “${daIa[nome]}”</small>`;

  // Sugere o retorno. Mudou o grupo, o primeiro dia de sintomas ou o posto: a data anterior não vale mais, nem a escolhida à mão.
  useEffect(() => {
    if (!c.grupo || !c.inicio_sintomas) return;
    let vale = true;                                            // se o grupo mudar de novo, ignora a resposta atrasada
    setRetornoManual(false);
    setC((x) => ({ ...x, retorno: "" }));
    api(`/equipe/retorno-sugerido?grupo=${c.grupo}&inicio=${c.inicio_sintomas}&posto=${c.posto_id}`).then((r) => vale && setC((x) => ({ ...x, retorno: r.retorno.slice(0, 16) }))).catch(() => {});
    return () => { vale = false; };
  }, [c.grupo, c.inicio_sintomas, c.posto_id]);

  function receberDitado({ ficha }) {
    const novos = {};
    for (const nome of ["idade", "inicio_sintomas", "hematocrito", "plaquetas"]) if (ficha[nome] !== null) novos[nome] = String(ficha[nome]).replace(".", ",");
    if (ficha.condicoes.length) novos.condicoes = ficha.condicoes;
    const trechos = Object.fromEntries(ficha.trechos.map((t) => [t.campo, t.texto]));
    setC((x) => ({ ...x, ...novos }));
    setDaIa(Object.fromEntries(Object.keys(novos).map((n) => [n, trechos[n] || "sem trecho"])));
  }

  async function salvar(e) {
    e.preventDefault();
    setErro("");
    if (!c.grupo) return setErro("Escolha o grupo.");
    try {
      const salvo = await api("/equipe/saida", { ...c, idade: +c.idade, hematocrito: c.hematocrito ? +c.hematocrito.replace(",", ".") : null, plaquetas: c.plaquetas ? +c.plaquetas.replace(/\D/g, "") : null });
      aoSalvar({ ...salvo, nome: c.nome });
    } catch (x) {
      setErro(x.message);
    }
  }

  const codigoLimpo = c.codigo.replace(/[^a-z0-9]/gi, "").toUpperCase();
  const cartao = cartoes.find((x) => x.codigo === codigoLimpo);
  const cartaoErrado = codigoLimpo.length < 8 || !cartoes.length ? "" : !cartao ? "Não encontrei este cartão." : cartao.em_branco ? "" : "Este cartão já está em uso. Escolha outro.";
  const risco = [...eu.condicoes.filter((x) => c.condicoes.includes(x.id)).map((x) => minusculas(x.nome)), ...(+c.idade >= eu.idade_de_risco ? [`${c.idade} anos`] : [])];

  return html`<main class="pagina">
    <header><h1>Saída da UPA</h1><p>Para quem ${eu.grupos.length === 1 && `é do ${eu.grupos[0].nome} e `}vai para casa com suspeita de dengue.</p></header>
    <form class="quadro cadastro" onSubmit=${salvar}>
      <h2>Quem é a pessoa</h2>
      <div class="campos">
        <label>Cartão<input ...${campo("codigo")} list="cartoes" placeholder="ABCD-2345" autocomplete="off" required />
          <small class=${cartaoErrado ? "erro" : ""}>${cartaoErrado || (cartao ? `Cartão ${cartao.numero}, em branco` : "Escolha na lista ou digite")}</small></label>
        <datalist id="cartoes">${cartoes.filter((x) => x.em_branco).map((x) => html`<option key=${x.codigo} value=${x.bonito}>Cartão ${x.numero}</option>`)}</datalist>
        <label>Nome<input ...${campo("nome")} autocomplete="off" required minlength="2" maxlength="80" /></label>
        <label>Telefone<input ...${campo("telefone")} type="tel" autocomplete="off" placeholder="(62) 90000-0000" required maxlength="20" /></label>
        <label>Endereço<input ...${campo("endereco")} autocomplete="off" maxlength="120" /><small>Para a visita do agente</small></label>
      </div>

      <div class="titulo"><h2>Avaliação</h2><${Ditado} ensaio=${ensaio} eu=${eu} receber=${receberDitado} /></div>
      <div class="campos">
        <label>Idade<input ...${campo("idade")} inputmode="numeric" pattern="[0-9]{1,3}" required /><${Ouviu} nome="idade" /></label>
        <label>Primeiro dia de sintomas<input ...${campo("inicio_sintomas")} type="date" max=${agora.slice(0, 10)} required /><${Ouviu} nome="inicio_sintomas" /></label>
        <label>Hematócrito (%)<input ...${campo("hematocrito")} inputmode="decimal" /><${Ouviu} nome="hematocrito" /></label>
        <label>Plaquetas (por mm³)<input ...${campo("plaquetas")} inputmode="numeric" /><${Ouviu} nome="plaquetas" /></label>
        <div class="condicoes"><b>Condições de risco</b>
          ${eu.condicoes.filter((x) => todasAsCondicoes || c.condicoes.includes(x.id)).map((x) => html`<button type="button" key=${x.id} aria-pressed=${c.condicoes.includes(x.id)}
            onClick=${() => mudar("condicoes", c.condicoes.includes(x.id) ? c.condicoes.filter((y) => y !== x.id) : [...c.condicoes, x.id])}>${x.nome}</button>`)}
          ${!todasAsCondicoes && html`<button type="button" class="leve" onClick=${() => setTodasAsCondicoes(true)}>${c.condicoes.length ? "Mudar" : "Marcar"}</button>`}
          <${Ouviu} nome="condicoes" /></div>
      </div>

      <h2>Grupo, retorno e consentimento</h2>
      <div class="grupos">${eu.grupos.map((g) => html`<button type="button" key=${g.id} aria-pressed=${c.grupo === g.id} onClick=${() => mudar("grupo", g.id)}>
            <b>${g.nome}</b><span>${g.descricao}</span><span>Volta: ${minusculas(g.retorno)}</span></button>`)}</div>
      <div class="fim">
        <div class="retorno">
          ${c.grupo === "A" && risco.length > 0 && html`<p class="aviso-caixa">Com ${risco.join(" e ")}, o manual do Ministério da Saúde (p. 27) costuma indicar o Grupo B. A decisão é sua.</p>`}
          ${eu.postos.length > 1 && html`<label>UBS<select ...${campo("posto_id")}>${eu.postos.map((x) => html`<option key=${x.id} value=${x.id}>${x.nome}</option>`)}</select></label>`}
          <label>Retorno à UBS<input ...${campo("retorno")} type="datetime-local" min=${agora.slice(0, 16)} required />
            <small>${retornoManual ? "Escolhido por você" : c.retorno ? `Sugerido para o Grupo ${c.grupo}` : "Depende do grupo e dos sintomas"}</small></label>
        </div>
        <div class="consentimento">
          <p><b>Leia para a pessoa:</b> “${eu.consentimento}”</p>
          <div><label class="confirmar"><input type="checkbox" checked=${c.autorizou} onChange=${(e) => mudar("autorizou", e.target.checked)} required /> Li o texto, e a pessoa concordou.</label>
            <button class="cheio" disabled=${Boolean(cartaoErrado)}><${Icone} nome="enviar" /> Mandar para a UBS</button></div>
        </div>
      </div>
      ${erro && html`<p class="erro" role="alert">${erro}</p>`}
    </form>
  </main>`;
}

function Ditado({ eu, receber, ensaio }) {
  const [estado, setEstado] = useState("parado");               // parado, gravando, lendo ou pronto
  const [aviso, setAviso] = useState("");
  const gravacao = useRef(null);
  if (!eu.ia_ligada) return null;
  const peloNavegador = !eu.voz_ligada;

  async function comecar() {
    setAviso("");
    try {
      gravacao.current = peloNavegador ? ouvirPeloNavegador(() => {}) : podeGravar() && (await gravar());
      if (!gravacao.current) return setAviso("Este navegador não grava áudio. Preencha à mão.");
      setEstado("gravando");
    } catch { setAviso("O microfone está bloqueado. Libere o microfone ou preencha à mão."); }
  }
  async function terminar() {
    setEstado("lendo");
    try {
      const dito = await gravacao.current.parar();
      const r = await (peloNavegador ? api(`/equipe/ditado?texto=${encodeURIComponent(dito)}`, {}) : api("/equipe/ditado", comAudio(dito)));
      if (r.ficha) receber(r); else setAviso(`Ouvi “${r.texto}”, mas não consegui preencher. ${r.erro}`);
      setEstado(r.ficha ? "pronto" : "parado");
    } catch (e) { setAviso(e.message); setEstado("parado"); }
  }

  async function exemplo() {
    setEstado("lendo"); setAviso("");
    try {
      const texto = "68 anos, hipertensão, sintomas há três dias, hematócrito 38%, plaquetas 165 mil.";
      const r = await api(`/equipe/ditado?texto=${encodeURIComponent(texto)}`, {});
      if (!r.ficha) throw new Error(r.erro);
      receber(r); setEstado("pronto");
    } catch (e) { setAviso(e.message); setEstado("parado"); }
  }

  return html`<div class="ditado">
    ${ensaio && html`<button type="button" disabled=${estado === "lendo" || estado === "gravando"} onClick=${exemplo}>Usar o ditado de exemplo</button>`}
    ${estado === "gravando" ? html`<button type="button" class="perigo" onClick=${terminar}><${Icone} nome="certo" /> Terminei de ditar</button>`
      : html`<button type="button" disabled=${estado === "lendo"} onClick=${comecar}><${Icone} nome="microfone" /> ${estado === "lendo" ? "Lendo…" : "Ditar"}</button>`}
    <span class=${aviso ? "erro" : "ajuda"} role=${aviso ? "alert" : null}>${aviso || (estado === "pronto" ? "A IA preencheu os campos em amarelo. Confira cada um."
      : "Dite idade, início dos sintomas, condições e exames. Não dite o nome.")}</span>
  </div>`;
}

export function Chegada({ lista, agora, buscar }) {
  if (!lista) return null;
  return html`<main class="pagina">
    <header><h1>Chegada à UPA</h1><p>Quem a UBS encaminhou. O resumo chega antes da pessoa.</p></header>
    ${lista.map((e) => {
      const [motivo, ...resumo] = e.resumo.split("\n");
      return html`<section class="quadro chegada" key=${e.id}>
        <h2>${e.nome} <small>${maiuscula(faz(e.quando, agora))}</small></h2>
        <p class="motivo">${motivo}</p>
        ${resumo.map((linha) => html`<p key=${linha}>${linha}</p>`)}
        <div class="acoes"><button class="cheio" onClick=${() => api(`/equipe/encaminhamento/${e.id}/chegou`, {}).then(buscar)}><${Icone} nome="certo" /> Chegou</button>
          <a class="botao" href=${"tel:" + e.telefone.replace(/\D/g, "")}><${Icone} nome="telefone" /> Não chegou? Ligar ${e.telefone}</a></div>
      </section>`;
    })}
    ${!lista.length && html`<p class="vazio">Ninguém a caminho agora.</p>`}
  </main>`;
}
