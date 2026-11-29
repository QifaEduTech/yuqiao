#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""四岗共用的小型网页：运行后选摄像头/图片/视频，不敲 --source/--image。"""

from __future__ import annotations

import base64
import json
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

MAX_BODY = 12 * 1024 * 1024


def decode_image(payload: dict[str, Any]) -> bytes:
    value = payload.get("image")
    if not isinstance(value, str) or not value.startswith("data:image/"):
        raise ValueError("请选择图片、视频帧或打开摄像头抓拍。")
    _, _, data = value.partition(",")
    if not data:
        raise ValueError("图片数据不完整。")
    return base64.b64decode(data, validate=True)


def temp_image(payload: dict[str, Any]) -> Path:
    data = decode_image(payload)
    handle = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
    with handle:
        handle.write(data)
    return Path(handle.name)


def page(title: str, subtitle: str, modes: list[tuple[str, str]], fields: list[dict[str, str]]) -> str:
    mode_options = "".join(f'<option value="{value}">{label}</option>' for value, label in modes)
    field_html = "".join(
        f'<label>{f["label"]}<input type="text" id="{f["id"]}" placeholder="{f.get("placeholder", "")}" value="{f.get("value", "")}" style="min-width:260px"></label>'
        for f in fields
    )
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>
body{{margin:0;font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif;background:#f3f7f4;color:#20352a}}
header{{padding:18px 24px;background:#1f3d2c;color:#eaf5ee}}header h1{{margin:0;font-size:19px}}header span{{font-size:12px;opacity:.8}}
main{{max-width:1180px;margin:18px auto;padding:0 18px;display:grid;grid-template-columns:minmax(0,1.15fr) minmax(320px,.85fr);gap:18px}}
section{{background:#fff;border:1px solid #dbe7de;border-radius:16px;padding:16px}}
h2{{font-size:16px;margin:0 0 10px}}button{{border:1px solid #b9d0c0;background:#eef6f1;color:#1f4a33;border-radius:10px;padding:8px 12px;font:inherit;cursor:pointer}}button.primary{{background:#2f6d4d;color:#fff;border-color:#2f6d4d}}button:disabled{{opacity:.5;cursor:default}}
.controls{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;align-items:center}}
.media{{background:#0f1a14;border-radius:12px;overflow:hidden;min-height:320px;display:grid;place-items:center}}
video,img{{max-width:100%;max-height:56vh;display:block}}img{{display:none}}input[type=text],select{{padding:7px 9px;border:1px solid #c9dad0;border-radius:9px;font:inherit}}
input[type=range]{{width:100%}}pre{{white-space:pre-wrap;word-break:break-all;background:#f6faf7;border:1px solid #e1ece5;border-radius:10px;padding:10px;font-size:12px;max-height:380px;overflow:auto}}
.hint{{color:#6d8577;font-size:13px}}.error{{color:#a33b24;background:#fdece7;border:1px solid #f3c7b9;border-radius:9px;padding:8px 10px;font-size:13px;display:none}}
.tag{{display:inline-block;padding:2px 8px;border-radius:999px;background:#e7f2ea;color:#245c3c;font-size:12px;margin:2px 4px 2px 0}}.tag.drop{{background:#fdece7;color:#9b3b22}}
</style></head><body>
<header><h1>{title}</h1><span>{subtitle}</span></header><main>
<section><h2>选择画面</h2>
<div class="controls"><button id="btnCamera">打开摄像头</button><button id="btnStop" disabled>关闭摄像头</button>
<button id="pickImage">选择图片</button><button id="pickVideo">选择视频</button><button id="capture" disabled>抓取当前帧</button>
<input type="file" id="fileImage" accept="image/*" hidden><input type="file" id="fileVideo" accept="video/*" hidden></div>
<div class="media"><video id="video" playsinline muted style="display:none"></video><img id="preview" alt="待分析画面"></div>
<div id="videoRow" style="display:none;margin-top:10px"><div class="controls"><label for="seek">视频位置</label><input type="range" id="seek" min="0" max="0" step="0.01" value="0"><span id="seekLabel">0.0s</span></div><p class="hint">播放或拖动到要看的一帧，再点“抓取当前帧”。</p></div>
<p class="hint" id="sourceHint">还没有选择画面。</p>
<div class="controls" style="margin-top:10px"><label>分析方式<select id="mode">{mode_options}</select></label>{field_html}<button class="primary" id="analyze" disabled>开始分析</button></div>
<p class="hint" id="modeHint"></p><div id="error" class="error"></div>
</section>
<section><h2>结果</h2><div id="summary"><p class="hint">分析后在这里显示摘要。</p></div><h3>原始输出</h3><pre id="raw">—</pre></section>
</main><script>
const $=id=>document.getElementById(id);let current=null,stream=null;
function err(t){{const e=$('error');if(!t){{e.style.display='none';e.textContent='';return}}e.style.display='block';e.textContent=t}}
function enable(on){{$('analyze').disabled=!on}}
function grab(v){{const c=document.createElement('canvas');c.width=v.videoWidth;c.height=v.videoHeight;c.getContext('2d').drawImage(v,0,0);return c.toDataURL('image/jpeg',.9)}}
$('pickImage').onclick=()=>$('fileImage').click();$('pickVideo').onclick=()=>$('fileVideo').click();
$('fileImage').onchange=e=>{{const f=e.target.files[0];if(!f)return;const r=new FileReader();r.onload=()=>{{current=r.result;$('preview').src=current;$('preview').style.display='block';$('video').style.display='none';$('videoRow').style.display='none';$('sourceHint').textContent='已选择图片：'+f.name;enable(true)}};r.readAsDataURL(f)}};
$('fileVideo').onchange=e=>{{const f=e.target.files[0];if(!f)return;const v=$('video');v.src=URL.createObjectURL(f);v.style.display='block';$('preview').style.display='none';v.onloadedmetadata=()=>{{$('seek').max=v.duration;$('seek').value=0;$('seekLabel').textContent='0.0s';$('videoRow').style.display='block';$('sourceHint').textContent='已选择视频：'+f.name}};}};
$('seek').oninput=e=>{{$('video').currentTime=Number(e.target.value);$('seekLabel').textContent=Number(e.target.value).toFixed(1)+'s'}};
$('capture').onclick=()=>{{const v=$('video');if(!v.videoWidth){{err('视频还没有画面，先播放或拖动到一帧。');return}}current=grab(v);$('preview').src=current;$('preview').style.display='block';$('video').style.display='none';$('videoRow').style.display='none';$('sourceHint').textContent='已抓取当前帧';enable(true)}};
$('btnCamera').onclick=async()=>{{err('');try{{stream=await navigator.mediaDevices.getUserMedia({{video:{{width:{{ideal:1280}},height:{{ideal:720}},facingMode:'user'}},audio:false}});const v=$('video');v.srcObject=stream;v.style.display='block';$('preview').style.display='none';await v.play();$('btnStop').disabled=false;$('capture').disabled=false;$('sourceHint').textContent='摄像头已打开，点“抓取当前帧”。'}}catch(e){{err('无法打开摄像头：'+(e.message||e))}}}};
$('btnStop').onclick=()=>{{stream?.getTracks().forEach(t=>t.stop());stream=null;$('video').srcObject=null;$('video').style.display='none';$('btnStop').disabled=true;$('capture').disabled=true;}};
$('analyze').onclick=async()=>{{err('');const mode=$('mode').value;if(mode!=='demo'&&!current){{err('请先选择图片/视频并抓取一帧，或打开摄像头抓拍。');return}}$('analyze').disabled=true;$('raw').textContent='分析中…';try{{const payload={{image:current,mode}};for(const id of {json.dumps([f['id'] for f in fields])})payload[id]=($(''+id)?.value||'').trim();const r=await fetch('/api/analyze',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(payload)}});const b=await r.json();if(!r.ok)throw new Error(b.error||('HTTP '+r.status));render(b)}}catch(e){{err('分析失败：'+(e.message||e));$('raw').textContent='—'}}finally{{$('analyze').disabled=false}}}};
function esc(s){{return String(s).replace(/[&<>]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;'}}[c]))}}
function render(o){{let html='<p><strong>模式：</strong>'+esc(o.mode||o.status||'')+'</p>';const counts=o.counts||o.result?.counts;if(counts)html+='<p>'+Object.entries(counts).map(([k,v])=>'<span class="tag">'+esc(k)+' '+esc(v)+'</span>').join('')+'</p>';const cand=o.sign_candidates||o.result?.sign_candidates;if(cand)html+='<p>'+cand.map(x=>'<span class="tag">'+esc(x.word)+'</span>').join('')+'</p>';const drop=o.dropped_candidates||o.policy?.dropped_candidates;if(drop)html+='<p>'+drop.map(x=>'<span class="tag drop">'+esc(x.word||'')+'：'+esc(x.reason)+'</span>').join('')+'</p>';$('summary').innerHTML=html;$('raw').textContent=JSON.stringify(o,null,2)}}
$('mode').dispatchEvent(new Event('change'));
</script></body></html>"""


def run_ui(*, title: str, subtitle: str, modes: list[tuple[str, str]], fields: list[dict[str, str]], analyze: Callable[[dict[str, Any]], dict[str, Any]], port: int, open_browser: bool) -> None:
    html = page(title, subtitle, modes, fields)
    class Handler(BaseHTTPRequestHandler):
        server_version = "YuqiaoRoleUI/1.0"
        def log_message(self, *args: Any) -> None:
            pass
        def do_GET(self) -> None:
            if self.path in ("/", "/index.html"):
                body = html.encode("utf-8")
                self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body); return
            self.send_error(404)
        def do_POST(self) -> None:
            if self.path != "/api/analyze":
                self.send_error(404); return
            try:
                length = int(self.headers.get("Content-Length") or 0)
                if length <= 0 or length > MAX_BODY: raise ValueError("图片过大或为空。")
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(payload, dict): raise ValueError("请求格式不正确。")
                result = analyze(payload)
                body = json.dumps(result, ensure_ascii=False).encode("utf-8")
                self.send_response(200); self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)
            except Exception as exc:
                body = json.dumps({"error": str(exc)[:300]}, ensure_ascii=False).encode("utf-8")
                self.send_response(400); self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/"
    print(f"{title}：{url}\n在页面里选择画面；Ctrl+C 停止。")
    if open_browser: webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        server.server_close()
