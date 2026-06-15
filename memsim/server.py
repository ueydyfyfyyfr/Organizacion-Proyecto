from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from core.policies import policy_from_name
from core.simulator import Simulator, SimulatorConfig

ROOT = Path(__file__).parent
STATIC_DIR = ROOT / "static"

ALLOWED_POLICIES = frozenset({"lru", "fifo", "random"})
ALLOWED_PATTERNS = frozenset({"sequential", "random", "repeated", "matrix"})
MAX_RUN_STEPS = 10_000
MAX_DATASET_SIZE = 100_000
MAX_ADDRESS_SPACE = 1_000_000
MAX_HOTSET = 10_000
MAX_MATRIX_DIM = 4096
MAX_BODY_BYTES = 1_048_576  # 1 MiB


def _clamp_int(raw: object, lo: int, hi: int) -> int:
    try:
        value = int(raw)  # type: ignore[arg-type]
    except (ValueError, TypeError):
        return lo
    return max(lo, min(hi, value))


class JsonResponse:
    def __init__(self, data: Dict[str, Any], status: int = 200) -> None:
        self.data = data
        self.status = status


class SimulatorServer(BaseHTTPRequestHandler):
    simulator = Simulator(SimulatorConfig())

    def do_GET(self) -> None:
        if self.path.startswith("/api/status"):
            self._send_json(JsonResponse(self.simulator.snapshot()))
            return
        if self.path.startswith("/api/reset"):
            self.simulator.reset()
            self._send_json(JsonResponse(self.simulator.snapshot()))
            return
        if self.path.startswith("/api/run"):
            qs = parse_qs(urlparse(self.path).query)
            steps = _clamp_int(qs.get("steps", ["1"])[0], 1, MAX_RUN_STEPS)
            results = self.simulator.run(steps)
            self._send_json(JsonResponse({"results": results, "snapshot": self.simulator.snapshot()}))
            return
        if self.path.startswith("/api/step"):
            result = self.simulator.step()
            self._send_json(JsonResponse({"result": result, "snapshot": self.simulator.snapshot()}))
            return
        if self.path.startswith("/api/compare"):
            qs = parse_qs(urlparse(self.path).query)
            raw = qs.get("policies", ["lru,fifo,random"])[0].split(",")
            policies = [p for p in raw if p in ALLOWED_POLICIES]
            if not policies:
                policies = list(ALLOWED_POLICIES)
            dataset = list(self.simulator._dataset)
            results = self.simulator.compare_policies(policies, dataset)
            self._send_json(JsonResponse({"results": results}))
            return
        self._serve_static()

    def do_POST(self) -> None:
        if self.path.startswith("/api/config"):
            body = self._read_json()
            if body is None:
                self._send_json(JsonResponse({"error": "invalid json"}, status=400))
                return
            self._apply_config(body)
            self._send_json(JsonResponse(self.simulator.snapshot()))
            return
        if self.path.startswith("/api/dataset"):
            body = self._read_json()
            if body is None:
                self._send_json(JsonResponse({"error": "invalid json"}, status=400))
                return
            pattern = body.get("pattern", "sequential")
            if pattern not in ALLOWED_PATTERNS:
                self._send_json(JsonResponse({"error": "invalid pattern"}, status=400))
                return
            self.simulator.load_dataset_from_params(
                pattern=pattern,
                size=_clamp_int(body.get("size", 256), 1, MAX_DATASET_SIZE),
                address_space=_clamp_int(body.get("address_space", 2048), 1, MAX_ADDRESS_SPACE),
                hotset_size=_clamp_int(body.get("hotset_size", 16), 1, MAX_HOTSET),
                matrix_rows=_clamp_int(body.get("matrix_rows", 256), 1, MAX_MATRIX_DIM),
                matrix_cols=_clamp_int(body.get("matrix_cols", 256), 1, MAX_MATRIX_DIM),
                tile=_clamp_int(body.get("tile", 32), 1, MAX_MATRIX_DIM),
            )
            self._send_json(JsonResponse(self.simulator.snapshot()))
            return
        if self.path.startswith("/api/policy"):
            body = self._read_json()
            if body is None:
                self._send_json(JsonResponse({"error": "invalid json"}, status=400))
                return
            policy_name = body.get("policy", "lru")
            if policy_name not in ALLOWED_POLICIES:
                self._send_json(JsonResponse({"error": "invalid policy"}, status=400))
                return
            self.simulator.set_policy(policy_from_name(policy_name))
            self._send_json(JsonResponse(self.simulator.snapshot()))
            return
        self._send_json(JsonResponse({"error": "not found"}, status=404))

    def _apply_config(self, body: Dict[str, Any]) -> None:
        config = SimulatorConfig(
            registers=int(body.get("registers", 16)),
            cache=int(body.get("cache", 128)),
            ram=int(body.get("ram", 2048)),
            storage=int(body.get("storage", 1_000_000)),
            cache_policy=body.get("cache_policy", "lru"),
            register_latency=float(body.get("register_latency", 1.0)),
            cache_latency=float(body.get("cache_latency", 8.0)),
            ram_latency=float(body.get("ram_latency", 60.0)),
            storage_latency=float(body.get("storage_latency", 300.0)),
        )
        self.simulator = Simulator(config)

    def _serve_static(self) -> None:
        url_path = urlparse(self.path).path
        if url_path == "/":
            url_path = "/index.html"
        file_path = (STATIC_DIR / url_path.lstrip("/")).resolve()
        if not file_path.is_relative_to(STATIC_DIR.resolve()):
            self.send_error(403, "Forbidden")
            return
        if not file_path.exists() or file_path.is_dir():
            self.send_error(404, "Not Found")
            return
        content = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", self._content_type(file_path))
        self.send_header("Content-Length", str(len(content)))
        self._security_headers()
        self.end_headers()
        self.wfile.write(content)

    def _content_type(self, path: Path) -> str:
        if path.suffix == ".html":
            return "text/html; charset=utf-8"
        if path.suffix == ".css":
            return "text/css; charset=utf-8"
        if path.suffix == ".js":
            return "application/javascript; charset=utf-8"
        return "application/octet-stream"

    def _read_json(self) -> Optional[Dict[str, Any]]:
        length_header = self.headers.get("Content-Length")
        if not length_header:
            return None
        try:
            length = int(length_header)
        except (ValueError, TypeError):
            return None
        if length <= 0 or length > MAX_BODY_BYTES:
            return None
        body = self.rfile.read(length)
        try:
            return json.loads(body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None

    def _send_json(self, response: JsonResponse) -> None:
        payload = json.dumps(response.data).encode("utf-8")
        self.send_response(response.status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self._security_headers()
        self.end_headers()
        self.wfile.write(payload)

    def _security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; font-src 'self' https://fonts.gstatic.com; style-src 'self' https://fonts.googleapis.com")


def run(host: str = "127.0.0.1", port: int = 8000) -> None:
    os.chdir(ROOT)
    server = HTTPServer((host, port), SimulatorServer)
    print(f"Simulator server running on http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run()
