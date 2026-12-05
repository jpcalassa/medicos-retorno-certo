// Vídeo dentro da ficha, para o profissional falar com a pessoa vendo o resumo.
import { html, useState, useEffect, useRef, api, Icone } from "../comum.js";
import { abrirCamera, chamarComoEquipe } from "../chamada.js";

const ESTADOS = { chamando: "A pessoa recebeu o convite na conversa. Esperando ela entrar…", entrando: "Ela abriu o convite. Conectando…", saiu: "A pessoa saiu. Se ela abrir o convite de novo, a chamada volta." };

export function Sala({ token, pessoa, fechar }) {
  const [estado, setEstado] = useState("chamando");
  const [reserva, setReserva] = useState("");
  const eu = useRef(null), outro = useRef(null);

  useEffect(() => {
    let media, desligar, ativo = true;
    api(`/video/${token}`).then((s) => setReserva(s.reserva));
    abrirCamera().then((m) => {
      if (!ativo) return m?.getTracks().forEach((t) => t.stop());
      media = m;
      if (eu.current) eu.current.srcObject = m;
      desligar = chamarComoEquipe(token, m, { aoVer: (x) => { if (outro.current) outro.current.srcObject = x; }, aoMudar: setEstado });
    });
    return () => { ativo = false; desligar?.(); media?.getTracks().forEach((t) => t.stop()); };
  }, [token]);

  async function encerrar() { await api(`/equipe/video/${token}/encerrar`, {}).catch(() => {}); fechar(); }

  const conectado = estado === "connected";
  return html`<section class="sala">
    <video class="outro" ref=${outro} autoplay playsinline hidden=${!conectado}></video>
    <video class="eu" ref=${eu} autoplay playsinline muted></video>
    ${!conectado && html`<div class="estado"><b>Vídeo com ${pessoa.nome}</b><span>${ESTADOS[estado] || "Conectando…"}</span>
      <span>Se ela não entrar, ligue: <a class="botao" href=${"tel:" + pessoa.telefone.replace(/\D/g, "")}><${Icone} nome="telefone" /> ${pessoa.telefone}</a></span>
      ${reserva && html`<a style="color:#c8dde1" href=${reserva} target="_blank" rel="noreferrer">Abrir a sala reserva</a>`}</div>`}
    <div class="controles"><button class="perigo" onClick=${encerrar}><${Icone} nome="fechar" /> Encerrar o vídeo</button></div>
  </section>`;
}
