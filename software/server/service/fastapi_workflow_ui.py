#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""03 AI 应用工程师：本地网页，运行后选摄像头/图片/视频，mock 或 HTTP 接口。"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from role_ui import decode_image, run_ui  # noqa: E402
from fastapi_workflow import run_hospital_workflow, write_output  # noqa: E402

OUT_DIR = Path(__file__).resolve().parents[2] / "outputs/four-role/03_AI应用工程师"


def analyze(payload: dict) -> dict:
    mode = str(payload.get("mode") or "mock")
    image_bytes = decode_image(payload)
    vision_url = str(payload.get("vision_url") or "").strip()
    llm_url = str(payload.get("llm_url") or "").strip()
    if mode == "mock":
        vision_url = ""
        llm_url = ""
    elif mode == "http":
        if not vision_url or not llm_url:
            raise ValueError("接口模式需要同时填写视觉接口和语言接口地址。")
    else:
        raise ValueError("分析方式无效。")
    result = asyncio.run(run_hospital_workflow(image_bytes, vision_url=vision_url, llm_url=llm_url, timeout=120))
    write_output(result, OUT_DIR)
    return result


def run(port: int = 8769, open_browser: bool = True) -> None:
    run_ui(
        title="03 AI 应用工程师 · 医院互助工作流",
        subtitle="打开摄像头、上传图片或视频，选一帧跑工作流与策略闸门",
        modes=[("mock", "演示（mock 适配器）"), ("http", "真实 HTTP 接口")],
        fields=[
            {"id": "vision_url", "label": "视觉接口", "placeholder": "http://127.0.0.1:8020/segment"},
            {"id": "llm_url", "label": "语言接口", "placeholder": "http://127.0.0.1:8021/observe"},
        ],
        analyze=analyze,
        port=port,
        open_browser=open_browser,
    )


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="03 AI 应用工程师网页界面")
    parser.add_argument("--port", type=int, default=8769)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    run(args.port, not args.no_browser)
