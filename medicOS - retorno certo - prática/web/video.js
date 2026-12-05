// Chamada de vídeo no celular da pessoa.
import { html, render, useState, useEffect, useRef, api, Icone } from "./comum.js";
import { abrirCamera, entrarComoPessoa } from "./chamada.js";

const token = location.pathname.split("/")[2] || "";

function Video() {
  const [sala, setSala] = useState(null);
  const [estado, setEstado] = useState("convite");            // convite, conectando, connected ou encerrada
  const [mudo, setMudo] = useState(false);
  const [demorou, setDemorou] = useState(false);
  const eu = useRef(null), outro = useRef(null), media = useRef(null), desligar = useRef(null);

  useEffect(() => { api(`/video/${token}`).then(setSala).catch(() => setEstado("encerrada")); return () => desligar.current?.(); }, []);
  useEffect(() => {
    if (estado !== "conectando") return;
    const espera = setTimeout(() => setDemorou(true), 25000);
    return () => clearTimeout(espera);
  }, [estado]);

  async function entrar() {
    setEstado("conectando");
    media.current = await abrirCamera();
    if (eu.current && media.current) eu.current.srcObject = media.current;
    desligar.current = entrarComoPessoa(token, media.current, {
      aoVer: (som) => { if (outro.current) outro.current.srcObject = som; },
      aoMudar: (e) => { if (e === "encerrada") sair(); else if (e === "connected") setEstado("connected"); else if (e === "failed" || e === "disconnected") setEstado("conectando"); },
    });
  }
  function sair() {
    desligar.current?.();
    media.current?.getTracks().forEach((t) => t.stop());
    setEstado("encerrada");
  }

  if (estado === "encerrada") return html`<main class="chegada"><h1>A chamada terminou</h1>
    <p>Se aparecer um sinal de alarme do cartão, não espere: vá à unidade indicada nele ou ligue 192.</p>
    <button onClick=${() => history.back()}>Voltar para a conversa</button></main>`;
  if (!sala) return null;
  if (estado === "convite") return html`<main class="chegada">
    <h1>${sala.profissional} quer falar com você</h1>
    <p>É uma chamada de vídeo com a equipe de saúde. Ela não é gravada.</p>
    <button class="cheio" onClick=${entrar}><${Icone} nome="video" /> Entrar na chamada</button>
    <p>O celular vai pedir para usar a câmera e o microfone. Toque em permitir.</p>
  </main>`;

  return html`<div class="chamada">
    <video class="outro" ref=${outro} autoplay playsinline></video>
    <video class="eu" ref=${eu} autoplay playsinline muted></video>
    ${estado !== "connected" && html`<p class="aviso-video">Chamando ${sala.profissional}…
      ${demorou && html`<br /><br />Está demorando. <a class="botao cheio" href=${sala.reserva}>Abrir a sala reserva</a>`}</p>`}
    <div class="controles">
      <button aria-pressed=${mudo} onClick=${() => { media.current?.getAudioTracks().forEach((t) => (t.enabled = mudo)); setMudo(!mudo); }}>
        <${Icone} nome=${mudo ? "semSom" : "microfone"} /> ${mudo ? "Ligar o som" : "Ficar mudo"}</button>
      <button class="perigo" onClick=${sair}><${Icone} nome="fechar" /> Sair</button>
    </div>
  </div>`;
}

render(html`<${Video} />`, document.getElementById("tela"));
