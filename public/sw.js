const shell = "batchpilot-shell-v10";

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(shell);
    const page = await fetch("/", { cache: "reload" });
    if (!page.ok) throw new Error("Unable to cache BatchPilot");
    await cache.put("/", page.clone());
    const html = await page.text();
    const assets = [...new Set([...html.matchAll(/(?:src|href)="(\/_next\/static\/[^"]+\.(?:js|css))"/g)]
      .map((match) => match[1]))];
    await cache.addAll([...assets, "/icon-192.png", "/icon-512.png", "/manifest.webmanifest"]);
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names.filter((key) => key.startsWith("batchpilot-shell-") && key !== shell)
      .map((key) => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (request.mode === "navigate" && url.pathname === "/") {
    event.respondWith(fetch(request).catch(() => caches.match("/")));
  } else if (url.pathname.startsWith("/_next/static/")) {
    event.respondWith(caches.match(request).then((response) => response ?? fetch(request)));
  }
});
