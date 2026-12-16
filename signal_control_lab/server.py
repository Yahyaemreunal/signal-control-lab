"""Signal & Control Lab HTTP sunucusu."""

from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

from .dsp_control import (
    compute_fft_spectrum,
    generate_multitone_signal,
    simulate_pid_step_response,
)

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def _handle_fft_demo(payload: dict[str, Any]) -> dict[str, Any]:
    fs = float(payload.get("sample_rate_hz", 1000.0))
    tones = payload.get("tones") or [
        {"freq_hz": float(payload.get("f1", 50.0)), "amp": float(payload.get("a1", 1.0))},
        {"freq_hz": float(payload.get("f2", 150.0)), "amp": float(payload.get("a2", 0.35))},
    ]
    noise = float(payload.get("noise_rms", 0.03))
    samples = generate_multitone_signal(tones, sample_rate_hz=fs, duration_sec=0.512, noise_rms=noise)
    fft_res = compute_fft_spectrum(samples, sample_rate_hz=fs, window=str(payload.get("window", "hann")))
    return {"samples": samples, "fft": fft_res}


API_ROUTES: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "/api/pid": lambda p: simulate_pid_step_response(
        kp=float(p.get("kp", 2.0)),
        ki=float(p.get("ki", 1.2)),
        kd=float(p.get("kd", 0.25)),
        setpoint=float(p.get("setpoint", 1.0)),
        plant_type=str(p.get("plant_type", "second_order")),
        plant_gain=float(p.get("plant_gain", 1.0)),
        tau_or_wn=float(p.get("tau_or_wn", 2.0)),
        damping_zeta=float(p.get("damping_zeta", 0.4)),
        duration_sec=float(p.get("duration_sec", 10.0)),
    ),
    "/api/fft/demo": _handle_fft_demo,
    "/api/fft/analyze": lambda p: compute_fft_spectrum(
        p.get("samples", []),
        sample_rate_hz=float(p.get("sample_rate_hz", 1000.0)),
        window=str(p.get("window", "hann")),
    ),
}


class LabHandler(BaseHTTPRequestHandler):
    server_version = "SignalControlLab/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _serve_static(self, rel_path: str) -> None:
        clean_rel = rel_path.lstrip("/") or "index.html"
        target = (WEB_DIR / clean_rel).resolve()
        if not str(target).startswith(str(WEB_DIR.resolve())) or not target.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "Dosya bulunamadı")
            return
        mime, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/health":
            self._send_json(HTTPStatus.OK, {"ok": True, "service": "signal-control-lab"})
            return
        self._serve_static(path)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        handler = API_ROUTES.get(path)
        if handler is None:
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Bilinmeyen API yolu"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 524288:
                raise ValueError("Geçersiz istek boyutu.")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("JSON nesnesi bekleniyor.")
            result = handler(payload)
            self._send_json(HTTPStatus.OK, {"ok": True, "result": result})
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})


def create_server(host: str = "127.0.0.1", port: int = 8133) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), LabHandler)
