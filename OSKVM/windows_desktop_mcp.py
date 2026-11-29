#!/usr/bin/env python3
"""OSKVM MCP bridge compatible with NanoKVM desktop-control tools.

This development adapter keeps the two tools exposed by NanoKVM
(`kvm_screenshot` and `kvm_actions`) but replaces HDMI capture and USB gadget
HID with Windows desktop capture and SendInput. It must run in the interactive
Windows user session, outside Docker.
"""

from __future__ import annotations

import argparse
import base64
import ctypes
import hmac
import io
import json
import logging
import os
import sys
import threading
import time
from ctypes import wintypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

if sys.platform != "win32":
    raise SystemExit("windows_desktop_mcp.py must run in an interactive Windows session")

from PIL import Image, ImageGrab


LOG = logging.getLogger("desktop-mcp")
PROTOCOL_VERSION = "2024-11-05"
MAX_BODY_BYTES = 1_000_000
MAX_ACTIONS = 32
MAX_TEXT_CHARS = 4_000
MAX_WAIT_MS = 10_000
DESKTOP_LOCK = threading.RLock()

user32 = ctypes.WinDLL("user32", use_last_error=True)
ULONG_PTR = wintypes.WPARAM


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", INPUT_UNION)]


user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.SendInput.restype = wintypes.UINT
user32.SetCursorPos.argtypes = (ctypes.c_int, ctypes.c_int)
user32.SetCursorPos.restype = wintypes.BOOL
user32.GetSystemMetrics.argtypes = (ctypes.c_int,)
user32.GetSystemMetrics.restype = ctypes.c_int

try:
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except (AttributeError, OSError):
    try:
        user32.SetProcessDPIAware()
    except (AttributeError, OSError):
        pass

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
WHEEL_DELTA = 120
SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79

VK = {
    "BACKSPACE": 0x08,
    "TAB": 0x09,
    "ENTER": 0x0D,
    "RETURN": 0x0D,
    "SHIFT": 0x10,
    "CTRL": 0x11,
    "CONTROL": 0x11,
    "ALT": 0x12,
    "PAUSE": 0x13,
    "CAPSLOCK": 0x14,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "SPACE": 0x20,
    "PAGEUP": 0x21,
    "PAGEDOWN": 0x22,
    "END": 0x23,
    "HOME": 0x24,
    "LEFT": 0x25,
    "UP": 0x26,
    "RIGHT": 0x27,
    "DOWN": 0x28,
    "INSERT": 0x2D,
    "DELETE": 0x2E,
    "WIN": 0x5B,
    "META": 0x5B,
    "COMMAND": 0x5B,
}
VK.update({chr(code): code for code in range(ord("A"), ord("Z") + 1)})
VK.update({str(number): 0x30 + number for number in range(10)})
VK.update({f"F{number}": 0x6F + number for number in range(1, 25)})

BUTTON_FLAGS = {
    "left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
    "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
    "middle": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
}

TOOLS = [
    {
        "name": "kvm_screenshot",
        "description": (
            "Capture the current Windows desktop as a base64-encoded JPEG image. "
            "This development tool is compatible with the NanoKVM screenshot contract."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "width": {"type": "integer", "description": "Target width (default 960)"},
                "height": {"type": "integer", "description": "Target height"},
                "quality": {"type": "integer", "description": "JPEG quality 1-100 (default 60)"},
            },
        },
    },
    {
        "name": "kvm_actions",
        "description": (
            "Send Windows desktop actions (click, move, type, hotkey, scroll, drag, wait). "
            "Mouse coordinates are normalized to [0,1], matching NanoKVM."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "actions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "action": {"type": "string"},
                            "x": {"type": "number"},
                            "y": {"type": "number"},
                            "button": {"type": "string"},
                            "text": {"type": "string"},
                            "keys": {"type": "array", "items": {"type": "string"}},
                            "direction": {"type": "string"},
                            "amount": {"type": "integer"},
                            "duration_ms": {"type": "integer"},
                            "from": {"type": "object"},
                            "to": {"type": "object"},
                        },
                        "required": ["action"],
                    },
                }
            },
            "required": ["actions"],
        },
    },
]


class BridgeError(Exception):
    pass


def virtual_screen() -> tuple[int, int, int, int]:
    left = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    top = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    width = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
    height = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
    if width <= 0 or height <= 0:
        raise BridgeError("interactive Windows desktop is unavailable")
    return left, top, width, height


def normalized_point(x: Any, y: Any) -> tuple[int, int]:
    try:
        nx, ny = float(x), float(y)
    except (TypeError, ValueError) as exc:
        raise BridgeError("mouse action requires numeric x and y") from exc
    if not (0.0 <= nx <= 1.0 and 0.0 <= ny <= 1.0):
        raise BridgeError("mouse coordinates must be within [0,1]")
    left, top, width, height = virtual_screen()
    px = left + min(width - 1, round(nx * (width - 1)))
    py = top + min(height - 1, round(ny * (height - 1)))
    return px, py


def send_inputs(*inputs: INPUT) -> None:
    if not inputs:
        return
    array = (INPUT * len(inputs))(*inputs)
    sent = user32.SendInput(len(array), array, ctypes.sizeof(INPUT))
    if sent != len(array):
        raise BridgeError(f"SendInput sent {sent} of {len(array)} events")


def mouse_input(flags: int, data: int = 0) -> INPUT:
    return INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(0, 0, data, flags, 0, 0))


def key_input(vk: int, flags: int = 0, scan: int = 0) -> INPUT:
    return INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(vk, scan, flags, 0, 0))


def move_cursor(x: Any, y: Any) -> None:
    px, py = normalized_point(x, y)
    if not user32.SetCursorPos(px, py):
        raise BridgeError("SetCursorPos failed")


def button_flags(button: Any) -> tuple[int, int]:
    value = str(button or "left").strip().lower()
    if value not in BUTTON_FLAGS:
        raise BridgeError("button must be left, right, or middle")
    return BUTTON_FLAGS[value]


def click(x: Any, y: Any, button: Any) -> None:
    move_cursor(x, y)
    down, up = button_flags(button)
    send_inputs(mouse_input(down), mouse_input(up))


def type_unicode(text: Any) -> None:
    if not isinstance(text, str) or not text:
        raise BridgeError("type action requires non-empty text")
    if len(text) > MAX_TEXT_CHARS:
        raise BridgeError(f"text exceeds {MAX_TEXT_CHARS} characters")
    units = [int.from_bytes(text.encode("utf-16-le")[i : i + 2], "little") for i in range(0, len(text.encode("utf-16-le")), 2)]
    for unit in units:
        send_inputs(
            key_input(0, KEYEVENTF_UNICODE, unit),
            key_input(0, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, unit),
        )


def resolve_vk(name: Any) -> int:
    value = str(name).strip().upper().replace("_", "")
    if value in VK:
        return VK[value]
    raise BridgeError(f"unsupported hotkey key: {name}")


def hotkey(keys: Any) -> None:
    if isinstance(keys, str):
        keys = [item.strip() for item in keys.split(",") if item.strip()]
    if not isinstance(keys, list) or not keys:
        raise BridgeError("hotkey requires a non-empty keys array")
    codes = [resolve_vk(key) for key in keys]
    send_inputs(*(key_input(code) for code in codes))
    send_inputs(*(key_input(code, KEYEVENTF_KEYUP) for code in reversed(codes)))


def scroll(direction: Any, amount: Any) -> None:
    value = str(direction).strip().lower()
    if value not in ("up", "down"):
        raise BridgeError("scroll direction must be up or down")
    try:
        steps = int(amount)
    except (TypeError, ValueError) as exc:
        raise BridgeError("scroll amount must be an integer") from exc
    if not (1 <= steps <= 100):
        raise BridgeError("scroll amount must be between 1 and 100")
    delta = WHEEL_DELTA * steps * (1 if value == "up" else -1)
    send_inputs(mouse_input(MOUSEEVENTF_WHEEL, ctypes.c_uint32(delta).value))


def drag(source: Any, target: Any, button: Any) -> None:
    if not isinstance(source, dict) or not isinstance(target, dict):
        raise BridgeError("drag requires from and to points")
    start = normalized_point(source.get("x"), source.get("y"))
    end = normalized_point(target.get("x"), target.get("y"))
    down, up = button_flags(button)
    user32.SetCursorPos(*start)
    send_inputs(mouse_input(down))
    try:
        for step in range(1, 11):
            px = round(start[0] + (end[0] - start[0]) * step / 10)
            py = round(start[1] + (end[1] - start[1]) * step / 10)
            user32.SetCursorPos(px, py)
            time.sleep(0.02)
    finally:
        send_inputs(mouse_input(up))


def execute_actions(actions: Any, allow_input: bool) -> dict[str, Any]:
    if not allow_input:
        raise BridgeError("input is disabled; restart the bridge with -AllowInput after screenshot verification")
    if not isinstance(actions, list) or not actions:
        raise BridgeError("actions must be a non-empty array")
    if len(actions) > MAX_ACTIONS:
        raise BridgeError(f"action batch exceeds {MAX_ACTIONS} actions")
    started = time.monotonic()
    action_names: list[str] = []
    with DESKTOP_LOCK:
        for item in actions:
            if not isinstance(item, dict):
                raise BridgeError("each action must be an object")
            name = str(item.get("action", "")).strip().lower()
            action_names.append(name)
            if name == "move":
                move_cursor(item.get("x"), item.get("y"))
            elif name == "click":
                click(item.get("x"), item.get("y"), item.get("button"))
            elif name == "type":
                type_unicode(item.get("text"))
            elif name == "hotkey":
                hotkey(item.get("keys"))
            elif name == "scroll":
                scroll(item.get("direction"), item.get("amount", 1))
            elif name == "drag":
                drag(item.get("from"), item.get("to"), item.get("button"))
            elif name == "wait":
                duration = int(item.get("duration_ms", 0))
                if not (0 <= duration <= MAX_WAIT_MS):
                    raise BridgeError(f"wait duration must be between 0 and {MAX_WAIT_MS} ms")
                time.sleep(duration / 1000)
            else:
                raise BridgeError(f"unsupported action: {name or '<empty>'}")
    LOG.info("Executed %d desktop actions: %s", len(actions), ", ".join(action_names))
    return {
        "action": "batch",
        "duration_ms": round((time.monotonic() - started) * 1000),
        "executed_actions": len(actions),
    }


def capture_screenshot(arguments: dict[str, Any]) -> tuple[str, dict[str, int]]:
    left, top, source_width, source_height = virtual_screen()
    width = int(arguments.get("width") or 960)
    height = int(arguments.get("height") or 0)
    quality = int(arguments.get("quality") or 60)
    if not (1 <= width <= 4096) or not (0 <= height <= 2160):
        raise BridgeError("invalid screenshot dimensions")
    if not (1 <= quality <= 100):
        raise BridgeError("quality must be between 1 and 100")

    with DESKTOP_LOCK:
        image = ImageGrab.grab(
            bbox=(left, top, left + source_width, top + source_height),
            all_screens=True,
        ).convert("RGB")
    capture = image.copy()
    max_height = height if height > 0 else source_height
    capture.thumbnail((width, max_height), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    capture.save(buffer, format="JPEG", quality=quality, optimize=True)
    return base64.b64encode(buffer.getvalue()).decode("ascii"), {
        "source_width": source_width,
        "source_height": source_height,
        "capture_width": capture.width,
        "capture_height": capture.height,
    }


def rpc_result(request_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def rpc_error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def tool_error(request_id: Any, message: str) -> dict[str, Any]:
    return rpc_result(request_id, {"isError": True, "content": [{"type": "text", "text": message}]})


class DesktopMCPHandler(BaseHTTPRequestHandler):
    server_version = "DesktopMCP/1.0"

    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, fmt: str, *args: Any) -> None:
        LOG.info("%s - %s", self.client_address[0], fmt % args)

    def _authorized(self) -> bool:
        expected = self.server.bridge_token  # type: ignore[attr-defined]
        supplied = self.headers.get("X-Desktop-Bridge-Token", "")
        return bool(expected) and hmac.compare_digest(supplied, expected)

    def _send_json(self, status: int, payload: Any) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_empty(self, status: int) -> None:
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def do_GET(self) -> None:
        if self.path == "/health":
            if not self._authorized():
                self._send_json(401, {"error": "unauthorized"})
                return
            self._send_json(200, {"status": "ok", "input_enabled": self.server.allow_input})  # type: ignore[attr-defined]
            return
        self._send_json(404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path.rstrip("/") != "/mcp":
            self._send_json(404, {"error": "not found"})
            return
        if not self._authorized():
            self._send_json(401, {"error": "unauthorized"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not (1 <= length <= MAX_BODY_BYTES):
                raise BridgeError("invalid request size")
            request = json.loads(self.rfile.read(length))
            if not isinstance(request, dict):
                raise BridgeError("JSON-RPC request must be an object")
        except (ValueError, json.JSONDecodeError, BridgeError) as exc:
            self._send_json(400, rpc_error(None, -32700, str(exc)))
            return
        response = self._dispatch(request)
        status, payload = select_http_response(request, response)
        if payload is None:
            self._send_empty(status)
        else:
            self._send_json(status, payload)

    def _dispatch(self, request: dict[str, Any]) -> dict[str, Any]:
        request_id = request.get("id")
        if request.get("jsonrpc") != "2.0":
            return rpc_error(request_id, -32600, "invalid request: jsonrpc must be 2.0")
        method = request.get("method")
        if method == "initialize":
            return rpc_result(
                request_id,
                {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "windows-desktop-nanokvm-compat", "version": "1.0.0"},
                },
            )
        if method == "notifications/initialized":
            return rpc_result(request_id, {})
        if method == "ping":
            return rpc_result(request_id, {})
        if method == "tools/list":
            return rpc_result(request_id, {"tools": TOOLS})
        if method == "tools/call":
            return self._call_tool(request_id, request.get("params"))
        return rpc_error(request_id, -32601, f"method not found: {method}")

    def _call_tool(self, request_id: Any, params: Any) -> dict[str, Any]:
        if not isinstance(params, dict):
            return rpc_error(request_id, -32602, "invalid params")
        name = params.get("name")
        arguments = params.get("arguments") or {}
        try:
            if name == "kvm_screenshot":
                image_base64, meta = capture_screenshot(arguments)
                return rpc_result(
                    request_id,
                    {
                        "content": [
                            {"type": "text", "text": "Windows desktop screenshot captured"},
                            {"type": "image", "data": image_base64, "mimeType": "image/jpeg"},
                        ],
                        "meta": meta,
                    },
                )
            if name == "kvm_actions":
                result = execute_actions(arguments.get("actions"), self.server.allow_input)  # type: ignore[attr-defined]
                return rpc_result(
                    request_id,
                    {"content": [{"type": "text", "text": json.dumps(result)}]},
                )
            return rpc_error(request_id, -32602, f"unknown tool: {name}")
        except (BridgeError, ValueError, TypeError) as exc:
            LOG.warning("Tool %s rejected: %s", name, exc)
            return tool_error(request_id, str(exc))
        except Exception:
            LOG.exception("Tool %s failed", name)
            return tool_error(request_id, "desktop bridge operation failed")


def select_http_response(
    request: dict[str, Any], response: dict[str, Any]
) -> tuple[int, dict[str, Any] | None]:
    """Map JSON-RPC messages to the Streamable HTTP response contract."""
    if "id" not in request:
        return 202, None
    return 200, response


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="NanoKVM-compatible Windows desktop MCP bridge")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8788)
    parser.add_argument("--token", default=os.environ.get("DESKTOP_BRIDGE_TOKEN", ""))
    parser.add_argument("--allow-input", action="store_true", help="Enable mouse and keyboard injection")
    parser.add_argument("--verbose", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.token or len(args.token) < 24:
        print("A DESKTOP_BRIDGE_TOKEN of at least 24 characters is required", file=sys.stderr)
        return 2
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    server = ThreadingHTTPServer((args.host, args.port), DesktopMCPHandler)
    server.bridge_token = args.token  # type: ignore[attr-defined]
    server.allow_input = args.allow_input  # type: ignore[attr-defined]
    LOG.info(
        "Windows desktop MCP listening on http://%s:%d/mcp (input=%s)",
        args.host,
        args.port,
        "enabled" if args.allow_input else "disabled",
    )
    LOG.info("Run this process only in the interactive user session. Press Ctrl+C to stop.")
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        LOG.info("Stopping")
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
