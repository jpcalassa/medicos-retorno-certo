// Cartões para imprimir: o adesivo com o QR Code e, no verso, a frase do personagem para quem quiser testar.
import { html, render, useState, useEffect, api } from "./comum.js";

const POR_FOLHA = 10;
const emFolhas = (lista) => Array.from({ length: Math.ceil(lista.length / POR_FOLHA) }, (_, n) => lista.slice(n * POR_FOLHA, (n + 1) * POR_FOLHA));
// Na impressão frente e verso, a coluna da direita fica atrás da coluna da esquerda.
const trocarColunas = (folha) => folha.flatMap((_, n) => (n % 2 ? [] : [folha[n + 1] || null, folha[n]]));

const Frente = ({ c }) => html`<article class="cartao">
  <img class="qr" src=${`/qr/${c.codigo}.svg`} alt="" />
  <div><h2><img src="/web/icone.svg" alt="" /><span>Retorno<br />Certo</span></h2>
    <p class="convite">Aponte a câmera e conte como você está hoje.</p>
    <p class="codigo">${c.bonito}</p>
    <p class="fino">Apareceu um sinal de alarme? Não espere resposta: vá à unidade indicada no cartão ou ligue 192. Este adesivo não guarda seus dados. Protótipo, cartão ${c.numero}.</p></div>
</article>`;

const Verso = ({ c }) => {
  if (!c) return html`<span></span>`;
  const [nome, frase] = c.personagem;
  return html`<article class="cartao verso">
    ${nome ? html`<b>Cartão ${c.numero}. Personagem: ${nome}</b>${frase ? html`<span>Leia o QR Code, digite <b>${c.final}</b> e diga:</span><q>${frase}</q>` : html`<span>Na história, esta pessoa não responde. O agente comunitário vai até a casa.</span>`}`
      : html`<b>Cartão ${c.numero}. Em branco</b><span>Para cadastrar uma pessoa fictícia na saída da UPA.</span>`}
    <span class="fino">Use só dados inventados.</span></article>`;
};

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
      <p>Imprima em A4, em tamanho real (100%), frente e verso, virando pela borda longa. O cartão 1 é o da Dona Lúcia. Os cartões 2 a 5 trazem falas de teste. O cartão 6 representa quem não respondeu. Do 7 ao 10, ficam em branco.</p>
      <div class="acoes"><button class="cheio" onClick=${() => print()}>Imprimir</button> <a class="botao" href="/">Voltar ao início</a></div>
    </section>
    ${emFolhas(dados.cartoes).map((folha, n) => html`
      <div class="folha" key=${"f" + n}>${folha.map((c) => html`<${Frente} key=${c.codigo} c=${c} />`)}</div>
      <div class="folha" key=${"v" + n}>${trocarColunas(folha).map((c, i) => html`<${Verso} key=${i} c=${c} />`)}</div>`)}`;
}

render(html`<${Cartoes} />`, document.getElementById("tela"));
