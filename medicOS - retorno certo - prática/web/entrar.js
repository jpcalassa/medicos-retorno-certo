// Entrada da equipe. Cada lugar tem a sua parte do sistema: UPA, UBS e agente comunitário (ACS).
// A pessoa escolhe o próprio nome, da lista de unidades.yaml, e digita o PIN da equipe.
import { html, render, useState, useEffect, api, Icone } from "./comum.js";

const PARTES = { upa: "da UPA", ubs: "da UBS", acs: "do ACS" };
const pedido = new URLSearchParams(location.search).get("para") || "";
// Só aceita voltar para uma parte da equipe ou para os cartões.
const destino = /^\/(upa|ubs|acs|cartoes)(#\/[\w/-]*)?$/.test(pedido) ? pedido : "/";
const lugar = destino.split(/[/#]/)[1];

function Entrar() {
  const [parte, setParte] = useState(PARTES[lugar] ? lugar : "");
  const [nomes, setNomes] = useState([]);
  const [id, setId] = useState("");
  const [pin, setPin] = useState("");
  const [erro, setErro] = useState("");

  useEffect(() => {
    if (!parte) return;
    api(`/entrar/nomes?lugar=${parte}`).then((r) => { setNomes(r.nomes); setId(r.nomes.length === 1 ? r.nomes[0].id : ""); }).catch((x) => setErro(x.message));
  }, [parte]);

  async function entrar(e) {
    e.preventDefault();
    try {
      await api("/entrar", { pin, id, lugar: parte });
      location.href = PARTES[lugar] ? destino : destino === "/" ? "/" + parte : destino;
    } catch (x) {
      setErro(x.message);
      setPin("");
    }
  }
  return html`<main class="entrar"><div>
    <a class="marca" href="/"><img src="/web/icone.svg" alt="" />Retorno Certo</a>
    <h1>Entrada ${PARTES[parte] || "da equipe"}</h1>
    <form onSubmit=${entrar}>
      ${!PARTES[lugar] && html`<label>Onde você trabalha<select value=${parte} onChange=${(e) => setParte(e.target.value)} required>
        <option value="">Escolha</option>${Object.entries(PARTES).map(([v, n]) => html`<option key=${v} value=${v}>${n.replace(/^d[ao] /, "")}</option>`)}</select></label>`}
      ${parte && html`<label>Quem é você<select value=${id} onChange=${(e) => setId(e.target.value)} required>
        <option value="">Escolha o seu nome</option>${nomes.map((x) => html`<option key=${x.id} value=${x.id}>${x.nome}, ${x.unidade}</option>`)}</select></label>`}
      <label>PIN da equipe<input type="password" inputmode="numeric" autocomplete="off" value=${pin} onInput=${(e) => setPin(e.target.value)} required /></label>
      <button class="cheio" disabled=${!id}><${Icone} nome="pessoa" /> Entrar</button>
    </form>
    ${erro && html`<p class="erro" role="alert">${erro}</p>`}
    <p>Tudo o que você fizer fica registrado com o seu nome. Cada pessoa só entra na parte do seu trabalho.</p>
  </div></main>`;
}

render(html`<${Entrar} />`, document.getElementById("tela"));
