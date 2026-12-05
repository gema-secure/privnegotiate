"""MaaS 连通性自检：一次跑通文本、底线解析、视觉三条链路并产出可存档的 JSON 证据。

用法（在 backend/ 目录执行）：
    python -m scripts.maas_smoke
    python -m scripts.maas_smoke --image datasets/menu_sample.png --report ../evidence/maas/smoke.json

退出码：0 全部通过（允许 skipped），1 存在失败，2 未配置 MAAS_API_KEY。

视觉链路只接受真实菜单截图，不内置合成图：合成图只能证明通路，不能证明识别质量，
把它写成"已接入"会超出实际证据范围。
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from app.core.config import settings
from app.engine.requirements import parse_requirements_text
from app.llm.maas_client import TextLlmClient, TextLlmConfig
from app.llm.parse_constraints import parse_bottomline_text

_TIMEOUT = httpx.Timeout(min(settings.maas_timeout_seconds, 30.0), connect=5.0)


def _mask(secret: str) -> str:
    if not secret:
        return "<empty>"
    if len(secret) <= 8:
        return "*" * len(secret)
    return f"{secret[:4]}...{secret[-4:]}(len={len(secret)})"


def _post(body: dict[str, Any]) -> tuple[int, dict[str, Any] | None, str]:
    url = f"{settings.maas_base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {settings.maas_api_key}"}
    try:
        response = httpx.post(url, json=body, headers=headers, timeout=_TIMEOUT)
    except httpx.HTTPError as exc:
        return 0, None, f"{type(exc).__name__}: {exc}"
    try:
        payload = response.json()
    except ValueError:
        payload = None
    return response.status_code, payload, ""


def _content_of(payload: dict[str, Any] | None) -> str:
    if not isinstance(payload, dict):
        return ""
    try:
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return ""
    if isinstance(content, list):
        content = "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    return str(content).strip()


def probe_text() -> dict[str, Any]:
    body = {
        "model": settings.maas_text_model,
        "messages": [
            {"role": "system", "content": "只回复一个词，不要解释。"},
            {"role": "user", "content": "把下面三个词合成一个中文词：和 议 器"},
        ],
        "temperature": 0,
        "max_tokens": 32,
    }
    started = time.perf_counter()
    status, payload, error = _post(body)
    elapsed = round((time.perf_counter() - started) * 1000)
    content = _content_of(payload)
    usage = (payload or {}).get("usage") or {}
    return {
        "probe": "text",
        "model": settings.maas_text_model,
        "status": "pass" if status == 200 and content else "fail",
        "http_status": status,
        "latency_ms": elapsed,
        "total_tokens": usage.get("total_tokens"),
        "output_preview": content[:120],
        "error": error or None,
    }


def probe_bottomline() -> dict[str, Any]:
    client = TextLlmClient(
        TextLlmConfig(
            base_url=settings.maas_base_url,
            api_key=settings.maas_api_key,
            model=settings.maas_text_model,
            timeout_seconds=min(settings.maas_timeout_seconds, 20.0),
            max_retries=0,
            failure_threshold=settings.llm_failure_threshold,
            cooldown_seconds=settings.llm_circuit_cooldown_seconds,
        ),
        enabled=True,
    )
    started = time.perf_counter()
    result = parse_bottomline_text(
        "我不吃香菜，另外一定要有一道荤菜", ["c01", "c02", "c03"], client=client
    )
    elapsed = round((time.perf_counter() - started) * 1000)
    return {
        "probe": "bottomline_parse",
        "model": result.model,
        "status": "pass" if not result.needs_form and result.proposals else "fail",
        "latency_ms": elapsed,
        "needs_form": result.needs_form,
        "reason": result.reason,
        "proposals": [p.as_dict() for p in result.proposals],
    }


def probe_requirements_parse() -> dict[str, Any]:
    client = TextLlmClient(
        TextLlmConfig(
            base_url=settings.maas_base_url,
            api_key=settings.maas_api_key,
            model=settings.maas_text_model,
            timeout_seconds=min(settings.maas_timeout_seconds, 20.0),
            max_retries=0,
            failure_threshold=settings.llm_failure_threshold,
            cooldown_seconds=settings.llm_circuit_cooldown_seconds,
        ),
        enabled=True,
    )
    started = time.perf_counter()
    result = parse_requirements_text(
        "我晚上不能熬夜，希望安静，但具体几点我说不准", "dorm", client
    )
    elapsed = round((time.perf_counter() - started) * 1000)
    return {
        "probe": "requirements_parse",
        "model": result.model,
        "status": (
            "pass"
            if result.source == "llm" and not result.degraded and result.questions
            else "fail"
        ),
        "latency_ms": elapsed,
        "needs_clarification": result.needs_clarification,
        "question_count": len(result.questions),
        "draft_count": len(result.draft_requirements),
        "source": result.source,
        "degraded": result.degraded,
        "degraded_reason": result.degraded_reason,
        "trace_id": result.trace_id,
    }


def probe_vision(image_path: Path) -> dict[str, Any]:
    if not image_path.exists():
        return {
            "probe": "vision",
            "status": "fail",
            "error": f"图片不存在：{image_path}",
        }
    raw = image_path.read_bytes()
    if len(raw) > settings.menu_image_max_bytes:
        return {
            "probe": "vision",
            "status": "fail",
            "error": f"图片 {len(raw)} 字节超过 MENU_IMAGE_MAX_BYTES",
        }
    suffix = image_path.suffix.lower().lstrip(".")
    mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}.get(
        suffix, "image/png"
    )
    from app.services.menu_ocr import parse_menu_image

    started = time.perf_counter()
    try:
        result = parse_menu_image(base64.b64encode(raw).decode("ascii"), mime)
    except Exception as exc:  # noqa: BLE001 - 自检要拿到原始失败原因
        detail = exc.args[1] if len(exc.args) > 1 else str(exc)
        return {
            "probe": "vision",
            "model": settings.maas_vision_model,
            "status": "fail",
            "latency_ms": round((time.perf_counter() - started) * 1000),
            "error": f"{type(exc).__name__}: {detail}",
        }
    items = result.get("items") or result.get("dishes") or []
    return {
        "probe": "vision",
        "model": result.get("model") or settings.maas_vision_model,
        "status": "pass" if items else "fail",
        "latency_ms": round((time.perf_counter() - started) * 1000),
        "item_count": len(items),
        "sample": items[:3],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="华为云 MaaS 连通性自检")
    parser.add_argument("--image", type=Path, help="真实菜单截图路径，用于视觉链路验证")
    parser.add_argument("--report", type=Path, help="把结果写成 JSON 证据文件")
    args = parser.parse_args()

    summary = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "base_url": settings.maas_base_url,
        "api_key": _mask(settings.maas_api_key),
        "vision_model": settings.maas_vision_model,
        "text_model": settings.maas_text_model,
        "llm_text_enabled": settings.llm_text_enabled,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    if not settings.maas_api_key:
        print("\n[BLOCKED] MAAS_API_KEY 为空，三条链路均无法验证。", file=sys.stderr)
        print("请在 .env 填入华为云 ModelArts Studio 的 API Key 后重跑。", file=sys.stderr)
        return 2

    probes = [probe_text(), probe_bottomline(), probe_requirements_parse()]
    if args.image:
        probes.append(probe_vision(args.image))
    else:
        probes.append(
            {
                "probe": "vision",
                "status": "skipped",
                "reason": "未传 --image，视觉链路未验证；请用一张真实菜单截图重跑",
            }
        )

    for item in probes:
        print(json.dumps(item, ensure_ascii=False, indent=2))

    failed = [p["probe"] for p in probes if p["status"] == "fail"]
    passed = [p["probe"] for p in probes if p["status"] == "pass"]
    print(f"\n通过 {len(passed)} 项：{', '.join(passed) or '无'}")
    if failed:
        print(f"失败 {len(failed)} 项：{', '.join(failed)}", file=sys.stderr)

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(
                {"summary": summary, "probes": probes}, ensure_ascii=False, indent=2
            ),
            encoding="utf-8",
        )
        print(f"证据已写入 {args.report}")

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
