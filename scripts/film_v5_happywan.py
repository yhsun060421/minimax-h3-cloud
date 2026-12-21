#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《白手套》V5 火龙 HappyWan official 视频生成客户端。

- 凭证只从 config/hualong/config.json 读取，任何日志/输出都不打印 apiKey。
- 创建任务：POST /v1/videos/generations
  字段：model / prompt / duration(4-45 整数) / aspect_ratio / resolution / 可选 image（data URL 或 URL）。
- 查询：GET /v1/videos/generations/{id}；下载：GET /v1/videos/generations/{id}/content（未就绪 409）。
- 注意：状态字段可能滞后，轮询时若 status 仍为 pending 但 content 已返回 200，则以实际 MP4 为准。
- 图片输入实测：`image` 字段接受 1280x720 JPEG data URL；本客户端只使用已验证的 `image` 字段。
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "hualong" / "config.json"
FFPROBE = ROOT / "tools/ffmpeg/bin/ffprobe.exe"
MODEL = "HappyWan official"
CONTENT_URL = None  # 运行期按配置填充


def load_cfg() -> dict:
    """读取火龙凭证；只返回配置，不打印密钥。"""
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if not cfg.get("baseUrl") or not cfg.get("apiKey"):
        raise RuntimeError("config/hualong/config.json 缺少 baseUrl/apiKey")
    return cfg


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def image_to_data_url(image_path: str | Path, size: tuple[int, int] = (1280, 720), quality: int = 82):
    """把参考图裁切/缩放到目标 16:9 分辨率并转成 JPEG data URL（不写入磁盘）。"""
    from PIL import Image

    p = Path(image_path)
    if not p.is_file():
        raise FileNotFoundError(f"参考图不存在：{p}")
    im = Image.open(p).convert("RGB")
    tw, th = size
    # 中心裁切到目标宽高比，再统一缩放
    src_ratio = im.width / im.height
    dst_ratio = tw / th
    if abs(src_ratio - dst_ratio) > 1e-3:
        if src_ratio > dst_ratio:
            nw = int(round(im.height * dst_ratio))
            left = (im.width - nw) // 2
            im = im.crop((left, 0, left + nw, im.height))
        else:
            nh = int(round(im.width / dst_ratio))
            top = (im.height - nh) // 2
            im = im.crop((0, top, im.width, top + nh))
    im = im.resize((tw, th), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality)
    raw = buf.getvalue()
    return "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii"), sha_bytes(raw), len(raw)


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"Accept": "application/json"})
    return s


class HappyWanError(RuntimeError):
    pass


class HappyWanClient:
    """最小可重试的 HappyWan official 客户端。"""

    def __init__(self, cfg: dict | None = None, timeout: int = 120):
        self.cfg = cfg or load_cfg()
        self.base = self.cfg["baseUrl"].rstrip("/")
        self.timeout = timeout
        self.session = _session()
        self.session.headers.update({"Authorization": "Bearer " + self.cfg["apiKey"]})

    # ---------- 基础 HTTP（幂等请求自动重试） ----------
    def _request(self, method: str, url: str, *, json_body: dict | None = None, stream: bool = False,
                 timeout: int | None = None, max_tries: int = 4, is_submit: bool = False):
        delay = 5
        last_exc = None
        for attempt in range(1, max_tries + 1):
            try:
                r = self.session.request(method, url, json=json_body, stream=stream,
                                         timeout=timeout or self.timeout)
                if r.status_code in (429, 500, 502, 503, 504, 520, 522, 524):
                    last_exc = HappyWanError(f"HTTP {r.status_code}: {r.text[:300]}")
                    if attempt < max_tries:
                        time.sleep(delay)
                        delay = min(delay * 2, 60)
                        continue
                return r
            except (requests.ConnectionError, requests.Timeout, requests.exceptions.SSLError) as exc:
                last_exc = exc
                # 提交接口超时可能已在服务端创建任务：重试会多花钱，因此提交只重试一次网络错误。
                if is_submit and attempt >= 2:
                    raise HappyWanError(f"提交请求网络异常（可能已创建任务，请人工确认）：{type(exc).__name__}") from exc
                if attempt < max_tries:
                    time.sleep(delay)
                    delay = min(delay * 2, 60)
                    continue
        raise HappyWanError(f"请求失败：{type(last_exc).__name__}: {last_exc}")

    # ---------- 创建任务 ----------
    def submit(self, prompt: str, duration: int, *, aspect_ratio: str = "16:9", resolution: str = "720p",
               image_path: str | Path | None = None, image_url: str | None = None,
               extra: dict | None = None) -> dict:
        prompt = (prompt or "").strip()
        if not prompt:
            raise ValueError("prompt 不能为空")
        if len(prompt) > 20000:
            raise ValueError("prompt 超过 20000 字符限制")
        if not isinstance(duration, int) or not 4 <= duration <= 45:
            raise ValueError("duration 必须是 4-45 的整数秒")
        payload = {
            "model": MODEL,
            "prompt": prompt,
            "duration": int(duration),
            "aspect_ratio": aspect_ratio,
            "resolution": resolution,
        }
        image_meta = None
        if image_url:
            payload["image"] = image_url
        elif image_path:
            data_url, img_sha, img_bytes = image_to_data_url(image_path)
            payload["image"] = data_url
            image_meta = {"path": str(Path(image_path).resolve()), "source_sha256": sha_file(Path(image_path)),
                          "resized_jpeg_bytes": img_bytes, "resized_jpeg_sha256": img_sha}
        if extra:
            for k, v in extra.items():
                if k not in payload and v is not None:
                    payload[k] = v
        r = self._request("POST", f"{self.base}/v1/videos/generations", json_body=payload,
                          timeout=180, is_submit=True)
        if r.status_code != 200:
            raise HappyWanError(f"创建任务失败 HTTP {r.status_code}: {r.text[:500]}")
        body = r.json()
        if not body.get("id"):
            raise HappyWanError(f"创建任务响应缺少 id: {str(body)[:300]}")
        if image_meta:
            body = dict(body)
            body["_image_input"] = image_meta
        return body

    # ---------- 查询 / 下载 ----------
    def status(self, task_id: str) -> dict:
        r = self._request("GET", f"{self.base}/v1/videos/generations/{task_id}", timeout=60, max_tries=3)
        if r.status_code != 200:
            raise HappyWanError(f"查询任务失败 HTTP {r.status_code}: {r.text[:300]}")
        return r.json()

    def content(self, task_id: str, output: str | Path) -> dict:
        """下载 MP4；未就绪返回 409 时抛出带 not_ready 标记的异常。"""
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        r = self._request("GET", f"{self.base}/v1/videos/generations/{task_id}/content", stream=True,
                          timeout=120, max_tries=4)
        if r.status_code == 409:
            raise HappyWanError(f"视频未就绪（409）：{r.text[:200]}")
        if r.status_code != 200:
            raise HappyWanError(f"下载视频失败 HTTP {r.status_code}: {r.text[:300]}")
        tmp = output.with_name(output.name + ".part")
        size = 0
        try:
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(1024 * 256):
                    if chunk:
                        f.write(chunk)
                        size += len(chunk)
        except requests.RequestException as exc:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            raise HappyWanError(f"下载视频流中断：{type(exc).__name__}（已下 {size} bytes）") from exc
        if size < 10000:
            tmp.unlink(missing_ok=True)
            raise HappyWanError(f"下载的视频过小（{size} bytes），视为失败")
        os.replace(tmp, output)
        return {"path": str(output.resolve()), "bytes": size, "sha256": sha_file(output)}


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def probe_video(path: str | Path) -> dict:
    """用项目内 ffprobe 读取视频流信息。"""
    import subprocess

    r = subprocess.run([str(FFPROBE), "-v", "error", "-show_entries",
                        "stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,duration:format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True)
    if r.returncode != 0:
        raise HappyWanError(f"ffprobe 失败：{r.stderr[-300:]}")
    data = json.loads(r.stdout)
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    if not video or not int(video.get("width") or 0) or not int(video.get("height") or 0):
        raise HappyWanError("输出文件没有有效视频流")
    return {"width": int(video["width"]), "height": int(video["height"]),
            "r_frame_rate": video.get("r_frame_rate"), "nb_frames": video.get("nb_frames"),
            "video_duration": video.get("duration"),
            "format_duration": data.get("format", {}).get("duration"),
            "streams": data.get("streams", [])}


def generate_one(client: HappyWanClient, prompt: str, duration: int, out: Path, *,
                 image_path: str | Path | None = None, aspect_ratio: str = "16:9",
                 resolution: str = "720p", poll_interval: int = 12, max_wait: int = 3600,
                 log=print, extra: dict | None = None, state_path: Path | None = None,
                 existing_task_id: str | None = None, existing_record: dict | None = None,
                 max_pending_seconds: int = 1200) -> dict:
    """创建任务并轮询下载，返回任务记录（不包含任何密钥）。"""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    # 已有有效文件则直接复用（断点续跑）
    if out.is_file() and out.stat().st_size > 10000:
        try:
            meta = probe_video(out)
            return {"task_id": None, "reused": True, "output": str(out.resolve()),
                    "sha256": sha_file(out), "bytes": out.stat().st_size, "probe": meta}
        except Exception:
            pass
    t0 = time.monotonic()
    if existing_task_id:
        task_id = existing_task_id
        record = dict(existing_record or {})
        record.setdefault("prompt_sha256", hashlib.sha256(prompt.encode("utf-8")).hexdigest())
        record["task_id"] = task_id
        record["resumed_existing_task"] = True
        log(f"  续接已有 HappyWan 任务 {task_id}（避免重复提交）")
    else:
        sub = client.submit(prompt, duration, aspect_ratio=aspect_ratio, resolution=resolution,
                            image_path=image_path, extra=extra)
        task_id = sub["id"]
        record = {"task_id": task_id, "submitted_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                  "requested_duration": duration, "aspect_ratio": aspect_ratio, "resolution": resolution,
                  "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
                  "model": MODEL, "image_input": sub.get("_image_input")}
        if sub.get("_image_input"):
            record["input_image_sha256"] = sub["_image_input"].get("source_sha256")
        if state_path:
            atomic_json(state_path, {**record, "status": "submitted"})
        log(f"  已提交 HappyWan 任务 {task_id}（{duration}s/{resolution}/{aspect_ratio}）")
    last_status = None
    next_content_probe = time.monotonic() + 60  # 状态可能滞后，60 秒后可尝试 content
    missing_streak = 0  # 连续 404/not_found 计数：中转站重启或任务丢失时快速失败并重提
    while True:
        if time.monotonic() - t0 > max_wait:
            raise HappyWanError(f"任务 {task_id} 超过 {max_wait}s 未完成")
        status_missing = False
        pending_too_long = False
        try:
            st = client.status(task_id)
            missing_streak = 0
            s = st.get("status")
            if s != last_status:
                log(f"  任务 {task_id} 状态：{s}")
                last_status = s
            if s in ("failed", "error", "cancelled", "canceled"):
                raise HappyWanError(f"任务 {task_id} 失败：{json.dumps(st, ensure_ascii=False)[:500]}")
            done = s in ("done", "completed", "succeeded", "success")
            if not done and record.get("submitted_at"):
                try:
                    age = time.time() - time.mktime(time.strptime(record["submitted_at"], "%Y-%m-%dT%H:%M:%S"))
                    if age > max_pending_seconds:
                        pending_too_long = True
                        log(f"  任务 {task_id} 已 pending {age:.0f}s（超过 {max_pending_seconds}s），视为上游卡住")
                except Exception:
                    pass
        except HappyWanError as exc:
            msg = str(exc)
            status_missing = ("404" in msg or "not_found" in msg)
            if status_missing:
                missing_streak += 1
                log(f"  查询返回 404（第 {missing_streak} 次）：任务 {task_id} 可能因中转站重启/实例切换暂时不可见")
                if missing_streak >= 12:
                    raise HappyWanError(f"任务 {task_id} 记录连续 404 丢失，重新提交") from exc
            else:
                # 查询偶发网络问题：不立即判定失败，继续重试
                log(f"  查询状态异常，稍后重试：{exc}")
            st = {}
            done = False
        if done or time.monotonic() >= next_content_probe:
            try:
                got = client.content(task_id, out)
                probe = probe_video(out)
                record.update({"status": "done", "output": str(out.resolve()), "bytes": got["bytes"],
                               "sha256": got["sha256"], "probe": probe,
                               "elapsed_seconds": round(time.monotonic() - t0, 1),
                               "final_status": (st or {}).get("status"),
                               "video_meta": (st or {}).get("video")})
                if state_path:
                    atomic_json(state_path, record)
                log(f"  任务 {task_id} 下载完成：{probe['width']}x{probe['height']} "
                    f"{probe.get('format_duration')}s -> {out.name}")
                return record
            except HappyWanError as exc:
                msg = str(exc)
                if "未就绪" not in msg and "409" not in msg:
                    if "404" in msg or "not_found" in msg:
                        missing_streak += 1
                        log(f"  下载返回 404（第 {missing_streak} 次）：任务 {task_id}")
                        if missing_streak >= 12:
                            raise HappyWanError(f"任务 {task_id} 内容连续 404 丢失，重新提交") from exc
                    else:
                        log(f"  下载异常：{msg}")
                next_content_probe = time.monotonic() + 30
        if pending_too_long:
            raise HappyWanError(f"任务 {task_id} 长时间 pending 未完成，重新提交")
        if missing_streak >= 12:
            raise HappyWanError(f"任务 {task_id} 持续 404 丢失")
        time.sleep(poll_interval)


def atomic_json(path: str | Path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main(argv=None):
    ap = argparse.ArgumentParser(description="火龙 HappyWan official 客户端")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("submit", help="提交单个任务")
    s.add_argument("--prompt-file", required=True)
    s.add_argument("--duration", type=int, default=4)
    s.add_argument("--aspect-ratio", default="16:9")
    s.add_argument("--resolution", default="720p")
    s.add_argument("--image")
    s.add_argument("--state", type=Path)
    s.add_argument("--output", type=Path, help="若提供则轮询并下载到该路径")
    g = sub.add_parser("status")
    g.add_argument("--id", required=True)
    c = sub.add_parser("content")
    c.add_argument("--id", required=True)
    c.add_argument("--output", required=True)
    a = ap.parse_args(argv)
    client = HappyWanClient()
    if a.cmd == "submit":
        prompt = Path(a.prompt_file).read_text(encoding="utf-8")
        if a.output:
            rec = generate_one(client, prompt, a.duration, a.output, image_path=a.image,
                               aspect_ratio=a.aspect_ratio, resolution=a.resolution, state_path=a.state)
            print(json.dumps(rec, ensure_ascii=False, indent=2))
        else:
            sub_resp = client.submit(prompt, a.duration, aspect_ratio=a.aspect_ratio,
                                     resolution=a.resolution, image_path=a.image)
            if a.state:
                atomic_json(a.state, sub_resp)
            print(json.dumps({k: v for k, v in sub_resp.items() if k != "_image_input"}, ensure_ascii=False, indent=2))
    elif a.cmd == "status":
        print(json.dumps(client.status(a.id), ensure_ascii=False, indent=2))
    elif a.cmd == "content":
        got = client.content(a.id, a.output)
        got["probe"] = probe_video(a.output)
        print(json.dumps(got, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
