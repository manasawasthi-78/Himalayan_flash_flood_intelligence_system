"""Inspect JavaScript console errors from a temporary headless Chrome session.

No web form is submitted and no user browser profile is used. The script creates a
temporary Chrome profile, opens the local Streamlit URL, records console errors for
the requested wait period, writes a JSON artifact, and then closes Chrome.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "browser_console_report.json"
DESKTOP = ROOT / "reports" / "dashboard-final-1648x923.png"
FULLPAGE = ROOT / "reports" / "dashboard-final-fullpage.png"
URL = "http://127.0.0.1:8501"
PORT = 9229


def chrome_path() -> Path:
    candidates = [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError("Chrome or Edge was not found in a standard location")


def ws_connect(url: str) -> socket.socket:
    without_scheme = url.removeprefix("ws://")
    host_port, resource = without_scheme.split("/", 1)
    host, port = host_port.split(":")
    stream = socket.create_connection((host, int(port)), timeout=5)
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    request = (
        f"GET /{resource} HTTP/1.1\r\nHost: {host_port}\r\nUpgrade: websocket\r\n"
        f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
    )
    stream.sendall(request.encode("ascii"))
    response = stream.recv(4096).decode("latin1")
    expected = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()).decode("ascii")
    if "101" not in response.split("\r\n", 1)[0] or expected not in response:
        raise RuntimeError(f"WebSocket handshake failed: {response.splitlines()[0]}")
    return stream


def send(stream: socket.socket, payload: dict) -> None:
    body = json.dumps(payload).encode("utf-8")
    mask = os.urandom(4)
    header = bytearray([0x81])
    length = len(body)
    if length < 126:
        header.append(0x80 | length)
    elif length < 65536:
        header.extend([0x80 | 126]); header.extend(struct.pack("!H", length))
    else:
        header.extend([0x80 | 127]); header.extend(struct.pack("!Q", length))
    masked = bytes(value ^ mask[index % 4] for index, value in enumerate(body))
    stream.sendall(bytes(header) + mask + masked)


def receive(stream: socket.socket) -> dict | None:
    first = stream.recv(2)
    if not first:
        return None
    length = first[1] & 0x7F
    if length == 126:
        length = struct.unpack("!H", stream.recv(2))[0]
    elif length == 127:
        length = struct.unpack("!Q", stream.recv(8))[0]
    masked = first[1] & 0x80
    mask = stream.recv(4) if masked else b""
    chunks = bytearray()
    while len(chunks) < length:
        chunks.extend(stream.recv(length - len(chunks)))
    raw = bytes(value ^ mask[index % 4] for index, value in enumerate(chunks)) if masked else bytes(chunks)
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


def main() -> None:
    profile = Path(tempfile.mkdtemp(prefix="himalayan-console-"))
    process = subprocess.Popen([
        str(chrome_path()), "--headless=new", "--disable-gpu", "--disable-extensions",
        "--no-first-run", "--hide-scrollbars", "--window-size=1648,923",
        "--force-device-scale-factor=1", f"--remote-debugging-port={PORT}",
        f"--user-data-dir={profile}", URL,
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 25
        targets = []
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=2) as response:
                    targets = json.load(response)
                if targets:
                    break
            except OSError:
                time.sleep(.25)
        target = next((item for item in targets if item.get("type") == "page"), None)
        if not target:
            raise RuntimeError("Chrome did not expose a page debugging target")
        stream = ws_connect(target["webSocketDebuggerUrl"])
        send(stream, {"id": 1, "method": "Runtime.enable"})
        send(stream, {"id": 2, "method": "Log.enable"})
        send(stream, {"id": 3, "method": "Page.enable"})
        errors: list[dict] = []
        stream.settimeout(.5)
        capture_until = time.monotonic() + 12
        while time.monotonic() < capture_until:
            try:
                message = receive(stream)
            except TimeoutError:
                continue
            if not message:
                continue
            method = message.get("method")
            params = message.get("params", {})
            if method == "Runtime.exceptionThrown":
                errors.append({"type": "exception", "text": params.get("exceptionDetails", {}).get("text", "unknown")})
            elif method == "Log.entryAdded" and params.get("entry", {}).get("level") in {"error", "warning"}:
                entry = params["entry"]
                errors.append({"type": entry["level"], "text": entry.get("text", "")})
            elif method == "Runtime.consoleAPICalled" and params.get("type") in {"error", "warning"}:
                text = " ".join(str(arg.get("value", arg.get("description", ""))) for arg in params.get("args", []))
                errors.append({"type": params["type"], "text": text})
        send(stream, {"id": 4, "method": "Page.captureScreenshot", "params": {
            "format": "png", "captureBeyondViewport": True,
        }})
        screenshot = None
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                message = receive(stream)
            except TimeoutError:
                continue
            if message and message.get("id") == 4:
                screenshot = message.get("result", {}).get("data")
                break
        if not screenshot:
            raise RuntimeError("Chrome did not return a dashboard screenshot")
        FULLPAGE.write_bytes(base64.b64decode(screenshot))
        DESKTOP.write_bytes(FULLPAGE.read_bytes())
        stream.close()
        OUT.write_text(json.dumps({
            "url": URL, "browser": chrome_path().name,
            "errors_or_warnings": errors,
            "screenshots": {
                "desktop": DESKTOP.name,
                "fullpage": FULLPAGE.name,
            },
        }, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"entries": len(errors), "path": str(OUT), "screenshot": str(FULLPAGE)}, indent=2))
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
