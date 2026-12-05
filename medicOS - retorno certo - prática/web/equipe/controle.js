// Canto de cima: quem está na tela, a data e a hora. Ao abrir, o botão de sair.
import { html, api, Icone, dia, diaDaSemana, hora, maiuscula } from "../comum.js";

export function Controle({ eu, agora }) {
  async function sair() { await api("/sair", {}); location.href = "/entrar?para=" + location.pathname; }
  return html`<details class="controle">
    <summary><span><b>${eu.nome}</b>, ${eu.unidade}</span><small><${Icone} nome="relogio" />${maiuscula(diaDaSemana(agora))}, ${dia(agora)}, ${hora(agora)}</small></summary>
    <div class="painel">
      <a href="/cartoes">Imprimir os cartões</a>
      <button class="leve" onClick=${sair}>Sair</button>
    </div>
  </details>`;
}
