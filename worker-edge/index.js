// 一孔录 yikonglu.com 前置 Worker（11-16）：页面原样转给 GitHub Pages，只数机器来读（硅基）。
// 认得出名字的爬虫和智器抓取（不跑脚本的也算）按 User-Agent 记，每取一个页面记一次，经服务绑定 LIVE 发 /bot {k}；不存 IP、不记人。
// 只数页面类请求（无扩展名、.html、.txt、.xml、.json 里的 llms/robots/sitemap 等），css/js/图片不数。出错一律原样放行。
// 12-19 每日请求上限告警，主人点卡“整个撤，Worker 留着不删”：不再转给 LIVE 记数（去掉下面 false 即恢复，只转智器）
const AIK = new Set(["gptbot","chatgpt","oaisearch","claudebot","claude","claudesearch","anthropic","perplexity","googleext","cohere","youbot","mistral","deepseek","kimi","meta","bytespider","ccbot","diffbot","amazonbot","timpi"]);
const BOTS = [["gptbot","gptbot"],["chatgpt-user","chatgpt"],["oai-searchbot","oaisearch"],["claudebot","claudebot"],["claude-user","claude"],["claude-searchbot","claudesearch"],["anthropic-ai","anthropic"],
  ["perplexitybot","perplexity"],["perplexity-user","perplexity"],["bytespider","bytespider"],["googlebot","googlebot"],["google-extended","googleext"],["google-inspectiontool","googlebot"],["googleother","googleother"],
  ["bingbot","bingbot"],["baiduspider","baiduspider"],["yandex","yandex"],["applebot","applebot"],["amazonbot","amazonbot"],["meta-externalagent","meta"],["facebookexternalhit","facebook"],["ccbot","ccbot"],
  ["petalbot","petalbot"],["duckduckbot","duckduckbot"],["sogou","sogou"],["360spider","so360"],["yisouspider","yisou"],["semrushbot","semrush"],["ahrefsbot","ahrefs"],["mj12bot","mj12"],["dotbot","dotbot"],
  ["diffbot","diffbot"],["cohere-ai","cohere"],["youbot","youbot"],["mistralai-user","mistral"],["deepseekbot","deepseek"],["kimi","kimi"],["timpibot","timpi"],["imagesiftbot","imagesift"],["bot","otherbot"],["spider","otherbot"],["crawl","otherbot"]];
const VER = "2612261315";  // 推 main 后改成新值再部署，旧边缘缓存全部作废
const VERIFY = { "www.yikonglu.com": "shenma-site-verification:a5e7bb02c2a161c7fe33c178f0f96ed5_1795511830", "yikonglu.com": "shenma-site-verification:f005659bf9e0a2c96251cd7da2796949_1795513544" };
export default {
  async fetch(req, env, ctx) {
    ctx.passThroughOnException();
    // 11-24 神马站长登记的是 www.yikonglu.com，而 www 由 GitHub Pages 301 到裸域，验证跟不过去：站长验证文件直接给 200（主人点卡）；11-24 裸域站点经 GitHub Pages 也验不过，裸域同样由 Worker 直接给
    // 12-12 读本下载前留邮箱（不验真）：POST /api/dy {e, f, l}，每条一个对象存 R2 私有桶 duzhe-youxiang/<日期>/<邮箱哈希>.json，只供日后发更新提醒；无读取接口
    if (req.method === "POST" && new URL(req.url).pathname === "/api/dy") {
      try {
        const t = await req.text(); if (t.length > 600) return new Response("too long", { status: 413 });
        const b = JSON.parse(t), e = String(b.e || "").trim().toLowerCase().slice(0, 120);
        if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(e)) return new Response("bad", { status: 400 });
        if (env.DY) {
          const h = [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(e)))].map(x => x.toString(16).padStart(2, "0")).join("").slice(0, 20);
          const d = new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
          ctx.waitUntil(env.DY.put("duzhe-youxiang/" + d + "/" + h + ".json", JSON.stringify({ e, f: String(b.f || "").slice(0, 80), l: String(b.l || "").slice(0, 12), t: new Date().toISOString() }), { httpMetadata: { contentType: "application/json" } }));
        }
        return Response.json({ ok: true }, { headers: { "Cache-Control": "no-store" } });
      } catch (x) { return new Response("bad", { status: 400 }); }
    }
    try { const v = new URL(req.url); if (v.pathname === "/shenma-site-verification.txt" && VERIFY[v.hostname]) return new Response(VERIFY[v.hostname], { headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-cache" } }); } catch (e) {}
    try {
      const u = new URL(req.url), ua = (req.headers.get("user-agent") || "").toLowerCase();
      if (req.method === "GET" && ua && /(^|\/)[^.\/]*$|\.(html|txt|xml)$|\/data\/[^\/]+\.json$/.test(u.pathname)) {
        const hit = BOTS.find(b => ua.includes(b[0]));
        if (false && hit && AIK.has(hit[1]) && env.LIVE) ctx.waitUntil(env.LIVE.fetch("https://live/bot", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ k: hit[1] }) }).catch(() => {}));
      }
    } catch (e) {}
    // 11-24 主人点卡：边缘缓存。正常页面在 Cloudflare 存一天、首页与 /data/ 存 10 分钟（影响力数字自动更新）、404 存 1 分钟。
    // 令牌没有清缓存权限，所以用 Cache API 自管：缓存键带 VER，每次推 main 后把 VER 改成新值重新部署 Worker，旧缓存就全部作废。浏览器拿到的缓存头照原样。
    if (req.method === "GET") {
      try {
        const u = new URL(req.url), p = u.pathname;
        // 12-25：区域没开“始终用 HTTPS”，http 请求会走到这里，源站回 301 跳 https；旧缓存键不分协议，把这条 301 存成了 https 的缓存，https 访客就拿到跳回自己的 301。http 一律先跳 https，3xx 不再进缓存。
        if (u.protocol === "http:") { u.protocol = "https:"; return Response.redirect(u.toString(), 301); }
        const ok = s => s === 200 || s === 404;
        const ttl = (/^\/([a-z]{2}(-[a-z]+)?\/)?(index\.html)?$/.test(p) || p.startsWith("/data/")) ? 600 : 86400;
        const key = new Request("https://" + u.hostname + "/__edge/" + VER + p + u.search);
        const cache = caches.default;
        const hit = await cache.match(key);
        if (hit) { const h = new Response(hit.body, hit); h.headers.set("Cache-Control", h.headers.get("X-Orig-CC") || "max-age=600"); h.headers.delete("X-Orig-CC"); h.headers.set("X-Edge", "hit"); return h; }
        const r = await fetch(req);
        if (ok(r.status)) {
          const c = new Response(r.clone().body, r);
          c.headers.set("X-Orig-CC", r.headers.get("Cache-Control") || "max-age=600");
          c.headers.set("Cache-Control", "public, max-age=" + (r.status === 404 ? 60 : ttl));
          c.headers.delete("Set-Cookie");
          ctx.waitUntil(cache.put(key, c));
        }
        return r;
      } catch (e) {}
    }
    return fetch(req);
  }
};
