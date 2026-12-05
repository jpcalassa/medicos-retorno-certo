// Canto de cima: quem está na tela. Ao abrir, os controles da demonstração.
import { html, useState, useRef, api } from "../comum.js";

export function Controle({ eu, buscar, irPara }) {
  const caixa = useRef(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");

  async function usarDemonstracao(caminho, corpo) {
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
  async function recomecar() {
    if (!confirm("Isso apaga os cadastros e as conversas de teste e recomeça a história. Continuar?")) return;
    if (await usarDemonstracao("recomecar", {})) irPara("");
  }
  async function sair() { await api("/sair", {}); location.href = "/entrar?para=" + location.pathname; }

  return html`<details class="controle" ref=${caixa}>
    <summary><span><b>${eu.nome}</b>, ${eu.unidade}</span></summary>
    <div class="painel">
      ${eu.celular && html`
        <button class="cheio" disabled=${ocupado} onClick=${recomecar}>Recomeçar a demonstração</button>
        <h2>Sem o celular por perto</h2>
        <button onClick=${() => open(eu.celular, "celular", "width=400,height=780")}>Abrir o celular da Dona Lúcia</button>
        <a href="/cartoes">Imprimir os cartões</a>`}
      ${erro && html`<p class="erro" role="alert">${erro}</p>`}
      <button class="leve" onClick=${sair}>Sair</button>
    </div>
  </details>`;
}
