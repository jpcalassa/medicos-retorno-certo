// Funções usadas em mais de uma tela.
import { html, render, useState, useEffect, useRef, useCallback } from "./vendor/preact-htm.js";
export { html, render, useState, useEffect, useRef, useCallback };

let lugar = "";
/** Na demonstração, a tela da equipe diz em que lugar da história está: upa, ubs (posto) ou acs (agente comunitário). */
export const trabalharEm = (novo) => { lugar = novo; };

/** Chama o servidor. Com corpo, envia; sem corpo, busca. Em caso de erro, levanta um Error com uma frase para mostrar. */
export async function api(caminho, corpo) {
  const pedido = { headers: lugar ? { "X-Lugar": lugar } : {} };
  if (corpo !== undefined) {
    const arquivo = corpo instanceof FormData;
    Object.assign(pedido, { method: "POST", body: arquivo ? corpo : JSON.stringify(corpo) });
    if (!arquivo) pedido.headers["Content-Type"] = "application/json";
  }
  let resposta;
  try {
    resposta = await fetch("/api" + caminho, pedido);
  } catch {
    throw Object.assign(new Error("Sem conexão. Confira a internet e tente de novo."), { codigo: 0 });
  }
  const dados = await resposta.json().catch(() => ({}));
  if (!resposta.ok) {
    const detalhe = typeof dados.detail === "string" ? dados.detail : "Confira os campos e tente de novo.";
    throw Object.assign(new Error(detalhe), { codigo: resposta.status });
  }
  return dados;
}

/** Repete uma busca enquanto a tela está aberta. Devolve [dados, erro, buscarAgora]. */
export function useBusca(caminho, segundos = 3) {
  const [dados, setDados] = useState(null);
  const [erro, setErro] = useState(null);
  const vez = useRef(0);
  const buscar = useCallback(async () => {
    const minha = ++vez.current;
    try {
      const novos = await api(caminho);
      if (minha === vez.current) { setDados(novos); setErro(null); }
    } catch (e) {
      if (minha === vez.current) setErro(e);
    }
  }, [caminho]);
  useEffect(() => {
    setDados(null);
    buscar();
    const relogio = setInterval(buscar, segundos * 1000);
    return () => { vez.current++; clearInterval(relogio); };
  }, [buscar, segundos]);
  return [dados, erro, buscar];
}

// ------------------------------------------------------------------ datas (chegam como "2026-12-08T08:00:00", no horário de Brasília)

export const hora = (d) => `${+d.slice(11, 13)}h${d.slice(14, 16) === "00" ? "" : d.slice(14, 16)}`;
const DIAS = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
export const diaDaSemana = (d) => DIAS[new Date(d).getDay()];
export const dia = (d) => `${d.slice(8, 10)}/${d.slice(5, 7)}`;
export const diaEHora = (d, agora) => (agora && d.slice(0, 10) === agora.slice(0, 10) ? hora(d) : `${dia(d)}, ${hora(d)}`);
export function faz(d, agora) {
  const minutos = Math.max(0, Math.round((Date.parse(agora) - Date.parse(d)) / 60000));
  if (minutos < 1) return "agora";
  if (minutos < 60) return `há ${minutos} min`;
  if (minutos < 48 * 60) return `há ${Math.floor(minutos / 60)} h`;
  return `há ${Math.floor(minutos / 1440)} dias`;
}

// ------------------------------------------------------------------ textos

export const maiuscula = (t) => t && t[0].toUpperCase() + t.slice(1);
/** "Doença do coração" vira "doença do coração", mas "DPOC" continua "DPOC". */
export const minusculas = (t) => t.replace(/(^|\s)([A-ZÀ-Ý])(?=[a-zà-ÿ])/g, (tudo) => tudo.toLowerCase());

// ------------------------------------------------------------------ ícones (desenhados em uma grade de 24 x 24)

const DESENHOS = {
  microfone: "M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5 11a7 7 0 0 0 14 0M12 18v3",
  som: "M4 9v6h4l5 4V5L8 9zM16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12",
  semSom: "M4 9v6h4l5 4V5L8 9zM17 9.5l5 5M22 9.5l-5 5",
  enviar: "M4 12h15M13 6l6 6-6 6",
  teclado: "M3 6h18v12H3zM7 10h.01M11 10h.01M15 10h.01M7 14h10",
  telefone: "M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2",
  video: "M3 6h12v12H3zM15 10.5l6-3.5v10l-6-3.5",
  fechar: "M6 6l12 12M18 6L6 18",
  certo: "M5 12.5l4.5 4.5L19 7",
  voltar: "M15 5l-7 7 7 7",
  copiar: "M9 9h11v11H9zM5 15H4V4h11v1",
  pessoa: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0",
  mensagem: "M4 5h16v11H9l-5 4z",
  alerta: "M12 4L2.5 20h19zM12 10v4M12 17h.01",
  relogio: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2",
};
export const Icone = ({ nome }) => html`<svg class="icone" viewBox="0 0 24 24" aria-hidden="true"><path d=${DESENHOS[nome]} /></svg>`;

// ------------------------------------------------------------------ gravação

export const podeGravar = () => Boolean(navigator.mediaDevices?.getUserMedia && window.MediaRecorder);

/** Começa a gravar. Devolve parar(), que entrega o áudio, e cancelar(). */
export async function gravar() {
  const som = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
  const formato = ["audio/webm;codecs=opus", "audio/mp4", "audio/webm"].find((f) => MediaRecorder.isTypeSupported(f));
  const gravador = new MediaRecorder(som, { ...(formato && { mimeType: formato }), audioBitsPerSecond: 32000 });
  const partes = [];
  gravador.ondataavailable = (e) => e.data.size && partes.push(e.data);
  const fim = new Promise((pronto) => (gravador.onstop = pronto));
  gravador.start();
  const desligar = async () => { if (gravador.state !== "inactive") gravador.stop(); await fim; som.getTracks().forEach((t) => t.stop()); };
  return {
    parar: async () => { await desligar(); return new Blob(partes, { type: gravador.mimeType || "audio/webm" }); },
    cancelar: desligar,
  };
}

/** Sem transcrição no servidor, o próprio navegador (Chrome, Edge ou Safari) escreve o que ouviu. */
export function ouvirPeloNavegador(aoEscrever) {
  const Reconhecedor = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Reconhecedor) return null;
  const r = new Reconhecedor();
  Object.assign(r, { lang: "pt-BR", continuous: true, interimResults: true });
  let texto = "";
  r.onresult = (e) => { texto = [...e.results].map((x) => x[0].transcript).join(" ").replace(/\s+/g, " ").trim(); aoEscrever(texto); };
  const fim = new Promise((pronto) => { r.onend = pronto; r.onerror = pronto; });
  r.start();
  return { parar: async () => { r.stop(); await fim; return texto; }, cancelar: async () => { r.abort(); await fim; } };
}

/** Formulário com um arquivo de áudio. */
export function comAudio(blob) {
  const f = new FormData();
  f.append("arquivo", blob, "audio");
  return f;
}
