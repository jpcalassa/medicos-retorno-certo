// Cartões para imprimir: o adesivo com o QR Code, que vai colado no cartão de acompanhamento da dengue.
import { html, render, useState, useEffect, api } from "./comum.js";

const POR_FOLHA = 10;
const emFolhas = (lista) => Array.from({ length: Math.ceil(lista.length / POR_FOLHA) }, (_, n) => lista.slice(n * POR_FOLHA, (n + 1) * POR_FOLHA));

const Frente = ({ c }) => html`<article class="cartao">
  <img class="qr" src=${`/qr/${c.codigo}.svg`} alt="" />
  <div><h2><img src="/web/icone.svg" alt="" /><span>Retorno<br />Certo</span></h2>
    <p class="convite">Aponte a câmera e conte como você está hoje.</p>
    <p class="codigo">${c.bonito}</p>
    <p class="fino">Apareceu um sinal de alarme? Não espere resposta: vá à unidade indicada no cartão ou ligue 192. Este adesivo não guarda seus dados. Cartão ${c.numero}.</p></div>
</article>`;

function Cartoes() {
  const [dados, setDados] = useState(null);
  useEffect(() => { api("/equipe/cartoes").then(setDados).catch(() => (location.href = "/entrar?para=/cartoes")); }, []);
  if (!dados) return null;
  const local = /localhost|127\.0\.0\.1/.test(dados.endereco);
  return html`
    <section class="instrucoes">
      <h1>Cartões para imprimir</h1>
      ${local ? html`<p class="erro">Não imprima ainda. Os QR Codes apontam para ${dados.endereco}, que só abre neste computador. Publique o sistema e defina o endereço público primeiro.</p>`
        : html`<p>Os QR Codes apontam para <b>${dados.endereco}</b>. Se esse endereço mudar, os cartões precisam ser impressos de novo.</p>`}
      <p>Imprima em A4, em tamanho real (100%), só a frente. Cada cartão serve para uma pessoa. Para ter mais cartões, mude a linha <b>cartoes</b> de unidades.yaml.</p>
      <div class="acoes"><button class="cheio" onClick=${() => print()}>Imprimir</button> <a class="botao" href="/">Voltar ao início</a></div>
    </section>
    ${emFolhas(dados.cartoes).map((folha, n) => html`
      <div class="folha" key=${"f" + n}>${folha.map((c) => html`<${Frente} key=${c.codigo} c=${c} />`)}</div>`)}`;
}

render(html`<${Cartoes} />`, document.getElementById("tela"));
