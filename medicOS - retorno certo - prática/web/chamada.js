// Chamada de vídeo direta entre os dois aparelhos. O servidor só troca os convites; a imagem não passa por ele.
import { api } from "./comum.js";

/** Câmera e microfone. Se não houver câmera, só o som. Se não houver nada, só assiste. */
export async function abrirCamera() {
  const som = { echoCancellation: true, noiseSuppression: true };
  for (const pedido of [{ video: { facingMode: "user", width: { ideal: 640 } }, audio: som }, { audio: som }]) {
    try {
      return await navigator.mediaDevices.getUserMedia(pedido);
    } catch { /* tenta o próximo */ }
  }
  return null;
}

function novaConexao(servidores, media, aoVer, aoMudar) {
  const pc = new RTCPeerConnection({ iceServers: servidores });
  const temVideo = media?.getVideoTracks().length;
  media?.getTracks().forEach((t) => pc.addTrack(t, media));
  if (!temVideo) pc.addTransceiver("video", { direction: "recvonly" });
  if (!media) pc.addTransceiver("audio", { direction: "recvonly" });
  pc.ontrack = (e) => aoVer(e.streams[0] || new MediaStream([e.track]));
  pc.onconnectionstatechange = () => aoMudar(pc.connectionState);
  return pc;
}

/** O convite vai de uma vez só, já com os caminhos de rede. Espera no máximo 3 segundos por eles. */
async function esperarCaminhos(pc) {
  if (pc.iceGatheringState === "complete") return;
  const prontos = new Promise((r) => pc.addEventListener("icegatheringstatechange", () => pc.iceGatheringState === "complete" && r()));
  await Promise.race([prontos, new Promise((r) => setTimeout(r, 3000))]);
}

const codigo = () => Math.random().toString(36).slice(2) + Date.now().toString(36);

/** Lado da equipe: cada vez que a pessoa entra, faz um convite novo. Devolve a função que desliga. */
export function chamarComoEquipe(token, media, { aoVer, aoMudar }) {
  let pc, convite, atendida, respondida, ativo = true;

  async function convidar(entrada, servidores) {
    pc?.close();
    pc = novaConexao(servidores, media, aoVer, aoMudar);
    await pc.setLocalDescription(await pc.createOffer());
    await esperarCaminhos(pc);
    convite = codigo();
    respondida = false;
    await api(`/equipe/video/${token}/oferta`, { id: convite, para: entrada, sdp: pc.localDescription.sdp });
  }
  async function olhar() {
    try {
      const sala = await api(`/video/${token}`);
      if (!ativo) return;
      if (sala.entrada && sala.entrada !== atendida) {
        atendida = sala.entrada;
        aoMudar("entrando");
        await convidar(sala.entrada, sala.servidores);
      } else if (convite && sala.resposta.id === convite && !respondida) {
        respondida = true;
        await pc.setRemoteDescription({ type: "answer", sdp: sala.resposta.sdp });
      } else if (!sala.entrada && atendida) {
        atendida = null;
        aoMudar("saiu");
      }
    } catch (e) { console.warn("vídeo", e); }
    if (ativo) setTimeout(olhar, pc?.connectionState === "connected" ? 3000 : 900);
  }
  olhar();
  return () => { ativo = false; pc?.close(); };
}

/** Lado da pessoa: avisa que chegou e responde ao convite. Se a conexão cair, avisa que chegou de novo. */
export function entrarComoPessoa(token, media, { aoVer, aoMudar }) {
  let pc, entrada = codigo(), respondido, ativo = true;

  async function responder(oferta, servidores) {
    pc?.close();
    pc = novaConexao(servidores, media, aoVer, (estado) => {
      if (estado === "failed") entrada = codigo();
      aoMudar(estado);
    });
    await pc.setRemoteDescription({ type: "offer", sdp: oferta.sdp });
    await pc.setLocalDescription(await pc.createAnswer());
    await esperarCaminhos(pc);
    await api(`/video/${token}/resposta`, { id: oferta.id, sdp: pc.localDescription.sdp });
  }
  async function olhar(servidores) {
    try {
      const sala = await api(`/video/${token}/entrada`, { entrada });
      if (!ativo) return;
      if (sala.encerrada) return aoMudar("encerrada");
      if (sala.oferta.para === entrada && sala.oferta.id !== respondido) {
        respondido = sala.oferta.id;
        await responder(sala.oferta, servidores);
      }
    } catch (e) {
      if (e.codigo === 404) return aoMudar("encerrada");
      console.warn("vídeo", e);
    }
    if (ativo) setTimeout(() => olhar(servidores), pc?.connectionState === "connected" ? 3000 : 900);
  }
  api(`/video/${token}`).then((sala) => olhar(sala.servidores)).catch(() => aoMudar("encerrada"));
  return () => { ativo = false; pc?.close(); };
}
