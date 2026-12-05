// Fila da UBS em quatro blocos, pelas cores da classificação de risco do Ministério da Saúde. Em cada um, primeiro quem mudou desde a última vez
// que você abriu, com uma bolinha. Depois, quem ninguém atendeu e quem espera há mais tempo.
import { html, faz, maiuscula } from "../comum.js";

// Os nomes do Quadro 2 do manual clínico de 2024 e do manual de enfermagem de 2026.
export const PRIORIDADE = { vermelho: "Emergência", amarelo: "Urgência", verde: "Prioridade não urgente", azul: "Conforme horário de chegada" };
const SEM_ASSISTENTE = { novo: "Aguardando consentimento no cartão", recusou: "Não quis o assistente", parou: "Parou o assistente" };

export function Fila({ pessoas, agora, aberta }) {
  if (!pessoas) return html`<aside class="fila"></aside>`;
  return html`<aside class="fila">
    ${Object.entries(PRIORIDADE).map(([cor, nome]) => {
      const destas = pessoas.filter((p) => p.cor === cor);
      const novos = destas.filter((p) => p.novo && p.id !== aberta).length;      // quem está aberto já está sendo visto
      return html`<section key=${cor} class="cor ${cor}">
        <h2>${nome}<span>${destas.length}</span></h2>
        ${novos > 0 && html`<p class="novos"><span class="bolinha" aria-hidden="true"></span>${novos} ${novos > 1 ? "novos" : "novo"}</p>`}
        ${destas.map((p) => html`<${Pessoa} key=${p.id} p=${p} agora=${agora} aberta=${p.id === aberta} />`)}
        ${!destas.length && html`<p class="ajuda">Ninguém.</p>`}
      </section>`;
    })}
  </aside>`;
}

/** Todo alerta tem dono desde que nasce. Aqui aparece se ele já atendeu. */
export function comQuem(a) {
  if (a.destino === "acs") return `Visita com ${a.dono}`;
  return a.assumido_em ? `Com ${a.dono}` : `${a.dono} ainda não atendeu`;
}

/** A bolinha sai quando você abre a pessoa e só volta se ela mudar de novo: ela escreveu, ou o sistema ou outra pessoa da equipe fez algo. */
function Pessoa({ p, agora, aberta }) {
  const a = p.alerta, novo = p.novo && !aberta;
  return html`<a class="pessoa-fila ${novo ? "novo" : ""}" href=${`#/pessoa/${p.id}`} aria-current=${aberta ? "true" : null}>
    <b>${novo && html`<span class="bolinha" role="img" aria-label="Novo" title="Mudou depois da última vez que você abriu"></span>`}${p.nome}</b>
    <span class="quando">${p.conversando ? html`<span class="vivo">Conversando</span>` : a ? faz(a.desde, agora) : aCaminho(p) ? faz(p.encaminhamento.quando, agora) : ""}</span>
    <span class="porque">${a ? a.motivos[0].texto : semAlerta(p)}</span>
    ${a && html`<span class="dono ${a.assumido_em || a.destino === "acs" ? "" : "sem"}">${comQuem(a)}</span>`}
  </a>`;
}

const aCaminho = (p) => p.encaminhamento && !p.encaminhamento.chegou_em;

function semAlerta(p) {
  if (p.encaminhamento) return p.encaminhamento.chegou_em ? "Chegou à UPA" : "A caminho da UPA";
  if (p.esperando_resposta) return "Esperando a resposta de hoje";
  return SEM_ASSISTENTE[p.assistente] || maiuscula(p.relato) || "Ainda sem relato";
}

/** O que cada cor quer dizer e o número que o projeto quer mudar. Aparece enquanto ninguém da fila está aberto. */
export const Legenda = ({ voltaram }) => html`<section class="legenda">
  <h1>Quem precisa de atenção primeiro</h1>
  <p>Pessoas acompanhadas pela UBS após a saída da UPA, inclusive as encaminhadas de volta à urgência.</p>
  <dl>
    <div class="cor vermelho"><dt>Emergência</dt><dd>Contou um sinal de gravidade: falta de ar, suor frio, pouca urina ou hemorragia.</dd></div>
    <div class="cor amarelo"><dt>Urgência</dt><dd>Contou um sinal de alarme: dor forte na barriga, vômitos, sangramento no nariz ou na boca, tontura, agitação ou muita sonolência. Ou não consegue beber líquido, o hematócrito subiu, o ACS pediu a equipe ou não deu para saber se tem algum sinal.</dd></div>
    <div class="cor verde"><dt>Prioridade não urgente</dt><dd>A febre acabou, bebe pouco, está pior, faltou ao retorno, não respondeu ou fez uma pergunta.</dd></div>
    <div class="cor azul"><dt>Conforme horário de chegada</dt><dd>Sem alerta em aberto. Com encaminhamento para a UPA, a pessoa fica na cor do alerta até a UPA confirmar a chegada.</dd></div>
  </dl>
  <p>Cores da classificação de risco do Ministério da Saúde. A IA entende o que a pessoa contou. Regras escritas dão a cor. O profissional decide.</p>
  ${voltaram?.de > 0 && html`<div class="desfecho"><b>${voltaram.sim} de ${voltaram.de}</b>
    <p>voltaram à UBS ou à UPA no dia em que a febre sumiu.<small>Exemplo com pessoas fictícias. Em um piloto, este é o resultado a medir.</small></p></div>`}
</section>`;
