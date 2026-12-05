// Canto de cima: quem está na tela e que horas são na história. Ao abrir, os controles da demonstração.
import { html, useState, useRef, api, Icone, dia, diaDaSemana, hora, maiuscula } from "../comum.js";

export function Controle({ eu, agora, buscar, irPara }) {
  const caixa = useRef(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");

  async function mudarRelogio(caminho, corpo) {
    setOcupado(true);
    setErro("");
    try {
      await api("/equipe/demonstracao/" + caminho, corpo);
      caixa.current.open = false;
      buscar();
      return true;
    } catch (e) {
      setErro(e.message);
    } finally {
      setOcupado(false);
    }
  }
  async function abrirCena(cena) {
    const recomeca = agora > cena.quando;
    if (recomeca && !confirm("Isso apaga os cadastros e as conversas de teste e recomeça a história. Continuar?")) return;
    if (await mudarRelogio("cena", { id: cena.id })) irPara(cena.tela);
  }
  async function sair() { await api("/sair", {}); location.href = "/entrar?para=" + location.pathname; }

  return html`<details class="controle" ref=${caixa}>
    <summary><span><b>${eu.nome}</b>, ${eu.unidade}</span><small><${Icone} nome="relogio" />${maiuscula(diaDaSemana(agora))}, ${dia(agora)}, ${hora(agora)}</small></summary>
    <div class="painel">
      ${eu.cenas.length > 0 && html`
        <h2>Ir para a cena</h2>
        ${eu.cenas.map((c) => html`<button key=${c.id} class="cheio" disabled=${ocupado} onClick=${() => abrirCena(c)}>${c.nome}</button>`)}
        <h2>Adiantar o relógio</h2>
        <div class="trio">${[[15, "15 min"], [120, "2 horas"], [720, "12 horas"]].map(([minutos, nome]) => html`<button key=${minutos} disabled=${ocupado} onClick=${() => mudarRelogio("avancar", { minutos })}>${nome}</button>`)}</div>
        <h2>Sem o celular por perto</h2>
        <button onClick=${() => open(eu.celular, "celular", "width=400,height=780")}>Abrir o celular da Dona Lúcia</button>
        <a href="/cartoes">Imprimir os cartões</a>`}
      ${erro && html`<p class="erro" role="alert">${erro}</p>`}
      <button class="leve" onClick=${sair}>Sair</button>
    </div>
  </details>`;
}
