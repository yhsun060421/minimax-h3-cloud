#!/usr/bin/env python3
"""MiniMax H3 提示词重写器（pytraveler/MiniMax-H3-Prompt-Rewriter 的本地命令行入口）。

用法示例：
  python scripts/h3_prompt.py profiles
  python scripts/h3_prompt.py build --prompt-file tmp/draft.txt --task T2VA --duration 10 --aspect-ratio 16:9
  python scripts/h3_prompt.py rewrite --prompt-file tmp/draft.txt --task T2VA --duration 10 --aspect-ratio 16:9 --profile deepseek
  python scripts/h3_prompt.py check --prompt-file data/prompt-rewriter/xxx/prompt.txt --task T2VA --duration 10

说明：
- 使用 vendor/MiniMax-H3-Prompt-Rewriter 的官方实现（MIT）直接调用其 API Writer / Guide Prompt 逻辑。
- 不依赖完整 ComfyUI；配置与官方写作指南保存在 config/comfyui-user 内。
- API Key 通过环境变量提供（默认 profile `deepseek` 使用 DEEPSEEK_API_KEY），不会写入任何文件。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHIM_DIR = ROOT / "scripts" / "comfy_shim"
VENDOR_DIR = ROOT / "vendor" / "MiniMax-H3-Prompt-Rewriter"
OUTPUT_ROOT = ROOT / "data" / "prompt-rewriter"
USER_DIR = Path(os.environ.get("MINIMAX_H3_COMFY_USER_DIR") or (ROOT / "config" / "comfyui-user"))

for p in (str(SHIM_DIR), str(VENDOR_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("MINIMAX_H3_COMFY_USER_DIR", str(USER_DIR))

from minimax_h3_rewriter import api_config, api_contract, api_secrets, api_text, checks, fields, guide_prompt, guides  # noqa: E402
from minimax_h3_rewriter.api_client import ApiClient, ApiError  # noqa: E402


def _read_text(args) -> str:
    if getattr(args, "prompt", None):
        return args.prompt
    path = Path(args.prompt_file)
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise SystemExit(f"提示词文件为空：{path}")
    return text


def _parse_references(args):
    if not getattr(args, "references_json", None):
        return ()
    raw = args.references_json
    path = Path(raw)
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
    else:
        data = json.loads(raw)
    if isinstance(data, dict):
        data = data.get("references", [])
    refs = []
    for item in data:
        refs.append(api_contract.ReferenceSpec(
            slot=item["slot"],
            role=item["role"],
            kind=item["kind"],
            description=item.get("description", ""),
            instruction=item.get("instruction", ""),
        ))
    return tuple(refs)


def _build_job(args, prompt_text: str):
    guide_kind = guide_prompt.GUIDE_FOR_MODE[args.task]
    guide_text = guides.text(guide_kind, auto_download=True)
    references = _parse_references(args)
    generation_kwargs = {"max_tokens": args.max_tokens}
    if args.temperature >= 0:
        generation_kwargs["temperature"] = args.temperature
    options = {
        "duration": args.duration,
        "aspect_ratio": args.aspect_ratio,
        "references": references,
        "validation": args.validation,
        "response_format": args.response_format,
        "generation": api_contract.Generation(**generation_kwargs),
        "model": args.model or "",
        "media_mode": "descriptions" if references else "native",
    }
    system_prompt = ""
    if getattr(args, "system_prompt_file", None):
        system_prompt = Path(args.system_prompt_file).read_text(encoding="utf-8")
    job = api_contract.make_job(
        profile_id=args.profile,
        prompt=prompt_text,
        task=args.task,
        guide=guide_text,
        system_prompt=system_prompt,
        **options,
    )
    return job, guide_kind


def _save_request(out_dir: Path, job, args, prompt_text: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "request.json").write_text(json.dumps({
        "profile_id": job.profile_id,
        "task": job.task,
        "model": job.model,
        "aspect_ratio": job.aspect_ratio,
        "duration": job.duration,
        "validation": job.validation,
        "response_format": job.response_format,
        "prompt": prompt_text,
        "messages": job.messages(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")


def _out_dir(args, task: str) -> Path:
    if getattr(args, "output_dir", None):
        d = Path(args.output_dir)
        if not d.is_absolute():
            d = ROOT / d
        return d
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return OUTPUT_ROOT / f"{stamp}-{task}"


def cmd_profiles(_args):
    profiles = api_config.load_profiles(USER_DIR)
    for p in profiles.profiles:
        secret = f"{p.secret.kind}:{p.secret.name}" if p.secret.kind != "none" else "none"
        print(f"{p.id} | {p.name} | model={p.model} | {p.base_url} | secret={secret} | modalities={','.join(sorted(p.capabilities.modalities))}")
    return 0


def cmd_guides(args):
    for kind in ([args.kind] if args.kind else ["base", "ref"]):
        path = guides.ensure(kind, auto_download=True)
        print(f"{kind}: {path}")
    return 0


def cmd_build(args):
    prompt_text = _read_text(args)
    job, guide_kind = _build_job(args, prompt_text)
    out = _out_dir(args, args.task)
    _save_request(out, job, args, prompt_text)
    msgs = job.messages()
    (out / "system_prompt.txt").write_text(msgs[0]["content"], encoding="utf-8")
    (out / "user_prompt.txt").write_text(msgs[1]["content"], encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "task": job.task,
        "guide": guide_kind,
        "profile_id": job.profile_id,
        "output_dir": str(out),
        "files": ["request.json", "system_prompt.txt", "user_prompt.txt"],
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_rewrite(args):
    prompt_text = _read_text(args)
    job, _ = _build_job(args, prompt_text)
    profiles = api_config.load_profiles(USER_DIR)
    resolver = api_secrets.SecretResolver(USER_DIR)
    client = ApiClient(profiles, authorize=resolver, timeout=(5.0, min(60.0, float(args.timeout_seconds))),
                       deadline=float(args.timeout_seconds))
    written = api_text.write(job, client, repair_once=bool(args.repair_once))
    reading = written.reading
    out = _out_dir(args, args.task)
    out.mkdir(parents=True, exist_ok=True)
    _save_request(out, job, args, prompt_text)
    (out / "prompt.txt").write_text(reading.text, encoding="utf-8")
    (out / "sections.json").write_text(json.dumps(reading.sections, ensure_ascii=False, indent=2), encoding="utf-8")
    findings = checks.describe(reading.issues)
    (out / "findings.txt").write_text(findings, encoding="utf-8")
    (out / "report.json").write_text(written.report, encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "task": job.task,
        "profile_id": job.profile_id,
        "output_dir": str(out),
        "prompt_file": str(out / "prompt.txt"),
        "findings": findings,
        "report_file": str(out / "report.json"),
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_check(args):
    text = _read_text(args)
    names = guide_prompt.FIELDS_FOR_MODE[args.task]
    _head, sections = fields.split_sections(text, names, fallback=guide_prompt.BODY_FIELD[args.task])
    issues = checks.describe(checks.review(text, sections, names, task=args.task, duration=args.duration))
    out = None
    if args.output_dir:
        out = _out_dir(args, args.task)
        out.mkdir(parents=True, exist_ok=True)
        (out / "sections.json").write_text(json.dumps(sections, ensure_ascii=False, indent=2), encoding="utf-8")
        (out / "findings.txt").write_text(issues, encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "task": args.task,
        "sections": sections,
        "findings": issues,
        "output_dir": str(out) if out else None,
    }, ensure_ascii=False, indent=2))
    return 0


def add_common(p):
    p.add_argument("--prompt", help="直接传入普通提示词文本")
    p.add_argument("--prompt-file", help="从 UTF-8 文本文件读取普通提示词")
    p.add_argument("--task", default="T2VA", choices=list(guide_prompt.ALL_MODES), help="T2VA / I2VA / FL2VA / L2VA / Ref2VA")
    p.add_argument("--duration", type=float, default=10.0, help="目标视频时长（秒）")
    p.add_argument("--aspect-ratio", default="16:9", help="画幅，如 16:9、9:16、1:1")
    p.add_argument("--references-json", help="参考素材元数据 JSON 文件路径或 JSON 字符串（Ref2VA/I2VA/FL2VA/L2VA 用）")
    p.add_argument("--profile", default="deepseek", help="API provider profile id（默认 deepseek）")
    p.add_argument("--model", default="", help="覆盖 profile 默认模型 ID（必须在 profile 的允许列表中）")
    p.add_argument("--max-tokens", type=int, default=4096)
    p.add_argument("--temperature", type=float, default=-1.0, help="-1 使用服务端默认")
    p.add_argument("--timeout-seconds", type=float, default=180.0)
    p.add_argument("--validation", default="h3", choices=["h3", "custom"])
    p.add_argument("--response-format", default="text", choices=["text", "json_object", "json_schema"])
    p.add_argument("--system-prompt-file", help="替换默认 guide system prompt 的文件")
    p.add_argument("--output-dir", help="输出目录（默认 data/prompt-rewriter/<时间>-<task>）")


def main(argv=None):
    parser = argparse.ArgumentParser(description="MiniMax H3 提示词重写器本地 CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    pp = sub.add_parser("profiles", help="列出已配置的 API profiles（不显示任何密钥）")
    pp.set_defaults(func=cmd_profiles)

    pg = sub.add_parser("guides", help="下载/检查官方写作指南")
    pg.add_argument("--kind", choices=["base", "ref"], help="只处理指定指南")
    pg.set_defaults(func=cmd_guides)

    pb = sub.add_parser("build", help="不调用 API，只生成官方 guide 的 system/user prompt")
    add_common(pb)
    pb.set_defaults(func=cmd_build)

    pr = sub.add_parser("rewrite", help="调用已配置的 LLM API，把普通提示词改写为 H3 官方结构提示词")
    add_common(pr)
    pr.add_argument("--repair-once", action="store_true", help="允许最多一次额外的格式修复请求")
    pr.set_defaults(func=cmd_rewrite)

    pc = sub.add_parser("check", help="按 H3 官方规则检查已有提示词并拆出字段")
    pc.add_argument("--prompt", help="提示词文本")
    pc.add_argument("--prompt-file", help="提示词文件路径")
    pc.add_argument("--task", default="T2VA", choices=list(guide_prompt.ALL_MODES))
    pc.add_argument("--duration", type=float, default=10.0)
    pc.add_argument("--output-dir", help="可选：将 sections.json / findings.txt 写入目录")
    pc.set_defaults(func=cmd_check)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ApiError, api_contract.ContractError, api_config.ConfigError, api_secrets.SecretError, SystemExit) as exc:
        if isinstance(exc, SystemExit):
            raise
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"错误：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
