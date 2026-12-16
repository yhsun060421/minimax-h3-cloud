#!/usr/bin/env node
/**
 * 本地 MiniMax Video-V2 协议桥接（给大智创作平台云端视频模型使用）。
 *
 * 协议：
 *   POST /v2/video_generation                创建任务 → { task_id, task:{id,status} }
 *   GET  /v2/query/video_generation/:id      查询任务 → { task:{id,status,content:{url}} }
 *   GET  /files/:id.mp4                      下载成片
 *
 * 任务实际由项目现有 h3-cloud.mjs 执行：优云 5090 自动开机 → 生成 → 下载 → 自动关机。
 */
import http from "node:http";
import fs from "node:fs";
import fsp from "node:fs/promises";
import path from "node:path";
import { spawn } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const H3_CLOUD = path.join(ROOT, "vendor/MiniMax-H3-Cloud/plugins/minimax-h3-cloud/runtime/scripts/h3-cloud.mjs");
const H3_CONFIG = path.join(ROOT, "config/minimax-h3-cloud/config.json");
const JOBS_ROOT = path.join(ROOT, "data/h3-minimax-bridge/jobs");
const HOST = process.env.H3_BRIDGE_HOST || "127.0.0.1";
const PORT = Number(process.env.H3_BRIDGE_PORT || 18900);
const PUBLIC_BASE = process.env.H3_BRIDGE_PUBLIC_BASE || `http://${HOST}:${PORT}`;

const jobs = new Map();
const queue = [];
let activeId = null;

function log(...args) {
  console.log(new Date().toISOString(), ...args);
}

function h3Env() {
  const scripts = path.join(ROOT, ".venv/Scripts");
  return {
    ...process.env,
    COMPSHARE_CONFIG_FILE: path.join(ROOT, "config/compshare/config.json"),
    XDG_CONFIG_HOME: path.join(ROOT, "config"),
    XDG_DATA_HOME: path.join(ROOT, "data"),
    XDG_STATE_HOME: path.join(ROOT, "state"),
    COMPSHARE_CLI_PATH: path.join(scripts, "compshare.exe"),
    MINIMAX_H3_SSH_ASKPASS_PATH: path.join(scripts, "compshare-ssh-askpass.exe"),
    MINIMAX_H3_COMFY_USER_DIR: path.join(ROOT, "config/comfyui-user"),
    PATH: `${scripts}${path.delimiter}${process.env.PATH || ""}`,
  };
}

function resolutionToMegapixels(resolution) {
  const r = String(resolution || "").toLowerCase();
  if (r.startsWith("2k")) return 1.0;
  if (r.startsWith("768")) return 0.98;
  if (r.startsWith("720")) return 0.9;
  if (r.startsWith("600")) return 0.6;
  return 0.4;
}

function normalizeRatio(ratio) {
  const r = String(ratio || "16:9").trim();
  if (/^\d+:\d+$/.test(r)) return r;
  return "16:9";
}

function readJsonBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on("data", (c) => {
      size += c.length;
      if (size > 16 * 1024 * 1024) { reject(Object.assign(new Error("body too large"), { status: 413 })); req.destroy(); return; }
      chunks.push(c);
    });
    req.on("end", () => {
      try { resolve(JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}")); }
      catch { reject(Object.assign(new Error("invalid json"), { status: 400 })); }
    });
    req.on("error", reject);
  });
}

async function findMp4(dir) {
  const entries = await fsp.readdir(dir, { withFileTypes: true }).catch(() => []);
  for (const e of entries) {
    const full = path.join(dir, e.name);
    if (e.isDirectory()) { const found = await findMp4(full); if (found) return found; }
    else if (e.isFile() && /\.mp4$/i.test(e.name)) return full;
  }
  return null;
}

async function runJob(job) {
  job.status = "running";
  job.stage = "starting";
  job.updatedAt = new Date().toISOString();
  const dir = job.dir;
  const outDir = path.join(dir, "outputs");
  await fsp.mkdir(outDir, { recursive: true });
  const args = [
    H3_CLOUD, "generate", "--config", H3_CONFIG,
    "--aspect-ratio", job.params.aspectRatio,
    "--duration-seconds", String(job.params.duration),
    "--megapixels", String(job.params.megapixels),
    "--prompt-file", path.join(dir, "prompt.txt"),
    "--output-dir", outDir,
    "--timeout-seconds", "1200", "--poll-seconds", "5",
  ];
  log(`[${job.id}] start`, JSON.stringify(job.params));
  const logFile = path.join(dir, "h3-cloud.log");
  const out = fs.createWriteStream(logFile, { flags: "a" });
  const child = spawn(process.execPath, args, { cwd: ROOT, env: h3Env(), stdio: ["ignore", "pipe", "pipe"] });
  const feed = (buf) => {
    const text = buf.toString("utf8");
    out.write(text);
    for (const line of text.split(/\r?\n/)) {
      if (!line.trim()) continue;
      log(`[${job.id}] ${line}`);
      if (line.includes("任务已提交")) job.stage = "generating";
      else if (line.includes("正在等待 ComfyUI")) job.stage = "comfyui";
      else if (line.includes("视频已下载")) job.stage = "downloading";
      else if (line.includes("实例状态：stopped") || line.includes("自动关机")) job.stage = "stopping";
    }
  };
  child.stdout.on("data", feed);
  child.stderr.on("data", feed);
  const code = await new Promise((resolve) => {
    child.on("error", (e) => { job.error = e.message; resolve(-1); });
    child.on("close", (c) => resolve(c ?? -1));
  });
  out.end();
  if (code === 0) {
    const video = await findMp4(outDir);
    if (video) {
      job.status = "succeeded";
      job.stage = "succeeded";
      job.videoPath = video;
      log(`[${job.id}] succeeded: ${video}`);
    } else {
      job.status = "failed";
      job.error = "h3-cloud exited 0 but no mp4 found";
    }
  } else {
    job.status = "failed";
    const tail = (await fsp.readFile(logFile, "utf8").catch(() => "")).trim().split(/\r?\n/).slice(-12).join("\n");
    job.error = job.error || `h3-cloud exit ${code}\n${tail}`;
    log(`[${job.id}] failed: ${job.error.split("\n")[0]}`);
  }
  job.updatedAt = new Date().toISOString();
}

async function pump() {
  if (activeId) return;
  const id = queue.shift();
  if (!id) return;
  const job = jobs.get(id);
  if (!job) return void pump();
  activeId = id;
  try { await runJob(job); }
  catch (e) { job.status = "failed"; job.error = e?.message || String(e); job.updatedAt = new Date().toISOString(); }
  finally { activeId = null; void pump(); }
}

function publicTask(job) {
  const task = { id: job.id, model: job.params.model, status: job.status, stage: job.stage };
  if (job.status === "failed") task.error = { message: job.error || "video generation failed" };
  if (job.status === "succeeded") task.content = { url: `${PUBLIC_BASE}/files/${job.id}.mp4` };
  return task;
}

function sendJson(res, status, data) {
  const body = JSON.stringify(data);
  res.writeHead(status, { "content-type": "application/json; charset=utf-8", "content-length": Buffer.byteLength(body), "cache-control": "no-store" });
  res.end(body);
}

const server = http.createServer(async (req, res) => {
  try {
    const url = new URL(req.url || "/", `http://${req.headers.host || "127.0.0.1"}`);
    if (req.method === "GET" && url.pathname === "/health") {
      return sendJson(res, 200, { ok: true, service: "h3-minimax-bridge", activeJob: activeId, queued: queue.length, jobs: jobs.size });
    }
    if (req.method === "POST" && url.pathname === "/v2/video_generation") {
      const body = await readJsonBody(req);
      const content = Array.isArray(body.content) ? body.content : [];
      const prompt = content.filter((x) => x && x.type === "text" && typeof x.text === "string").map((x) => x.text).join("\n").trim();
      if (!prompt) return sendJson(res, 400, { error: { message: "prompt is required" } });
      const duration = Number(body.duration ?? 2);
      if (!Number.isInteger(duration) || duration < 2 || duration > 15) return sendJson(res, 400, { error: { message: "duration must be 2..15" } });
      const aspectRatio = normalizeRatio(body.ratio);
      const resolution = String(body.resolution || "768P");
      const model = String(body.model || "MiniMax-H3");
      const id = randomUUID();
      const dir = path.join(JOBS_ROOT, id);
      await fsp.mkdir(dir, { recursive: true });
      await fsp.writeFile(path.join(dir, "prompt.txt"), prompt + "\n", "utf8");
      const job = { id, dir, params: { model, duration, aspectRatio, resolution, megapixels: resolutionToMegapixels(resolution), prompt }, status: "queued", stage: "queued", createdAt: new Date().toISOString(), updatedAt: new Date().toISOString() };
      jobs.set(id, job);
      queue.push(id);
      void pump();
      log(`[${id}] queued`, JSON.stringify(job.params));
      return sendJson(res, 200, { task_id: id, task: publicTask(job) });
    }
    const queryMatch = url.pathname.match(/^\/v2\/query\/video_generation\/([A-Za-z0-9_-]+)$/);
    if (req.method === "GET" && queryMatch) {
      const job = jobs.get(queryMatch[1]);
      if (!job) return sendJson(res, 404, { error: { message: "task not found" } });
      return sendJson(res, 200, { task: publicTask(job) });
    }
    const fileMatch = url.pathname.match(/^\/files\/([A-Za-z0-9_-]+)\.mp4$/);
    if (req.method === "GET" && fileMatch) {
      const job = jobs.get(fileMatch[1]);
      if (!job || job.status !== "succeeded" || !job.videoPath) return sendJson(res, 404, { error: { message: "video not found" } });
      const stat = await fsp.stat(job.videoPath);
      res.writeHead(200, { "content-type": "video/mp4", "content-length": stat.size, "cache-control": "no-store" });
      fs.createReadStream(job.videoPath).pipe(res);
      return;
    }
    return sendJson(res, 404, { error: { message: "not found" } });
  } catch (e) {
    return sendJson(res, e?.status || 500, { error: { message: e?.message || String(e) } });
  }
});
server.requestTimeout = 0;
server.headersTimeout = 0;
await fsp.mkdir(JOBS_ROOT, { recursive: true });
server.listen(PORT, HOST, () => log(`h3-minimax-bridge listening on http://${HOST}:${PORT}`));
