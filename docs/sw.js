/* 一孔录 · 部署在站点根目录。发布时随 build.py 更新版本。 */
const VER = "a2ec8161aa";
const PREFIXES = ["", "zh-hant/", "en/", "ja/", "ko/", "fr/", "es/", "de/", "vi/", "id/", "ru/"];
const CORE = "yk-core-" + VER, PAGES = "yk-pages", STATIC = "yk-static";
const IMAGES = "yk-images", FONTS = "yk-fonts";
const LIMIT = { [PAGES]: 400, [STATIC]: 300, [IMAGES]: 48 };
const SHELL = ["/", "/manifest.webmanifest", "/assets/seal-180.png",
  "/assets/icon-192.png", "/assets/icon-512.png", "/assets/icon-maskable-512.png",
  "/style.css", "/fanyue/fanyue.css", "/fanyue/desk.css", "/fanyue/fanyue.js"];

self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CORE);
    // 稀疏预览没有各语种离线页，缺一项也应能安装。
    const files = SHELL.concat(PREFIXES.map(p => "/" + p + "offline.html"));
    await Promise.allSettled(files.map(url => cache.add(new Request(url, { cache: "reload" }))));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names.filter(n => n.startsWith("yk-core-") && n !== CORE).map(n => caches.delete(n)));
    // 旧版本把图域响应混在静态资源中，迁出后按新上限淘汰。
    const old = await caches.open(STATIC);
    for (const key of await old.keys()) {
      const url = new URL(key.url);
      if (isAPI(url)) {
        await old.delete(key);
      } else if (url.origin === "https://img.yikonglu.com") {
        const response = await old.match(key);
        if (response && key.mode === "no-cors" && /\.(jpe?g|webp|png|avif|gif)$/i.test(url.pathname)) {
          await save(IMAGES, key, response).catch(() => {});
        }
        await old.delete(key);
      }
    }
    const pages = await caches.open(PAGES);
    for (const key of await pages.keys()) {
      if (isAPI(new URL(key.url))) await pages.delete(key);
    }
    await self.clients.claim();
  })());
});

function isAPI(url) {
  try {
    return /(?:^|\/)api(?:\/|$)/i.test(decodeURIComponent(url.pathname));
  } catch {
    return true;
  }
}

function excluded(url) {
  return isAPI(url) || url.pathname === "/sw.js" ||
    /\.(pdf|mp3|m4a|ogg|opus|wav|aac|flac|mp4|m4v|webm|mov|m3u8|ts)$/i.test(url.pathname);
}

async function save(name, key, response) {
  if (!response.ok && !(response.type === "opaque" && (name === IMAGES || name === FONTS))) return;
  if (response.status === 206 || /\bno-store\b/i.test(response.headers.get("cache-control") || "")) return;
  if (response.url && isAPI(new URL(response.url))) return;
  const cache = await caches.open(name);
  await cache.put(key, response);
  if (LIMIT[name]) {
    const keys = await cache.keys();
    for (const stale of keys.slice(0, Math.max(0, keys.length - LIMIT[name]))) {
      await cache.delete(stale);
    }
  }
}

async function cached(name, key) {
  const hit = await caches.match(key, { cacheName: name }).catch(() => null);
  if (hit || (name !== STATIC && name !== PAGES)) return hit;
  const url = new URL(typeof key === "string" ? key : key.url);
  if (SHELL.includes(url.pathname)) {
    return caches.match(url.origin + url.pathname, { cacheName: CORE }).catch(() => null);
  }
}

async function offline(url) {
  const prefix = PREFIXES.find(p => p && url.pathname.startsWith("/" + p)) || "";
  return await caches.match("/" + prefix + "offline.html", { cacheName: CORE }) ||
    await caches.match("/offline.html", { cacheName: CORE }) ||
    new Response("离线时还不能打开这一页。请联网后重试。", {
      status: 503, headers: { "Content-Type": "text/plain; charset=utf-8" }
    });
}

// 仅匹配简体章页的三种路径，不把书目、篇目录、其他语种当成预取章页。
function isChapter(path) {
  return /^\/[a-z][a-z0-9-]*\/(?:(?:[a-z][a-z-]*\/)?\d+(?:\.\d+)?\.html|\d+-\d+\/)$/.test(path);
}

// SVG 的 image 比文末 defer 更早发起请求。受控章页先确认该图是否在当前原页。
// 窗口脚本未启用、旧页无应答或窗口已关闭时放行，保留静态 HTML 的原有行为。
async function needsImage(event) {
  if (!event.clientId || !/\.(?:jpg|webp|png)$/i.test(new URL(event.request.url).pathname)) return true;
  const client = await self.clients.get(event.clientId);
  if (!client || !isChapter(new URL(client.url).pathname)) return true;
  const channel = new MessageChannel();
  return new Promise(resolve => {
    const finish = value => {
      clearTimeout(timer);
      channel.port1.close();
      resolve(value);
    };
    const timer = setTimeout(() => finish(true), 1500);
    channel.port1.onmessage = e => finish(e.data !== false);
    client.postMessage({type:"fy-image",url:event.request.url}, [channel.port2]);
  });
}

// respondWith 立即返回网络响应或缓存。事件续期至后台刷新、写入和淘汰完成。
function serve(event, name, strategy) {
  const request = event.request, url = new URL(request.url);
  const key = name === PAGES ? url.origin + url.pathname : request;
  const work = [];
  const network = () => fetch(request, strategy === "network" ? { cache: "no-cache" } : {}).then(response => {
    work.push(save(name, key, response.clone()).catch(() => {}));
    return response;
  });
  const answer = (async () => {
    if (name === IMAGES && !await needsImage(event).catch(() => true)) return Response.error();
    if (strategy !== "network") {
      const hit = await cached(name, key);
      if (hit) {
        if (strategy === "refresh") work.push(network().catch(() => {}));
        return hit;
      }
    }
    try {
      return await network();
    } catch {
      return await cached(name, key) || (name === PAGES ? offline(url) : Response.error());
    }
  })();
  event.respondWith(answer);
  event.waitUntil(answer.then(async () => {
    // 后台刷新本身也会追加写入任务。
    for (const job of work) await job;
  }, () => {}));
}

self.addEventListener("fetch", event => {
  const r = event.request, u = new URL(r.url);
  if (r.method !== "GET" || excluded(u) || r.headers.has("range") ||
      r.destination === "audio" || r.destination === "video") return;
  if (u.origin === self.location.origin) {
    // 竖屏原页带的同源预取与普通导航共用按章路径保存的 HTML。
    const chapter = isChapter(u.pathname);
    if (chapter && r.headers.get("X-Fanyue") === "chapter") {
      serve(event, PAGES, "network");
    } else if (r.mode === "navigate" || (r.headers.get("accept") || "").includes("text/html")) {
      serve(event, PAGES, "network");
    } else if (/^\/data\/fy\/[a-z][a-z0-9-]*\.json$/.test(u.pathname)) {
      // 索引随章页走网络优先，离线才读旧副本，不做后台二次刷新。
      serve(event, STATIC, "network");
    } else if (/^\/assets\/js\/[a-f0-9]+\.js$/i.test(u.pathname)) {
      serve(event, STATIC, "cache");
    } else if (/\.(css|js|webmanifest)$/i.test(u.pathname)) {
      serve(event, STATIC, "network");
    } else if (/\.(png|jpe?g|webp|json|xml|txt)$/i.test(u.pathname)) {
      serve(event, STATIC, "refresh");
    }
  } else if (u.origin === "https://img.yikonglu.com" && r.mode === "no-cors" && r.destination === "image") {
    serve(event, IMAGES, "refresh");
  } else if (u.hostname === "fonts.googleapis.com" || u.hostname === "fonts.gstatic.com") {
    serve(event, FONTS, "cache");
  }
});

// 首次打开时 SW 在 load 之后才注册。只收当前窗口自己的静态 HTML 和站内依赖。
self.addEventListener("message", event => {
  if (!event.data || event.data.type !== "fy-prime" || !event.source || event.source.type !== "window") return;
  const page = new URL(event.source.url);
  if (page.origin !== self.location.origin || excluded(page) || !/(\/|\.html)$/.test(page.pathname)) return;
  const list = Array.isArray(event.data.urls) ? event.data.urls.slice(0, 80) : [];
  const warm = async (name, key) => {
    const response = await fetch(key, { cache: "no-cache", redirect: "error" });
    if (name === PAGES && !/text\/html/i.test(response.headers.get("content-type") || "")) return;
    await save(name, key, response);
  };
  const tasks = [warm(PAGES, page.origin + page.pathname)];
  // 首访时窗口尚未受控，补齐在注册完成之前已读到的相邻章页。
  if (isChapter(page.pathname) && Array.isArray(event.data.chapters)) {
    for (const dest of new Set(event.data.chapters.slice(0,16))) {
      if (typeof dest === "string" && isChapter(dest) && dest.split("/")[1] === page.pathname.split("/")[1] &&
          dest !== page.pathname) tasks.push(warm(PAGES,page.origin + dest));
    }
  }
  for (const item of new Set(list)) {
    if (typeof item !== "string") continue;
    let url;
    try { url = new URL(item); } catch { continue; }
    if (url.origin !== page.origin || excluded(url) || !/\.(css|js|webmanifest|png|jpe?g|webp|json)$/i.test(url.pathname)) continue;
    if (url.pathname === "/style.css" || url.pathname === "/manifest.webmanifest" ||
        /^\/(assets|fanyue|data)\//.test(url.pathname)) tasks.push(warm(STATIC, url.href));
  }
  event.waitUntil(Promise.allSettled(tasks));
});
