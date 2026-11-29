#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""02 视觉工程师：本地网页，运行后选摄像头/图片/视频，不敲 --source。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from role_ui import run_ui, temp_image  # noqa: E402
from yolo_segmentation import (  # noqa: E402
    DEFAULT_MODEL,
    annotate_yolo,
    demo_result,
    load_yolo_model,
    run_yolo,
    write_outputs,
)

OUT_DIR = Path(__file__).resolve().parents[2] / "outputs/four-role/02_视觉工程师"


def analyze(payload: dict) -> dict:
    mode = str(payload.get("mode") or "demo")
    image_path = temp_image(payload)
    try:
        if mode == "demo":
            result = demo_result(image_path)
            annotated = None
        elif mode == "yolo":
            model = load_yolo_model(DEFAULT_MODEL)
            result, raw = run_yolo(model, str(image_path), 0.25)
            annotated = annotate_yolo(raw, OUT_DIR / "annotated.jpg")
        else:
            raise ValueError("分析方式无效。")
        write_outputs(result, OUT_DIR, annotated)
        return result
    finally:
        image_path.unlink(missing_ok=True)


def run(port: int = 8766, open_browser: bool = True) -> None:
    run_ui(
        title="02 视觉工程师 · YOLO 实例分割",
        subtitle="打开摄像头、上传图片或视频，选一帧做实例分割",
        modes=[("demo", "演示（固定合成图）"), ("yolo", "真实 YOLO（需 ultralytics）")],
        fields=[],
        analyze=analyze,
        port=port,
        open_browser=open_browser,
    )


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="02 视觉工程师网页界面")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    run(args.port, not args.no_browser)
