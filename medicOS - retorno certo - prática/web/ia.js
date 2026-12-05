// Mostra quanto a IA erra e quanto custa. Os erros vêm de avaliacao/resultados.json, o teste preliminar feito em 04/12/2026.
import { html, render, api } from "./comum.js";

const porcento = ([certos, total]) => (total ? `${certos} de ${total} (${Math.round((certos / total) * 100)}%)` : "Sem casos");
const virgula = (numero) => String(numero).replace(".", ",");
const VOZ = {
  groq: (modelo) => `Quem faz isso é o ${modelo}, uma IA de voz, nos servidores da empresa Groq, nos Estados Unidos.`,
  local: (modelo) => `Quem faz isso é o Whisper ${modelo}, uma IA de voz, no próprio servidor do sistema. O áudio não vai para outra empresa.`,
  navegador: () => "Agora, quem faz isso é o navegador de cada celular, porque a transcrição do sistema está desligada.",
};

function Teste({ r }) {
  return html`<h2>Quanto ela erra</h2>
    ${r ? html`<${Resultados} r=${r} />` : html`<div class="sem-teste"><p><b>Ainda não sabemos.</b> O teste usa 40 falas fictícias, com o gabarito de cada uma: quais sinais de alarme existem ali. Ele ainda não foi rodado, e por isso não há números aqui.</p></div>`}`;
}

function Resultados({ r }) {
  return html`
    <p>Teste de ${r.quando}, com ${r.relatos} falas fictícias escritas por: ${r.autores.join(", ")}. O gabarito foi marcado antes.</p>
    ${r.autores.some((a) => a.includes("(IA)")) && html`<p class="sem-teste"><b>Teste preliminar.</b> As falas são de uma IA e podem ser mais fáceis de entender do que as de pacientes. Falta repetir com falas escritas por pessoas da saúde.</p>`}
    <div class="rolagem"><table>
      <thead><tr><th>Jeito de ler</th><th class="n">Sensibilidade:<br />sinais que percebeu</th><th class="n">Alerta falso:<br />alarme em fala sem sinal</th><th class="n">Só perguntou,<br />em fala sem sinal</th></tr></thead>
      <tbody>${r.metodos.map((m) => html`<tr key=${m.nome} class=${m.usado ? "usada" : ""}><td>${m.nome}</td><td class="n">${porcento(m.percebeu)}</td><td class="n">${porcento(m.alarme_falso)}</td><td class="n">${porcento(m.so_perguntou)}</td></tr>`)}</tbody>
    </table></div>
    <p class="ajuda">“Percebeu” quer dizer que alertou ou perguntou. São poucas falas: com ${r.metodos.at(-1).percebeu[1]} sinais, a sensibilidade verdadeira do sistema pode ficar entre ${r.intervalo[0]}% e ${r.intervalo[1]}%.</p>
    <details><summary class="abre">Os erros, um por um</summary>
      ${r.erros.length ? r.erros.map((e) => html`<blockquote key=${e.relato}>“${e.relato}”<small>Gabarito: ${e.esperado}. O sistema viu: ${e.ficou}.</small></blockquote>`) : html`<p>Nenhum erro neste teste. Isso não quer dizer que ele nunca vai errar.</p>`}</details>
    <details><summary class="abre">Por sinal de perigo</summary><div class="rolagem"><table>
      <thead><tr><th>Sinal</th><th class="n">Percebeu</th><th class="n">Alarmou onde não havia</th></tr></thead>
      <tbody>${r.por_sinal.map((s) => html`<tr key=${s.nome}><td>${s.nome}</td><td class="n">${porcento(s.percebeu)}</td><td class="n">${s.a_mais}</td></tr>`)}</tbody>
    </table></div></details>`;
}

const por = (id) => document.getElementById(id);
const dados = await api("/avaliacao");
render(html`<${Teste} r=${dados.resultados} />`, Object.assign(por("teste"), { textContent: "" }));
por("voz").textContent = VOZ[dados.voz.onde](dados.voz.modelo);
if (dados.uso) por("custo").textContent = `Medido neste protótipo: até US$ ${virgula(dados.uso.dolares_por_conversa)} de IA por conversa e ${virgula(dados.uso.segundos_por_leitura)} segundos por leitura, em ${dados.uso.conversas} ${dados.uso.conversas === 1 ? "conversa" : "conversas"}.`;
render(Object.values(dados.protocolo.fontes).map((f) => html`<li>${f.link ? html`<a href=${f.link} rel="noreferrer">${f.titulo}</a>` : f.titulo}</li>`), por("fontes"));
por("protocolo").textContent = `Protocolo versão ${dados.protocolo.versao}${dados.protocolo.revisado_por ? `, revisado por ${dados.protocolo.revisado_por}` : ", rascunho ainda não revisado"}. Modelos: ${dados.modelos.join(" e ")}.`;
