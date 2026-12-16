#!/usr/bin/env node
/**
 * 本地 H3 桥接服务（给 Toonflow 的自定义媒体 Provider 调用）。
 *
 * 职责：接收 Toonflow 的视频生成请求 → 调用项目已有 h3-cloud.mjs →
 * 优云 5090 自动开机、准备 Runtime、生成、下载、自动关机。
 *
 * 监听：127.0.0.1:18900（可用 H3_BRIDGE_HOST / H3_BRIDGE_PORT 覆盖）
 * 接口：
 *   GET  /health
 *   POST /jobs            { prompt, aspectRatio, durationSeconds, megapixels,
 *                           firstFrame?, lastFrame?, images?, references? }
 *   GET  /jobs/:id        任务状态
 *   GET  /jobs/:id/video  成片 MP4（供 Toonflow 下载）
 */

import http from "node:http";
import fs from "node:fs";
import fsp from "node:fs/promises";
import path from "node:path";
import { spawn } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const H3_CLOUD = path.join(
  ROOT,
  "vendor/MiniMax-H3-Cloud/plugins/minimax-h3-cloud/runtime/scripts/h3-cloud.mjs",
);
const H3_CONFIG = path.join(ROOT, "config/minimax-h3-cloud/config.json");
const JOBS_ROOT = path.join(ROOT, "data/h3-bridge/jobs");
const LOGS_ROOT = path.join(ROOT, "logs");
const HOST = process.env.H3_BRIDGE_HOST || "127.0.0.1";
const PORT = Number(process.env.H3_BRIDGE_PORT || 18900);
const MAX_BODY = 120 * 1024 * 1024;

const jobs = new Map();
const queue = [];
let activeId = null;

function log(...args) {
  console.log(new Date().toISOString(), ...args);
}

function envForH3() {
  const scriptsDir = path.join(ROOT, ".venv/Scripts");
  return {
    ...process.env,
    COMPSHARE_CONFIG_FILE: path.join(ROOT, "config/compshare/config.json"),
    XDG_CONFIG_HOME: path.join(ROOT, "config"),
    XDG_DATA_HOME: path.join(ROOT, "data"),
    XDG_STATE_HOME: path.join(ROOT, "state"),
    COMPSHARE_CLI_PATH: path.join(scriptsDir, "compshare.exe"),
    MINIMAX_H3_SSH_ASKPASS_PATH: path.join(scriptsDir, "compshare-ssh-askpass.exe"),
    MINIMAX_H3_COMFY_USER_DIR: path.join(ROOT, "config/comfyui-user"),
    PATH: `${scriptsDir}${path.delimiter}${process.env.PATH || ""}`,
  };
}

function publicJob(job) {
  return {
    id: job.id,
    status: job.status,
    stage: job.stage,
    error: job.error,
    createdAt: job.createdAt,
    updatedAt: job.updatedAt,
    result: job.result,
  };
}

function setStage(job, text) {
  job.stage = text;
  job.updatedAt = new Date().toISOString();
}

function readJsonBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on("data", (chunk) => {
      size += chunk.length;
      if (size > MAX_BODY) {
        reject(Object.assign(new Error("请求体过大"), { status: 413 }));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on("end", () => {
      try {
        resolve(JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}"));
      } catch {
        reject(Object.assign(new Error("JSON 格式错误"), { status: 400 }));
      }
    });
    req.on("error", reject);
  });
}

async function writeBase64Image(value, destination) {
  if (!value) return null;
  if (typeof value !== "object") throw new Error("图片格式无效");
  if (value.data) {
    const raw = String(value.data).replace(/^data:[^;]+;base64,/, "");
    await fsp.writeFile(destination, Buffer.from(raw, "base64"));
    return destination;
  }
  throw new Error("当前仅支持 base64 图片输入");
}

function stageFromLine(job, line) {
  if (line.includes("自动启动") || line.includes("正在等待 Runtime Transport")) setStage(job, "正在启动云实例 / 等待传输");
  else if (line.includes("Runtime 准备完成") || line.includes("Runtime 已准备")) setStage(job, "准备 ComfyUI Runtime");
  else if (line.includes("正在等待 ComfyUI")) setStage(job, "等待 ComfyUI 就绪");
  else if (line.includes("任务已提交")) setStage(job, "已提交生成任务");
  else if (line.includes("视频已下载")) setStage(job, "视频已下载");
  else if (line.includes("正在执行任务后的 GPU 关机") || line.includes("实例状态：stopped")) setStage(job, "关闭云实例");
}

async function findVideo(dir) {
  const entries = await fsp.readdir(dir, { withFileTypes: true }).catch(() => []);
  for (const entry of entries) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      const found = await findVideo(full);
      if (found) return found;
    } else if (entry.isFile() && /\.mp4$/i.test(entry.name)) {
      return full;
    }
  }
  return null;
}

async function runJob(job) {
  const started = Date.now();
  job.status = "running";
  setStage(job, "排队启动 h3-cloud.mjs");
  const jobDir = job.dir;
  const outDir = path.join(jobDir, "outputs");
  await fsp.mkdir(outDir, { recursive: true });

  const args = [
    H3_CLOUD,
    "generate",
    "--config",
    H3_CONFIG,
    "--aspect-ratio",
    job.params.aspectRatio,
    "--duration-seconds",
    String(job.params.durationSeconds),
    "--megapixels",
    String(job.params.megapixels),
    "--prompt-file",
    path.join(jobDir, "prompt.txt"),
    "--output-dir",
    outDir,
    "--timeout-seconds",
    "1200",
    "--poll-seconds",
    "5",
  ];
  if (job.firstFrame) args.push("--first-frame-image", job.firstFrame);
  if (job.lastFrame) args.push("--last-frame-image", job.lastFrame);
  for (const ref of job.references || []) args.push("--reference-image", ref);

  log(`[${job.id}] start:`, JSON.stringify(job.params));
  const logPath = path.join(jobDir, "h3-cloud.log");
  const logStream = fs.createWriteStream(logPath, { flags: "a" });
  const child = spawn(process.env.H3_NODE_PATH || "node", args, {
    cwd: ROOT,
    env: envForH3(),
    stdio: ["ignore", "pipe", "pipe"],
  });
  job.child = child;

  const onData = (buf) => {
    const text = buf.toString("utf8");
    logStream.write(text);
    for (const line of text.split(/\r?\n/)) {
      if (line.trim()) {
        log(`[${job.id}] ${line}`);
        stageFromLine(job, line);
      }
    }
  };
  child.stdout.on("data", onData);
  child.stderr.on("data", onData);

  const code = await new Promise((resolve) => {
    child.on("error", (err) => {
      job.error = `无法启动 node: ${err.message}`;
      resolve(-1);
    });
    child.on("close", (c) => resolve(c ?? -1));
  });
  logStream.end();
  job.child = null;

  if (code === 0) {
    const video = await findVideo(outDir);
    if (video) {
      job.status = "succeeded";
      job.result = {
        videoPath: video,
        fileName: path.basename(video),
        elapsedSeconds: Math.round((Date.now() - started) / 1000),
      };
      setStage(job, "完成");
      log(`[${job.id}] succeeded: ${video}`);
      return;
    }
    job.error = "h3-cloud 已退出但未找到 MP4 文件";
  } else if (!job.error) {
    const tail = (await fsp.readFile(logPath, "utf8").catch(() => "")).trim().split(/\r?\n/).slice(-12).join("\n");
    job.error = `h3-cloud 退出码 ${code}\n${tail}`;
  }
  job.status = "failed";
  setStage(job, "失败");
  job.updatedAt = new Date().toISOString();
  log(`[${job.id}] failed: ${job.error?.split("\n")[0]}`);
}

async function pump() {
  if (activeId) return;
  const nextId = queue.shift();
  if (!nextId) return;
  const job = jobs.get(nextId);
  if (!job) {
    void pump();
    return;
  }
  activeId = nextId;
  try {
    await runJob(job);
  } catch (error) {
    job.status = "failed";
    job.error = error?.message || String(error);
    job.updatedAt = new Date().toISOString();
  } finally {
    activeId = null;
    void pump();
  }
}

async function createJob(body) {
  const prompt = typeof body.prompt === "string" ? body.prompt.trim() : "";
  if (!prompt) throw Object.assign(new Error("prompt 不能为空"), { status: 400 });
  const durationSeconds = Number(body.durationSeconds ?? 5);
  if (!Number.isFinite(durationSeconds) || durationSeconds < 2 || durationSeconds > 15) {
    throw Object.assign(new Error("durationSeconds 必须在 2–15 秒之间"), { status: 400 });
  }
  const megapixels = Number(body.megapixels ?? 0.4);
  if (!Number.isFinite(megapixels) || megapixels < 0.2 || megapixels > 1.0) {
    throw Object.assign(new Error("megapixels 必须在 0.2–1.0 之间"), { status: 400 });
  }
  const aspectRatio = String(body.aspectRatio || "16:9");

  const id = randomUUID();
  const dir = path.join(JOBS_ROOT, id);
  const inputsDir = path.join(dir, "inputs");
  await fsp.mkdir(inputsDir, { recursive: true });
  await fsp.writeFile(path.join(dir, "prompt.txt"), prompt + "\n", "utf8");

  const job = {
    id,
    dir,
    prompt,
    firstFrame: null,
    lastFrame: null,
    references: [],
    params: { prompt, aspectRatio, durationSeconds, megapixels },
    status: "queued",
    stage: "排队中",
    error: null,
    result: null,
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
  };

  try {
    if (body.firstFrame) {
      job.firstFrame = await writeBase64Image(body.firstFrame, path.join(inputsDir, "first-frame.png"));
    }
    if (body.lastFrame) {
      job.lastFrame = await writeBase64Image(body.lastFrame, path.join(inputsDir, "last-frame.png"));
    }
    const refs = Array.isArray(body.references) ? body.references : Array.isArray(body.images) ? body.images : [];
    for (let i = 0; i < refs.length && i < 9; i += 1) {
      const saved = await writeBase64Image(refs[i], path.join(inputsDir, `reference-${i + 1}.png`));
      if (saved) job.references.push(saved);
    }
  } catch (error) {
    await fsp.rm(dir, { recursive: true, force: true });
    throw Object.assign(error instanceof Error ? error : new Error(String(error)), { status: 400 });
  }

  jobs.set(id, job);
  queue.push(id);
  void pump();
  return publicJob(job);
}

function sendJson(res, status, data) {
  const body = JSON.stringify(data, null, 2);
  res.writeHead(status, { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" });
  res.end(body);
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url || "/", `http://${req.headers.host || "127.0.0.1"}`);
  const pathname = url.pathname;
  try {
    if (req.method === "GET" && pathname === "/health") {
      return sendJson(res, 200, {
        ok: true,
        service: "h3-bridge",
        queueLength: queue.length,
        activeJob: activeId,
        jobs: jobs.size,
        h3Cloud: H3_CLOUD,
        hasConfig: fs.existsSync(H3_CONFIG),
      });
    }
    if (req.method === "POST" && pathname === "/jobs") {
      const body = await readJsonBody(req);
      const job = await createJob(body);
      return sendJson(res, 201, { ok: true, jobId: job.id, status: job.status });
    }
    const jobMatch = pathname.match(/^\/jobs\/([0-9a-fA-F-]+)$/);
    if (req.method === "GET" && jobMatch) {
      const job = jobs.get(jobMatch[1]);
      if (!job) return sendJson(res, 404, { ok: false, error: "任务不存在" });
      return sendJson(res, 200, publicJob(job));
    }
    const videoMatch = pathname.match(/^\/jobs\/([0-9a-fA-F-]+)\/video$/);
    if (req.method === "GET" && videoMatch) {
      const job = jobs.get(videoMatch[1]);
      if (!job || job.status !== "succeeded" || !job.result?.videoPath) {
        return sendJson(res, 404, { ok: false, error: "视频尚未生成或任务不存在" });
      }
      const stat = await fsp.stat(job.result.videoPath);
      res.writeHead(200, {
        "Content-Type": "video/mp4",
        "Content-Length": stat.size,
        "Content-Disposition": `inline; filename="${job.result.fileName || "video.mp4"}"`,
      });
      fs.createReadStream(job.result.videoPath).pipe(res);
      return;
    }
    return sendJson(res, 404, { ok: false, error: "not found" });
  } catch (error) {
    const status = error?.status || 500;
    return sendJson(res, status, { ok: false, error: error?.message || String(error) });
  }
});
server.requestTimeout = 0;
server.headersTimeout = 0;

await fsp.mkdir(JOBS_ROOT, { recursive: true });
await fsp.mkdir(LOGS_ROOT, { recursive: true });
server.listen(PORT, HOST, () => {
  log(`h3-bridge listening on http://${HOST}:${PORT}`);
  log(`project root: ${ROOT}`);
});
