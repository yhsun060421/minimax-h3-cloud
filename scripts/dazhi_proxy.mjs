#!/usr/bin/env node
/**
 * 大智创作平台 Web 反向代理：
 *    teammates -> http://<tailscale-ip>:3000 -> 127.0.0.1:8191 (film-agent)
 * 把 Host / Origin 改写为本地回环，使大智自带的 loopback 校验通过，
 * 并把 connection.json 中的 127.0.0.1:8191 改写为访问者实际使用的公网/内网 origin。
 */
import http from "node:http";
import net from "node:net";

const LISTEN_HOST = process.env.DAZHI_PROXY_HOST || "0.0.0.0";
const LISTEN_PORT = Number(process.env.DAZHI_PROXY_PORT || 3000);
const TARGET_HOST = "127.0.0.1";
const TARGET_PORT = Number(process.env.DAZHI_FILM_PORT || 8191);

function rewriteRequestHeaders(req) {
  const headers = { ...req.headers };
  const publicHost = headers.host || "";
  headers.host = `${TARGET_HOST}:${TARGET_PORT}`;
  if (headers.origin) headers.origin = `http://${TARGET_HOST}:${TARGET_PORT}`;
  if (headers.referer) {
    try {
      const u = new URL(headers.referer);
      const pw = new URL(`http://${publicHost}`);
      if (u.origin === pw.origin) headers.referer = `http://${TARGET_HOST}:${TARGET_PORT}${u.pathname}${u.search}`;
    } catch {}
  }
  return { headers, publicHost };
}

function rewriteConnectionBody(buf, publicHost) {
  try {
    const text = buf.toString("utf8");
    const data = JSON.parse(text);
    if (data && typeof data === "object" && typeof data.url === "string") {
      const replaced = data.url.replace(/^https?:\/\/(?:127\.0\.0\.1|localhost):\d+/, `http://${publicHost}`);
      const out = JSON.stringify({ ...data, url: replaced });
      return Buffer.from(out, "utf8");
    }
  } catch {}
  return buf;
}

const CRYPTO_POLYFILL_JS = `(function(){
  var c = (window.crypto = window.crypto || {});
  if (typeof c.randomUUID === "function") return;
  var f = function(){
    var b = new Uint8Array(16);
    if (c.getRandomValues) c.getRandomValues(b);
    else for (var i = 0; i < 16; i++) b[i] = Math.floor(Math.random() * 256);
    b[6] = (b[6] & 15) | 64; b[8] = (b[8] & 63) | 128;
    var h = Array.prototype.map.call(b, function(x){ return x.toString(16).padStart(2, "0"); }).join("");
    return h.slice(0, 8) + "-" + h.slice(8, 12) + "-" + h.slice(12, 16) + "-" + h.slice(16, 20) + "-" + h.slice(20);
  };
  try { Object.defineProperty(c, "randomUUID", { value: f, configurable: true, writable: true }); }
  catch (e) { try { Object.defineProperty(Crypto.prototype, "randomUUID", { value: f, configurable: true, writable: true }); } catch (e2) { c.randomUUID = f; } }
})();
(function(){
  if (typeof navigator === "undefined") return;
  try {
    if (navigator.locks && typeof navigator.locks.request === "function") return;
    var queues = new Map();
    var locks = {
      request: function(name, options, callback) {
        if (typeof options === "function") { callback = options; options = {}; }
        options = options || {};
        var prev = queues.get(name) || Promise.resolve();
        var run = function() {
          return new Promise(function(resolve, reject) {
            try { Promise.resolve(callback({ name: name, mode: options.mode || "exclusive" })).then(resolve, reject); }
            catch (e) { reject(e); }
          });
        };
        var next = options.mode === "shared" ? prev.catch(function(){}).then(run) : prev.catch(function(){}).then(run);
        var tail = next.catch(function(){});
        queues.set(name, tail);
        tail.then(function(){ if (queues.get(name) === tail) queues.delete(name); });
        return next;
      },
      query: function() { return Promise.resolve({ held: [], pending: [] }); }
    };
    Object.defineProperty(navigator, "locks", { value: locks, configurable: true });
  } catch (e) {}
})();
`;
const CRYPTO_POLYFILL_TAG = '<script src="/__dazhi_crypto_polyfill.js"></script>';

function injectHtml(buf) {
  const text = buf.toString("utf8");
  if (text.includes("__dazhi_crypto_polyfill.js")) return buf;
  const idx = text.search(/<head[^>]*>/i);
  if (idx >= 0) {
    const end = text.indexOf(">", idx) + 1;
    return Buffer.from(text.slice(0, end) + CRYPTO_POLYFILL_TAG + text.slice(end), "utf8");
  }
  return Buffer.from(CRYPTO_POLYFILL_TAG + text, "utf8");
}

const server = http.createServer((req, res) => {
  const { headers, publicHost } = rewriteRequestHeaders(req);
  const reqPath = String(req.url || "").split("?")[0];
  if (reqPath === "/__dazhi_crypto_polyfill.js" && req.method === "GET") {
    const body = Buffer.from(CRYPTO_POLYFILL_JS, "utf8");
    res.writeHead(200, {
      "content-type": "text/javascript; charset=utf-8",
      "content-length": body.length,
      "cache-control": "no-store",
      "x-content-type-options": "nosniff",
    });
    res.end(body);
    return;
  }
  const isConnection = ["/app/connection.json", "/film-agent/connection.json"].includes(reqPath);
  const proxyReq = http.request(
    { host: TARGET_HOST, port: TARGET_PORT, method: req.method, path: req.url, headers },
    (pres) => {
      const ctype = String(pres.headers["content-type"] || "");
      const isHtml = /text\/html/i.test(ctype) && req.method === "GET";
      if (!isConnection && !isHtml) {
        res.writeHead(pres.statusCode || 502, pres.headers);
        pres.pipe(res);
        return;
      }
      const chunks = [];
      pres.on("data", (c) => chunks.push(c));
      pres.on("end", () => {
        let body = Buffer.concat(chunks);
        if (isConnection) body = rewriteConnectionBody(body, publicHost);
        else body = injectHtml(body);
        const outHeaders = { ...pres.headers };
        outHeaders["content-length"] = String(body.length);
        delete outHeaders["transfer-encoding"];
        outHeaders["cache-control"] = "no-store";
        res.writeHead(pres.statusCode || 200, outHeaders);
        res.end(body);
      });
      pres.on("error", () => { try { res.destroy(); } catch {} });
    },
  );
  proxyReq.on("error", (err) => {
    if (!res.headersSent) res.writeHead(502, { "content-type": "application/json; charset=utf-8" });
    res.end(JSON.stringify({ ok: false, error: "大智制作服务未启动或不可达：" + err.message }));
  });
  req.pipe(proxyReq);
});

server.on("upgrade", (req, socket, head) => {
  const { headers } = rewriteRequestHeaders(req);
  const target = net.connect(TARGET_PORT, TARGET_HOST, () => {
    const headerLines = [`${req.method} ${req.url} HTTP/${req.httpVersion}`];
    for (const [k, v] of Object.entries(headers)) {
      if (Array.isArray(v)) for (const item of v) headerLines.push(`${k}: ${item}`);
      else if (v !== undefined) headerLines.push(`${k}: ${v}`);
    }
    headerLines.push("", "");
    target.write(headerLines.join("\r\n"));
    if (head && head.length) target.write(head);
    socket.pipe(target).pipe(socket);
  });
  target.on("error", () => socket.destroy());
  socket.on("error", () => target.destroy());
});

server.requestTimeout = 0;
server.headersTimeout = 0;
server.listen(LISTEN_PORT, LISTEN_HOST, () => {
  console.log(`[dazhi-proxy] http://${LISTEN_HOST}:${LISTEN_PORT} -> http://${TARGET_HOST}:${TARGET_PORT}`);
});
