// Ficha da pessoa: o que ela disse, por que isso importa e o que o profissional decide.
import { html, useState, useEffect, useRef, api, useBusca, Icone, dia, hora, diaEHora, faz, maiuscula, minusculas } from "../comum.js";
import { PRIORIDADE, comQuem } from "./fila.js";
import { FormDecidir, FormCor, FormRetorno } from "./formularios.js";
import { ComoAIaLeu } from "./leituras.js";
import { Sala } from "./sala.js";

export function Ficha({ id, eu, atualizarFila }) {
  const [x, erro, buscar] = useBusca(`/equipe/pessoa/${id}`, 2.5);
  const [formulario, setFormulario] = useState("");            // decidir, cor ou retorno
  const [sala, setSala] = useState(null);
  const [falha, setFalha] = useState("");
  useEffect(() => { document.querySelector(".formulario")?.scrollIntoView({ block: "nearest" }); }, [formulario]);

  async function fazer(caminho, corpo = {}) {
    setFalha("");
    try {
      const resposta = await api(caminho, corpo);
      buscar();
      atualizarFila();
      return resposta;
    } catch (e) {
      setFalha(e.message);
    }
  }
  if (erro) return html`<p class="vazio">${erro.message}</p>`;
  if (!x) return html`<section class="ficha"></section>`;

  const a = x.alerta;
  const esperando = a && !a.assumido_em;
  // Quem age primeiro atende o alerta. Não há botão só para isso.
  const assumir = () => esperando && fazer(`/equipe/alerta/${a.id}/assumir`);
  const abrir = (nome) => { setFalha(""); setFormulario(formulario === nome ? "" : nome); };
  const enviar = (caminho) => async (dados) => { if (await fazer(caminho, dados)) { setFormulario(""); scrollTo(0, 0); } };
  async function chamarPorVideo() {
    const resposta = await fazer(`/equipe/pessoa/${x.id}/video`);
    if (resposta) setSala(resposta.token);
  }
  async function retirar() {
    if (!confirm("A pessoa quer sair do acompanhamento? O sistema apaga o telefone, o endereço, a idade, as doenças, os exames e a conversa dela. Não dá para desfazer.")) return;
    try {
      await api(`/equipe/pessoa/${x.id}/saiu`, {});
      atualizarFila();
      location.hash = "#/fila";
    } catch (e) { setFalha(e.message); }
  }

  return html`<section class="ficha">
    <header>
      <a class="botao volta" href="#/fila"><${Icone} nome="voltar" /> Fila</a>
      <h1>${x.nome}</h1>
      <p>${[`${x.idade} anos`, ...x.condicoes.map(minusculas)].join(", ")}. Grupo ${x.grupo}, ${x.dia}º dia de sintomas.${x.retorno && ` Retorno: ${x.retorno_falado}.`}</p>
    </header>

    ${sala && html`<${Sala} token=${sala} pessoa=${x} fechar=${() => setSala(null)} />`}

    <article class="alerta-ficha cor ${a ? a.cor : x.encaminhamento?.cor || "azul"}">
      <header>
        <h2>${titulo(x)}</h2>
        ${a && html`<span>${maiuscula(faz(a.desde, x.agora))}. ${comQuem(a)}</span>
          <button class="leve" aria-expanded=${formulario === "cor"} onClick=${() => abrir("cor")}>Discordo da cor</button>`}
      </header>
      <div class="dentro">
        ${a ? html`<${Motivos} motivos=${a.motivos} />` : html`<p class="sem-alerta">${semAlerta(x)}</p>`}
        <div class="acoes">
          ${!sala && x.situacao === "acompanhando" && html`<button class=${esperando ? "cheio" : ""} onClick=${chamarPorVideo}><${Icone} nome="video" /> Chamar por vídeo</button>`}
          <a class="botao" href=${"tel:" + x.telefone.replace(/\D/g, "")} onClick=${assumir}><${Icone} nome="telefone" /> Ligar ${x.telefone}</a>
          ${a && html`<button class=${esperando ? "" : "cheio"} aria-expanded=${formulario === "decidir"} onClick=${() => { assumir(); abrir("decidir"); }}><${Icone} nome="certo" /> Decidir</button>`}
          <button class="leve" aria-expanded=${formulario === "retorno"} onClick=${() => abrir("retorno")}>Registrar retorno</button>
        </div>
        ${falha && html`<p class="erro" role="alert">${falha}</p>`}
        ${formulario === "decidir" && a && html`<${FormDecidir} x=${x} enviar=${enviar(`/equipe/alerta/${a.id}/resolver`)} />`}
        ${formulario === "cor" && a && html`<${FormCor} alerta=${a} enviar=${enviar(`/equipe/alerta/${a.id}/cor`)} />`}
        ${formulario === "retorno" && html`<${FormRetorno} x=${x} eu=${eu} enviar=${enviar(`/equipe/pessoa/${x.id}/exame`)} />`}
      </div>
    </article>

    <div class="colunas">
      <section class="quadro"><h2>Conversa</h2><${Conversa} x=${x} /></section>
      <${Resumo} texto=${x.resumo_para_prontuario} />
      <details class="quadro"><summary class="abre">Como a IA leu</summary><${ComoAIaLeu} x=${x} eu=${eu} /></details>
      <details class="quadro"><summary class="abre">Quem fez o quê</summary>
        ${x.consentimento && html`<p><b>Consentimento:</b> ${x.consentimento.quem} leu o texto, e a pessoa concordou em ${dia(x.consentimento.quando)}, às ${hora(x.consentimento.quando)}.
          <button class="leve" onClick=${retirar}>A pessoa quer sair</button></p>`}
        <ul class="historico">
        ${x.registro.map((r, n) => html`<li key=${n}><small>${diaEHora(r.quando, x.agora)}</small> <b>${r.quem}</b> ${r.acao}${r.detalhe && html`<br /><small>${r.detalhe}</small>`}</li>`)}
      </ul></details>
    </div>
  </section>`;
}

function titulo(x) {
  if (x.alerta) return `${maiuscula(x.alerta.cor)}: ${PRIORIDADE[x.alerta.cor].toLowerCase()}`;
  if (x.situacao === "encerrado") return "Acompanhamento encerrado";
  if (x.encaminhamento) return x.encaminhamento.chegou_em ? "Chegou à UPA" : `${maiuscula(x.encaminhamento.cor)}: a caminho da UPA`;
  return "Azul: conforme horário de chegada";
}

function semAlerta(x) {
  const e = x.encaminhamento;
  if (e) return `${e.quem} encaminhou à ${e.unidade} às ${hora(e.quando)}. ${e.chegou_em ? `Chegou às ${hora(e.chegou_em)}.` : "Se não chegar em 2 horas, o alerta volta para a UBS."}`;
  return `${x.relato ? `Último relato: ${x.relato.resumo}.` : "Ainda não há relato."}${x.situacao === "acompanhando" ? ` Volta à UBS: ${minusculas(x.grupo_retorno)}.` : ""}`;
}

/** O motivo que deu a cor aparece grande, com a fala da pessoa e a fonte. Os outros ficam em uma linha cada. */
function Motivos({ motivos: [principal, ...outros] }) {
  const Frases = ({ m }) => m.frases.map((f, n) => html`<span key=${n}>“<mark class=${m.cor}>${f}</mark>” </span>`);
  return html`<div class="motivo">
      ${principal.frases.length > 0 && html`<p class="disse"><${Frases} m=${principal} /></p>`}
      <p><b>${principal.texto}</b>${principal.duvida && html` <span class="duvida">${principal.duvida}</span>`}</p>
      <small>${principal.fonte}</small>
    </div>
    ${outros.length > 0 && html`<ul class="outros">${outros.map((m) => html`<li key=${m.regra + m.quando} class="cor ${m.cor}"><i class="bola"></i><span>${m.texto}. <${Frases} m=${m} /></span></li>`)}</ul>`}`;
}

function Resumo({ texto }) {
  const [copiado, setCopiado] = useState(false);
  async function copiar() { await navigator.clipboard.writeText(texto); setCopiado(true); setTimeout(() => setCopiado(false), 2500); }
  return html`<section class="quadro resumo"><h2>Resumo para o prontuário</h2>
    ${texto.split("\n").map((linha) => html`<p key=${linha}>${linha}</p>`)}
    <button onClick=${copiar}><${Icone} nome=${copiado ? "certo" : "copiar"} /> ${copiado ? "Copiado" : "Copiar"}</button></section>`;
}

// ------------------------------------------------------------------ conversa, com os trechos que contaram para a cor

const semAcento = (t) => t.split("").map((c) => c.normalize("NFD")[0].toLowerCase()).join("");

/** Acha os trechos no texto sem ligar para acento e pontuação, e marca no texto original. */
function Marcado({ texto, trechos }) {
  const original = texto.normalize("NFC"), liso = semAcento(original);
  const achados = trechos.map(({ frase, cor }) => {
    const palavras = semAcento(frase.normalize("NFC")).match(/[a-z0-9]+/g);
    const m = palavras && new RegExp(palavras.join("[^a-z0-9]+")).exec(liso);
    return m && { inicio: m.index, fim: m.index + m[0].length, cor };
  }).filter(Boolean).sort((a, b) => a.inicio - b.inicio);
  const partes = [];
  let ate = 0;
  for (const t of achados) {
    if (t.inicio < ate) continue;
    partes.push(original.slice(ate, t.inicio), html`<mark class=${t.cor}>${original.slice(t.inicio, t.fim)}</mark>`);
    ate = t.fim;
  }
  return html`${partes}${original.slice(ate)}`;
}

function Conversa({ x }) {
  const caixa = useRef(null);
  useEffect(() => { if (caixa.current) caixa.current.scrollTop = caixa.current.scrollHeight; }, [x.mensagens.length, x.ocupado]);
  const trechos = (x.relato?.avaliacao?.motivos || []).flatMap((m) => m.frases.map((frase) => ({ frase, cor: m.cor })));
  const vistas = new Set();
  let ultimoDia = "";
  if (!x.mensagens.length) return html`<p class="ajuda">A conversa começa quando a pessoa lê o QR Code do cartão.</p>`;
  return html`<div class="bate-papo" ref=${caixa} tabindex="0" aria-label="Conversa com o assistente">
    ${x.mensagens.map((m) => {
      // Conversas antigas podem ter cópias de uma mesma resposta.
      const chave = m.autor + m.quando + m.texto;
      if (m.autor === "assistente" && vistas.has(chave)) return null;
      vistas.add(chave);
      const novoDia = m.quando.slice(0, 10) !== ultimoDia;
      ultimoDia = m.quando.slice(0, 10);
      const falhou = m.entrega && m.entrega !== "enviada";
      return html`${novoDia && html`<span class="data">${dia(m.quando)}</span>`}
        <p key=${m.id} class=${m.autor}>${m.autor === "pessoa" && m.contato_id === x.relato?.id ? html`<${Marcado} texto=${m.texto} trechos=${trechos} />` : m.texto}
          <small>${m.autor === "assistente" ? "Assistente" : { audio: "Por áudio", botao: "Tocou no botão", texto: "Por texto" }[m.tipo]}, ${hora(m.quando)}${falhou && html` <span class="erro">Não entregue: ${m.entrega}</span>`}</small></p>`;
    })}
    ${x.ocupado && html`<span class="data vivo">O assistente está lendo…</span>`}
  </div>`;
}
