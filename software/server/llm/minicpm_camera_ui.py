#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
01 大模型工程师：本地网页界面（不敲 --camera/--image）

直接运行：
    python server/llm/minicpm_camera.py
    python server/llm/minicpm_camera_ui.py

页面里可以：打开摄像头抓拍、上传图片、上传视频并选一帧，然后分析。
演示模式只用固定观察；真实分析需要本地 MiniCPM 依赖或 OpenAI 兼容接口。
"""

from __future__ import annotations

import argparse
import base64
import json
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from minicpm_camera import (
    DEFAULT_MODEL,
    DEFAULT_SCENE,
    ObservationError,
    analyze_frame,
    demo_raw,
    normalize_observation,
    write_outputs,
)

OUT_DIR = Path(__file__).resolve().parents[2] / "outputs/four-role/01_大模型工程师"
MAX_BODY = 12 * 1024 * 1024

HTML = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>语桥 · 大模型视觉观察（01）</title>
<style>
:root{color-scheme:light}
body{margin:0;font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif;background:#f3f7f4;color:#20352a}
header{padding:18px 24px;background:#1f3d2c;color:#eaf5ee;display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap}
header h1{margin:0;font-size:19px}header span{font-size:12px;opacity:.8}
main{max-width:1180px;margin:18px auto;padding:0 18px;display:grid;grid-template-columns:minmax(0,1.15fr) minmax(320px,.85fr);gap:18px}
section{background:#fff;border:1px solid #dbe7de;border-radius:16px;padding:16px}
h2{font-size:16px;margin:0 0 10px}
.controls{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}
button{border:1px solid #b9d0c0;background:#eef6f1;color:#1f4a33;border-radius:10px;padding:8px 12px;font:inherit;cursor:pointer}
button.primary{background:#2f6d4d;color:#fff;border-color:#2f6d4d}
button:disabled{opacity:.5;cursor:default}
.media{position:relative;background:#0f1a14;border-radius:12px;overflow:hidden;min-height:320px;display:grid;place-items:center}
video,img{max-width:100%;max-height:56vh;display:block}
img{display:none;background:#000}
.hint{color:#6d8577;font-size:13px;margin:8px 0}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
input[type=text],select{padding:7px 9px;border:1px solid #c9dad0;border-radius:9px;font:inherit;background:#fff;color:inherit}
input[type=range]{width:100%}
.mode{font-size:12px;padding:3px 8px;border-radius:999px;background:#f1efe2;color:#7a6427}
.result h3{margin:12px 0 4px;font-size:14px}
.result ul{margin:0;padding-left:20px}
.tag{display:inline-block;padding:2px 8px;border-radius:999px;background:#e7f2ea;color:#245c3c;font-size:12px;margin:2px 4px 2px 0}
.tag.drop{background:#fdece7;color:#9b3b22}
pre{white-space:pre-wrap;word-break:break-all;background:#f6faf7;border:1px solid #e1ece5;border-radius:10px;padding:10px;font-size:12px;max-height:240px;overflow:auto}
.error{color:#a33b24;background:#fdece7;border:1px solid #f3c7b9;border-radius:9px;padding:8px 10px;font-size:13px}
footer{grid-column:1/-1;color:#6d8577;font-size:12px;text-align:center;padding:8px 0 26px}
@media(max-width:860px){main{grid-template-columns:1fr}}
</style></head><body>
<header><div><h1>01 大模型工程师 · 视觉观察</h1><span>打开摄像头、上传图片或视频，选一帧分析</span></div><span class="mode" id="modeBadge">演示模式</span></header>
<main>
<section>
  <h2>选择画面</h2>
  <div class="controls">
    <button id="btnCamera">打开摄像头</button>
    <button id="btnStop" disabled>关闭摄像头</button>
    <label class="row">上传图片<input type="file" id="fileImage" accept="image/*" hidden></label>
    <button id="pickImage">选择图片</button>
    <button id="pickVideo">选择视频</button>
    <input type="file" id="fileVideo" accept="video/*" hidden>
    <button id="capture" disabled>抓取当前帧</button>
  </div>
  <div class="media"><video id="video" playsinline muted style="display:none"></video><img id="preview" alt="待分析画面"></div>
  <div id="videoRow" style="display:none;margin-top:10px">
    <div class="row"><label for="seek">视频位置</label><input type="range" id="seek" min="0" max="0" step="0.01" value="0"><span id="seekLabel">0.0s</span></div>
    <p class="hint">先播放或拖动，停在要看的那一帧，再点“抓取当前帧”。</p>
  </div>
  <p class="hint" id="sourceHint">还没有选择画面。演示模式不需要画面，会使用固定观察。</p>
  <div class="controls" style="margin-top:10px">
    <label>分析方式
      <select id="mode"><option value="demo">演示（固定观察）</option><option value="local">本地 MiniCPM</option><option value="endpoint">OpenAI 兼容接口</option></select>
    </label>
    <input type="text" id="endpoint" placeholder="接口地址，如 http://127.0.0.1:8000/v1" style="min-width:260px">
    <button class="primary" id="analyze" disabled>分析当前画面</button>
  </div>
  <p class="hint" id="modeHint">演示模式使用固定观察，不读取上传画面；真实分析请选“本地模型”或“接口”。</p>
  <div id="error" class="error" style="display:none"></div>
</section>
<section class="result">
  <h2>观察结果</h2>
  <div id="result"><p class="hint">分析后在这里显示：看到了什么、有证据的候选、被丢弃的无证据候选、不确定项。</p></div>
  <h3>原始输出</h3><pre id="raw">—</pre>
</section>
<footer>只做视觉观察与候选提示；不诊断、不替代手语翻译或医生判断。任何候选都需人工确认。</footer>
</main>
<script>
const $=id=>document.getElementById(id);
let current=null,stream=null;
function setHint(text){$('sourceHint').textContent=text;}
function setError(text){const e=$('error');if(!text){e.style.display='none';e.textContent='';return;}e.style.display='block';e.textContent=text;}
function dataUrlFromVideo(v){const c=document.createElement('canvas');c.width=v.videoWidth;c.height=v.videoHeight;c.getContext('2d').drawImage(v,0,0);return c.toDataURL('image/jpeg',.9);}
function enableAnalyze(on){$('analyze').disabled=!on;}
$('mode').onchange=()=>{const m=$('mode').value;const demo=m==='demo';$('endpoint').style.display=m==='endpoint'?'':'none';$('modeBadge').textContent=demo?'演示模式':m==='local'?'本地模型':'接口模式';$('modeHint').textContent=demo?'演示模式使用固定观察，不读取上传画面；真实分析请选“本地模型”或“接口”。':m==='local'?'需要本机 torch、transformers、Pillow 和 MiniCPM 权重。':'需要兼容 OpenAI 的视觉接口地址。';if(demo&&!current)enableAnalyze(true);else if(current)enableAnalyze(true);};
$('pickImage').onclick=()=>$('fileImage').click();
$('pickVideo').onclick=()=>$('fileVideo').click();
$('fileImage').onchange=e=>{const f=e.target.files[0];if(!f)return;const r=new FileReader();r.onload=()=>{current=r.result;$('preview').src=current;$('preview').style.display='block';$('video').style.display='none';$('videoRow').style.display='none';setHint('已选择图片：'+f.name);enableAnalyze(true);};r.readAsDataURL(f);};
$('fileVideo').onchange=e=>{const f=e.target.files[0];if(!f)return;const v=$('video');v.src=URL.createObjectURL(f);v.style.display='block';$('preview').style.display='none';v.onloadedmetadata=()=>{$('seek').max=v.duration;$('seek').value=0;$('seekLabel').textContent='0.0s';$('videoRow').style.display='block';setHint('已选择视频：'+f.name+'，请拖到要看的一帧再抓取。');};};
$('seek').oninput=e=>{const v=$('video');v.currentTime=Number(e.target.value);$('seekLabel').textContent=Number(e.target.value).toFixed(1)+'s';};
$('capture').onclick=()=>{const v=$('video');if(!v.videoWidth){setError('视频还没有画面，先播放或拖动到一帧。');return;}current=dataUrlFromVideo(v);$('preview').src=current;$('preview').style.display='block';$('video').style.display='none';$('videoRow').style.display='none';setHint('已抓取当前帧，可以分析。');enableAnalyze(true);};
$('btnCamera').onclick=async()=>{setError('');try{stream=await navigator.mediaDevices.getUserMedia({video:{width:{ideal:1280},height:{ideal:720},facingMode:'user'},audio:false});const v=$('video');v.srcObject=stream;v.style.display='block';$('preview').style.display='none';await v.play();$('btnStop').disabled=false;$('capture').disabled=false;setHint('摄像头已打开，点“抓取当前帧”。');}catch(err){setError('无法打开摄像头：'+(err.message||err));}};
$('btnStop').onclick=()=>{stream?.getTracks().forEach(t=>t.stop());stream=null;const v=$('video');v.srcObject=null;v.style.display='none';$('btnStop').disabled=true;$('capture').disabled=true;setHint('摄像头已关闭。');};
$('analyze').onclick=async()=>{setError('');const mode=$('mode').value;const image=current;if(mode!=='demo'&&!image){setError('请先选择图片/视频并抓取一帧，或打开摄像头抓拍。');return;}const endpoint=$('endpoint').value.trim();if(mode==='endpoint'&&!endpoint){setError('接口模式需要填写接口地址。');return;}$('analyze').disabled=true;$('raw').textContent='分析中…';try{const res=await fetch('/api/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({image,mode,endpoint})});const body=await res.json();if(!res.ok)throw new Error(body.error||('HTTP '+res.status));render(body);}catch(err){setError('分析失败：'+(err.message||err));$('raw').textContent='—';}finally{$('analyze').disabled=false;}};
function esc(s){return String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));}
function render(o){const cand=(o.sign_candidates||[]).map(c=>'<span class="tag">'+esc(c.word)+' '+Number(c.confidence||0).toFixed(2)+'</span>').join('')||'<span class="hint">无</span>';const drop=(o.dropped_candidates||[]).map(c=>'<span class="tag drop">'+esc(c.word)+'：'+esc(c.reason)+'</span>').join('')||'<span class="hint">无</span>';const obs=(o.observed||[]).map(x=>'<li>'+esc(x)+'</li>').join('')||'<li>无</li>';const unk=(o.unknowns||[]).map(x=>'<li>'+esc(x)+'</li>').join('')||'<li>无</li>';$('result').innerHTML='<p><strong>模式：</strong>'+esc(o.mode)+' · <strong>状态：</strong>'+esc(o.status)+'</p><h3>候选词</h3><div>'+cand+'</div><h3>被闸门丢弃</h3><div>'+drop+'</div><h3>看到的</h3><ul>'+obs+'</ul><h3>不确定</h3><ul>'+unk+'</ul><p class="hint">医疗建议：'+esc(o.medical_advice)+' · 需要人工确认：'+esc(o.human_review_required)+'</p>';$('raw').textContent=JSON.stringify(o,null,2);}
$('mode').dispatchEvent(new Event('change'));
</script></body></html>
"""


def _decode_data_url(value: str) -> bytes:
    if not isinstance(value, str) or not value.startswith("data:image/"):
        raise ValueError("请选择图片或抓取一帧。")
    header, _, payload = value.partition(",")
    if not header or not payload:
        raise ValueError("图片数据不完整。")
    return base64.b64decode(payload, validate=True)


def analyze_request(payload: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    mode = str(payload.get("mode") or "demo")
    if mode not in ("demo", "local", "endpoint"):
        raise ValueError("分析方式无效。")
    endpoint = str(payload.get("endpoint") or "").strip()
    if mode == "demo":
        observation = normalize_observation(demo_raw(), "ui://demo", "demo")
        observation["ui_note"] = "演示模式使用固定观察，未读取上传画面。"
        write_outputs(observation, out_dir)
        return observation
    data = _decode_data_url(payload.get("image"))
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as handle:
        handle.write(data)
        image_path = Path(handle.name)
    try:
        args = SimpleNamespace(camera=0, image=str(image_path), endpoint=endpoint if mode == "endpoint" else "", model=DEFAULT_MODEL, scene=DEFAULT_SCENE, timeout=120, out=str(out_dir))
        observation = analyze_frame("--image", args, out_dir)
        write_outputs(observation, out_dir)
        return observation
    finally:
        image_path.unlink(missing_ok=True)


class Handler(BaseHTTPRequestHandler):
    server_version = "YuqiaoLLMUI/1.0"

    def log_message(self, *args: Any) -> None:  # quiet
        pass

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_error(404)

    def do_POST(self) -> None:
        if self.path != "/api/analyze":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > MAX_BODY:
                raise ValueError("图片过大或为空。")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("请求格式不正确。")
            observation = analyze_request(payload, OUT_DIR)
            body = json.dumps(observation, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except Exception as exc:  # return a readable error, never a traceback
            body = json.dumps({"error": str(exc)[:300]}, ensure_ascii=False).encode("utf-8")
            self.send_response(400)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)


def run(port: int = 8765, open_browser: bool = True) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/"
    print(f"01 大模型视觉观察界面：{url}")
    print("在页面里打开摄像头、上传图片或视频；Ctrl+C 停止。")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="01 大模型工程师网页界面")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    run(args.port, not args.no_browser)
