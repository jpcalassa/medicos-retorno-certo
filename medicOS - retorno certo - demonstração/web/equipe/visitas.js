// Tarefas do agente comunitário. Ele recebe só o necessário: quem, onde, telefone e o que fazer. O relato e os exames ficam com a enfermagem.
import { html, useState, api, Icone } from "../comum.js";
import { Escolhas } from "./formularios.js";

export function Visitas({ visitas, buscar }) {
  if (!visitas) return null;
  return html`<main class="pagina">
    <header><h1>Visitas domiciliares pendentes</h1><p>O agente comunitário de saúde (ACS) visita em casa quem não respondeu ao assistente ou recebeu um pedido de visita da UBS.</p></header>
    ${visitas.map((v) => html`<${Visita} key=${v.id} v=${v} buscar=${buscar} />`)}
    ${!visitas.length && html`<p class="vazio">Nenhuma visita pendente.</p>`}
  </main>`;
}

function Visita({ v, buscar }) {
  const [nota, setNota] = useState("");
  const [desfecho, setDesfecho] = useState("");
  const [erro, setErro] = useState("");
  const precisa = desfecho === "visita_precisa";
  async function concluir(e) {
    e.preventDefault();
    try {
      await api(`/equipe/visita/${v.id}`, { desfecho, justificativa: nota, retorno: !precisa && v.novo_retorno ? v.novo_retorno.quando : null });
      buscar();
    } catch (x) { setErro(x.message); }
  }
  return html`<section class="quadro visita">
    <h2>${v.nome}</h2>
    <p>${v.endereco || "Endereço não informado"}. Telefone ${v.telefone}.</p>
    <p class="motivo">${v.pedido.map((m) => m.replace(/\.?$/, ".")).join(" ")}</p>
    <p>Pergunte se apareceu algum destes sinais de perigo: dor forte na barriga, vômitos, sangramento, tontura ao levantar, pouco xixi, falta de ar, suor frio, agitação ou muito sono. Se apareceu, ajude a pessoa a ir à UPA ou ligue 192.</p>
    <form class="formulario" onSubmit=${concluir}>
      <div><label>Como a pessoa está?</label><${Escolhas} opcoes=${[["visita_feita", "Sem sinais de perigo"], ["visita_precisa", "Precisa da equipe"]]} valor=${desfecho} mudar=${setDesfecho} />
        <p class="ajuda">${precisa ? "A UBS recebe um alerta de urgência com o que você escrever." : "Na dúvida, ou se não encontrou a pessoa, escolha “Precisa da equipe”."}</p></div>
      ${v.novo_retorno && !precisa && html`<p><b>Retorno a marcar.</b> Ao registrar a visita, o novo horário será <b>${v.novo_retorno.falado}</b>, na UBS. Avise a pessoa.</p>`}
      <label>O que você encontrou<textarea rows="2" value=${nota} onInput=${(e) => setNota(e.target.value)} minlength="5" maxlength="1000" required></textarea></label>
      ${erro && html`<p class="erro" role="alert">${erro}</p>`}
      <div><button class="cheio" disabled=${!desfecho}><${Icone} nome="certo" /> Registrar visita</button></div>
    </form>
  </section>`;
}
