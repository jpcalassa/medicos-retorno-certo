self.addEventListener("push", (event) => {
  let aviso = {};
  try { aviso = event.data?.json() || {}; } catch { /* Mostra um aviso genérico. */ }
  event.waitUntil(self.registration.showNotification("Retorno Certo", {
    body: aviso.texto || "Há uma atualização na sua conversa.",
    icon: "/web/icone-pwa-192.png",
    badge: "/web/icone-pwa-192.png",
    data: { url: aviso.url || "/" },
  }));
});
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const destino = new URL(event.notification.data.url, self.location.origin);
  if (destino.origin !== self.location.origin || !destino.pathname.startsWith("/c/")) return;
  event.waitUntil(clients.openWindow(destino.href));
});
