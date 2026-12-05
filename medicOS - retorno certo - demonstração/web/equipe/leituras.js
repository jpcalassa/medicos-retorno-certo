// "Como a IA leu": o que cada leitura achou, lado a lado, e o texto exato que saiu daqui.
import { html } from "../comum.js";

const SITUACOES = {
  presente: "Tem", duvida: "Em dúvida", falta_saber: "Falta saber", parcial: "Incompleto", negado: "Não tem", nao_falou: "Não falou",
  falhou: "Falhou", achou: "Achou", nao_achou: "Não achou",
};

export function ComoAIaLeu({ x, eu }) {
  const r = x.relato;
  if (!r) return html`<p class="ajuda">Ainda não há relato.</p>`;
  if (!x.leituras.length) return html`<p class="ajuda">Este relato é um exemplo pronto da demonstração. Ele não passou pela IA.</p>`;
  const sinais = Object.entries(r.achados.sinais).filter(([, a]) => a.situacao !== "nao_falou" || Object.values(a.leituras).some((l) => !["nao_falou", "nao_achou", "falhou"].includes(l)));
  const enviado = x.leituras.find((l) => l.entrada);
  const falou = x.mensagens.some((m) => m.contato_id === r.id && m.tipo === "audio");
  return html`
    ${falou && html`<p>Primeiro, ${eu.voz_ligada ? "uma IA de voz (Whisper)" : "o navegador do celular"} transformou a fala em texto. O áudio não fica guardado aqui.</p>`}
    <p>${falou ? "Depois, duas" : "Duas"} IAs diferentes e uma lista de palavras leem o mesmo texto. Se elas discordam, o assistente pergunta. Se a dúvida continua, a cor sobe.</p>
    ${sinais.length > 0 && html`<div class="rolagem"><table class="tabela">
      <thead><tr><th>Sinal</th><th>1ª IA</th><th>2ª IA</th><th>Lista de palavras</th><th>Ficou assim</th></tr></thead>
      <tbody>${sinais.map(([id, a]) => html`<tr key=${id}><td>${x.sinais[id]}</td><td>${SITUACOES[a.leituras.ia_1]}</td><td>${SITUACOES[a.leituras.ia_2]}</td><td>${SITUACOES[a.leituras.palavras]}</td>
        <td><b>${SITUACOES[a.situacao]}</b>${a.pelo_botao && " (no botão)"}</td></tr>`)}</tbody>
    </table></div>`}
    ${x.alerta && html`<p><b>O que mudaria a cor:</b> ${x.alerta.o_que_mudaria}</p>`}
    ${x.leituras.filter((l) => l.erro).map((l) => html`<p key=${l.id} class="erro">${l.nome} falhou: ${l.erro}.</p>`)}
    ${enviado && html`<p><b>Texto enviado à IA, já sem dados pessoais:</b></p><pre>${enviado.entrada}</pre>
      <p class="ajuda">${x.leituras.filter((l) => l.entrada).map((l) => `${l.nome}: ${l.modelo}, ${String(l.segundos).replace(".", ",")} s.`).join(" ")}</p>`}`;
}
