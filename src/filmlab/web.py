"""Local demonstration server; reuses the validated Python image operators."""
import base64
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
from pathlib import Path
import secrets
from threading import Lock
from urllib.parse import urlparse

from filmlab.image_io import load_rgb, save_rgb
from filmlab.monochrome import match_monochrome, to_gray
from filmlab.rgb import match_rgb
from filmlab.reference_mask import exclusion_mask

STATIC = Path(__file__).with_name("static")
MAX_BODY = 32 * 1024 * 1024


def png_url(image):
    stream = BytesIO()
    save_rgb(image, stream)
    return "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode("ascii")


def decode_image(value):
    if not isinstance(value, str) or not value.startswith("data:image/") or ";base64," not in value:
        raise ValueError("请选择有效的图片文件")
    return load_rgb(BytesIO(base64.b64decode(value.split(",", 1)[1], validate=True)), max_edge=800)


def make_server(port=8765, project_root=None):
    root = Path(project_root) if project_root else Path(__file__).resolve().parents[2]
    sessions, lock = OrderedDict(), Lock()
    samples = {}
    for role, paths in [
        ("input", sorted((root / "data").glob("photo_*.jpg")) + [path for path in sorted((root / "data/inputs").glob("*.jpg")) if path.name != "character_yellow.jpg"]),
        ("reference", sorted((root / "data").glob("pexels-*.jpg")) + sorted((root / "data").glob("retro-*.jpg")) + sorted((root / "data/KIRINOMA").glob("*.jpg")) + sorted((root / "data/日系复古").glob("*.jpg")) + sorted((root / "data/日系复古").glob("*.avif"))),
    ]:
        for i, path in enumerate(paths):
            samples[f"{role}-{i}"] = {"role": role, "path": path, "name": path.name, "exclude_watermark": path.parent.name == "KIRINOMA"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, body, content_type="application/json; charset=utf-8"):
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/api/samples":
                self.send(200, [{"id": key, "role": item["role"], "name": item["name"], "exclude_watermark": item["exclude_watermark"]} for key, item in samples.items()])
            elif path.startswith("/api/sample/") and path.rsplit("/", 1)[-1] in samples:
                item = samples[path.rsplit("/", 1)[-1]]
                self.send(200, item["path"].read_bytes(), "image/jpeg")
            elif path in ("/", "/app.js", "/style.css"):
                name = "index.html" if path == "/" else path[1:]
                kind = {"index.html": "text/html", "app.js": "text/javascript", "style.css": "text/css"}[name]
                self.send(200, (STATIC / name).read_bytes(), kind + "; charset=utf-8")
            else:
                self.send(404, {"error": "未找到资源"})

        def do_POST(self):
            try:
                if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                    raise ValueError("请求须使用 JSON")
                origin = self.headers.get("Origin")
                if origin and urlparse(origin).netloc != self.headers.get("Host"):
                    raise ValueError("仅接受本地网页请求")
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_BODY:
                    raise ValueError("图片总大小过大，请使用较小的图片（请求上限32MB）")
                data = json.loads(self.rfile.read(length))
                if self.path == "/api/session":
                    source, source_meta = decode_image(data["input"])
                    reference, reference_meta = decode_image(data["reference"])
                    key = secrets.token_urlsafe(24)
                    with lock:
                        sessions[key] = (source, reference)
                        while len(sessions) > 8:
                            sessions.popitem(last=False)
                    self.send(200, {"session": key, "original": png_url(source), "reference": png_url(reference),
                                    "size": list(source.size), "processing": {"input": source_meta, "reference": reference_meta}})
                elif self.path == "/api/render":
                    with lock:
                        pair = sessions.get(data["session"])
                    if pair is None:
                        raise ValueError("预览已过期，请重新载入图片")
                    source, reference = pair
                    mode, alpha = data["mode"], data["alpha"]
                    if mode not in ("rgb", "monochrome"):
                        raise ValueError("请选择彩色或黑白模式")
                    mask, mask_info = exclusion_mask(reference, data.get("reference_exclusions", []))
                    output, _ = (match_rgb if mode == "rgb" else match_monochrome)(source, reference, alpha, reference_mask=mask)
                    baseline = source if mode == "rgb" else to_gray(source).convert("RGB")
                    self.send(200, {"image": png_url(output), "baseline": png_url(baseline), "alpha": alpha, "mode": mode,
                                    "reference_sampling": mask_info, "filename": f"filmlab-{mode}-{alpha:.2f}.png"})
                else:
                    self.send(404, {"error": "未找到接口"})
            except (ValueError, KeyError, TypeError, OSError) as error:
                self.send(400, {"error": str(error)})
            except Exception:
                self.send(400, {"error": "无法处理该图片，请使用普通、不透明的 JPEG 或 PNG"})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(port=8765):
    server = make_server(port)
    print(f"FilmLab: http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
