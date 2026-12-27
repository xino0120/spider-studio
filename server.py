import http.client
import ipaddress
import json
import socket
import subprocess
import sys
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1:8765"
AGENT = "SpiderStudio"
DEMO = """<title>练习书架</title><main><h1>练习书架</h1>
<p>Python 网页采集入门</p><p>Python 数据整理与 JSON</p><p>设计基础</p></main>"""


def endpoint(url):
    p = urlsplit(url)
    if p.scheme not in ("https", "http") or not p.hostname or p.username is not None:
        raise ValueError("请输入公开的 HTTP 或 HTTPS 网页地址。")
    port = 443 if p.scheme == "https" else 80
    if p.port not in (None, port):
        raise ValueError("仅支持网页的标准端口。")
    addresses = socket.getaddrinfo(p.hostname, port, type=socket.SOCK_STREAM)
    ips = [ipaddress.ip_address(item[4][0]) for item in addresses]
    if not ips or any(not ip.is_global or ip.is_multicast for ip in ips):
        raise ValueError("仅访问公网网页。")
    return p, port, str(ips[0])


def fetch(p, port, ip, path):
    factory = http.client.HTTPSConnection if p.scheme == "https" else http.client.HTTPConnection
    conn = factory(p.hostname, port, timeout=8)
    # Connect to the checked IP while retaining the original HTTP host and TLS hostname.
    conn._create_connection = lambda address, timeout, source: socket.create_connection(
        (ip, port), timeout, source
    )
    try:
        conn.request("GET", path, headers={"User-Agent": AGENT, "Accept-Encoding": "identity"})
        response = conn.getresponse()
        data = response.read(2_000_001)
        if len(data) > 2_000_000:
            raise ValueError("网页超过 2 MB。")
        return response.status, response.headers.get_content_type(), data
    finally:
        conn.close()


def extract(html, keyword, url):
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.select("script,style,noscript,template"):
        tag.decompose()
    results = []
    seen = set()
    for tag in soup.select("h1,h2,h3,h4,p,li,td,dt,dd,a"):
        value = " ".join((tag.get("title") or tag.get_text(" ", strip=True)).split())
        if keyword.casefold() in value.casefold() and value not in seen:
            seen.add(value)
            offset = value.casefold().find(keyword.casefold())
            results.append({"tag": tag.name, "text": value[max(0, offset-120):offset+280]})
        if len(results) == 100:
            break
    return {"title": soup.title.get_text(strip=True) if soup.title else "", "url": url,
            "keyword": keyword, "results": results}


RUNS = {}
RUNS_LOCK = threading.Lock()


def collect(url, keyword, stop_file=None, speed=1, theme="scarlet"):
    if not 1 <= len(keyword) <= 80:
        raise ValueError("关键词请输入 1–80 个字符。")
    if url == "demo":
        return extract(DEMO, keyword, "本地合成示例")
    p, port, ip = endpoint(url)
    path = p.path or "/"
    if p.query:
        path += "?" + p.query
    status, mime, body = fetch(p, port, ip, "/robots.txt")
    if status == 200 and mime == "text/plain":
        rules = RobotFileParser()
        rules.parse(body.decode("utf-8-sig").splitlines())
        if not rules.can_fetch(AGENT, url) or rules.crawl_delay(AGENT) or rules.request_rate(AGENT):
            raise ValueError("该站点限制自动采集，请人工查阅。")
    elif status not in (404, 410):
        raise ValueError(f"无法确认站点采集规则（HTTP {status}），已停止。")
    if stop_file is not None:
        if stop_file.is_file():
            return {"title": "", "url": url, "keyword": keyword, "results": [], "stopped": True}
        process = subprocess.Popen(
            [sys.executable, str(ROOT / "viewer.py"), url, keyword, str(stop_file), str(speed), theme],
            stdout=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        with process.stdout:
            line = process.stdout.readline()
        if not line:
            raise ValueError("原网页预览在采集前已关闭。")
        preview = json.loads(line)
        if "error" in preview:
            raise ValueError(preview["error"])
        cutoff = int(stop_file.read_text(encoding="ascii")) if stop_file.is_file() else None
        results = [
            {"tag": item["tag"], "text": item["text"]}
            for item in preview["results"] if cutoff is None or item["at"] <= cutoff
        ]
        return {"title": preview["title"], "url": url, "keyword": keyword,
                "results": results, "stopped": preview["stopped"] or cutoff is not None}
    status, mime, body = fetch(p, port, ip, path)
    if status != 200 or mime not in ("text/html", "application/xhtml+xml"):
        raise ValueError(f"需要可访问的 HTML 网页（HTTP {status}）。若页面跳转，请填写最终公开地址。")
    return extract(body, keyword, url)


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, mime, body):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") == HOST and self.path == "/":
            self.reply(200, "text/html; charset=utf-8", (ROOT / "index.html").read_bytes())
        elif self.headers.get("Host") == HOST and self.path == "/spider.js":
            self.reply(200, "text/javascript; charset=utf-8", (ROOT / "spider.js").read_bytes())
        else:
            self.send_error(404)

    def do_POST(self):
        if (self.path not in ("/collect", "/stop") or self.headers.get("Host") != HOST
                or self.headers.get("Origin") != f"http://{HOST}"
                or self.headers.get_content_type() != "application/json"):
            self.send_error(403)
            return
        status = 200
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 5000:
                raise ValueError("输入太长或为空。")
            data = json.loads(self.rfile.read(size))
            if self.path == "/stop":
                with RUNS_LOCK:
                    stop = RUNS.get(data["id"])
                    if stop is not None and not stop.exists():
                        cutoff = str(int(data["at"]))
                        staged = stop.with_suffix(".tmp")
                        staged.write_text(cutoff, encoding="ascii")
                        staged.replace(stop)
                result = {"accepted": stop is not None}
            elif data.get("preview") is True and data["url"].strip() != "demo":
                theme = data.get("theme", "scarlet")
                if theme not in ("scarlet", "tide", "orbit"):
                    raise ValueError("请选择现有蜘蛛主题。")
                speed = data.get("speed", 1)
                if type(speed) not in (int, float) or speed not in (0.6, 1, 1.5, 2):
                    raise ValueError("可选速度为 0.6×、1×、1.5× 或 2×。")
                with tempfile.TemporaryDirectory(prefix="spider-studio-") as directory:
                    identifier = data["id"]
                    stop = Path(directory) / "stop"
                    with RUNS_LOCK:
                        if identifier in RUNS:
                            raise ValueError("采集已运行。")
                        RUNS[identifier] = stop
                    try:
                        result = collect(data["url"].strip(), data["keyword"].strip(), stop, speed, theme)
                    finally:
                        with RUNS_LOCK:
                            RUNS.pop(identifier, None)
            else:
                result = collect(data["url"].strip(), data["keyword"].strip())
        except (ValueError, OSError, http.client.HTTPException, KeyError, TypeError, AttributeError) as error:
            status, result = 400, {"error": str(error)}
        self.reply(status, "application/json; charset=utf-8", json.dumps(result, ensure_ascii=False).encode())


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        print(f"打开 http://{HOST}/，按 Ctrl+C 关闭。", flush=True)
        webbrowser.open(f"http://{HOST}/")
        server.serve_forever()
