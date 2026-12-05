// Formulários da ficha. Toda decisão pede um motivo por escrito, que vai para o histórico.
import { html, useState, useEffect, api, maiuscula } from "../comum.js";

export function Escolhas({ opcoes, valor, mudar }) {
  return html`<div class="opcoes-curtas">${opcoes.map(([v, nome]) => html`<button type="button" key=${v} aria-pressed=${valor === v} onClick=${() => mudar(v)}>${nome}</button>`)}</div>`;
}

export function FormDecidir({ x, enviar }) {
  const [desfecho, setDesfecho] = useState("");
  const [justificativa, setJustificativa] = useState("");
  const [certo, setCerto] = useState("");
  const [retorno, setRetorno] = useState(x.proximo_horario.slice(0, 16));                 // primeiro horário livre do posto
  const leuComIa = x.leituras.some((l) => l.leitor !== "palavras");
  const oQueAcontece = {
    urgencia: `A pessoa recebe a mensagem para ir à ${x.urgencia.nome}, e o resumo chega lá antes dela.`,
    retorno: "A pessoa recebe o dia e a hora na conversa.",
    visita: "O agente comunitário recebe só o nome, o endereço, o telefone e o que você escrever abaixo.",
    plano: "O alerta sai da fila, e o assistente continua perguntando todo dia.",
    encerrado: "O assistente para de mandar mensagens.",
  };
  return html`<form class="formulario" onSubmit=${(e) => { e.preventDefault(); enviar({ desfecho, justificativa, resumo_certo: certo, retorno: desfecho === "retorno" ? retorno : null }); }}>
    <div><label>O que a pessoa deve fazer?</label><${Escolhas} opcoes=${Object.entries(x.decisoes)} valor=${desfecho} mudar=${setDesfecho} />
      ${desfecho && html`<p class="ajuda">${oQueAcontece[desfecho]}</p>`}</div>
    ${desfecho === "retorno" && html`<label>Novo retorno<input type="datetime-local" value=${retorno} min=${x.agora.slice(0, 16)} onInput=${(e) => setRetorno(e.target.value)} required /></label>`}
    <label>${desfecho === "visita" ? "O que o agente deve fazer?" : "Por quê?"}<textarea rows="2" value=${justificativa} onInput=${(e) => setJustificativa(e.target.value)} minlength="5" maxlength="1000" required></textarea></label>
    <div class="linha">
      ${leuComIa && html`<div><label>A IA entendeu certo?</label><${Escolhas} opcoes=${[["sim", "Sim"], ["nao", "Não"]]} valor=${certo} mudar=${setCerto} /></div>`}
      <button class="cheio" disabled=${!desfecho || (leuComIa && !certo)}>Salvar a decisão</button>
    </div>
  </form>`;
}

export function FormCor({ alerta, enviar }) {
  const [cor, setCor] = useState("");
  const [justificativa, setJustificativa] = useState("");
  return html`<form class="formulario" onSubmit=${(e) => { e.preventDefault(); enviar({ cor, justificativa }); }}>
    <div><label>Qual é a cor certa, na sua avaliação?</label>
      <${Escolhas} opcoes=${["vermelho", "amarelo", "verde", "azul"].filter((c) => c !== alerta.cor).map((c) => [c, maiuscula(c)])} valor=${cor} mudar=${setCor} /></div>
    <label>Por quê?<textarea rows="2" value=${justificativa} onInput=${(e) => setJustificativa(e.target.value)} minlength="5" maxlength="500" required></textarea></label>
    <div class="linha"><p class="ajuda">A sua decisão vale mais que a regra. A cor só volta a subir se aparecer um motivo novo.</p>
      <button class="cheio" disabled=${!cor}>Mudar a cor</button></div>
  </form>`;
}

/** A pessoa voltou ao posto. O grupo pode mudar, e o próximo retorno muda junto. */
export function FormRetorno({ x, eu, enviar }) {
  const [c, setC] = useState({ hematocrito: "", plaquetas: "", anotacao: "", retorno: "", grupo: x.grupo });
  const campo = (nome) => ({ value: c[nome], onInput: (e) => setC({ ...c, [nome]: e.target.value }) });
  useEffect(() => {
    let vale = true;                                            // se o grupo mudar de novo, ignora a resposta atrasada
    setC((c) => ({ ...c, retorno: "" }));
    api(`/equipe/retorno-sugerido?grupo=${c.grupo}&inicio=${x.inicio_sintomas}&posto=${x.posto.id}&paciente=${x.id}`).then((r) => vale && setC((c) => ({ ...c, retorno: r.retorno.slice(0, 16) }))).catch(() => {});
    return () => { vale = false; };
  }, [c.grupo]);
  function salvar(e) {
    e.preventDefault();
    enviar({ hematocrito: c.hematocrito ? +c.hematocrito.replace(",", ".") : null, plaquetas: c.plaquetas ? +c.plaquetas.replace(/\D/g, "") : null, anotacao: c.anotacao, retorno: c.retorno, grupo: c.grupo });
  }
  return html`<form class="formulario" onSubmit=${salvar}>
    <div class="linha">
      <label>Hematócrito (%)<input inputmode="decimal" ...${campo("hematocrito")} /></label>
      <label>Plaquetas (por mm³)<input inputmode="numeric" placeholder="148000" ...${campo("plaquetas")} /></label>
      ${eu.grupos.length > 1 && html`<label>Grupo<select ...${campo("grupo")}>${eu.grupos.map((g) => html`<option key=${g.id} value=${g.id}>${g.nome}</option>`)}</select></label>`}
      <label>Próximo retorno<input type="datetime-local" ...${campo("retorno")} required /></label>
    </div>
    <label>O que foi visto no exame<textarea rows="2" maxlength="1000" ...${campo("anotacao")}></textarea></label>
    <div class="linha"><p class="ajuda">Se o hematócrito subir mais de 10%, o alerta fica amarelo (urgência) na hora.</p><button class="cheio">Salvar o retorno</button></div>
  </form>`;
}
