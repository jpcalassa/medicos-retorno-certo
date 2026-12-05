// Entrada da equipe, com o PIN. Cada lugar tem a sua parte do sistema: UPA, UBS e agente comunitário (ACS).
import { html, render, useState, api, Icone } from "./comum.js";

const PARTES = { upa: "da UPA", ubs: "da UBS", acs: "do ACS" };
const pedido = new URLSearchParams(location.search).get("para") || "";
// Só aceita voltar para uma parte da equipe ou para os cartões.
const destino = /^\/(upa|ubs|acs|cartoes|celular)(#\/[\w/-]*)?$/.test(pedido) ? pedido : "/";
const lugar = destino.split(/[/#]/)[1];

function Entrar() {
  const [pin, setPin] = useState("");
  const [erro, setErro] = useState("");

  async function entrar(e) {
    e.preventDefault();
    try {
      await api("/entrar", PARTES[lugar] ? { pin, lugar } : { pin });
      location.href = destino;
    } catch (x) {
      setErro(x.message);
      setPin("");
    }
  }
  return html`<main class="entrar"><div>
    <a class="marca" href="/"><img src="/web/icone.svg" alt="" />Retorno Certo</a>
    <h1>Entrada ${PARTES[lugar] || "da equipe"}</h1>
    <form onSubmit=${entrar}>
      <label>PIN da equipe<input type="password" inputmode="numeric" autocomplete="off" value=${pin} onInput=${(e) => setPin(e.target.value)} autofocus required /></label>
      <button class="cheio"><${Icone} nome="pessoa" /> Entrar</button>
    </form>
    ${erro && html`<p class="erro" role="alert">${erro}</p>`}
    <p>Nesta demonstração, o mesmo PIN abre as partes da UPA, da UBS e do agente comunitário (ACS). Em uso real, cada pessoa teria o próprio acesso e só veria a parte do seu trabalho.</p>
  </div></main>`;
}

render(html`<${Entrar} />`, document.getElementById("tela"));
