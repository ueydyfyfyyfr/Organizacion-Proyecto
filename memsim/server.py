from __future__ import annotations

import json
import logging
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

from core.policies import policy_from_name
from core.simulator import Simulator, SimulatorConfig

ROOT = Path(__file__).parent
STATIC_DIR = ROOT / "static"

logger = logging.getLogger(__name__)


class JsonResponse:
    def __init__(self, data: Dict[str, Any], status: int = 200) -> None:
        self.data = data
        self.status = status


def _error(message: str, status: int = 400) -> JsonResponse:
    return JsonResponse({"error": message}, status=status)


def _parse_int(raw: Any, name: str) -> int:
    try:
        return int(raw)
    except (TypeError, ValueError):
        raise ValueError(f"invalid integer for {name!r}: {raw!r}")


def _parse_float(raw: Any, name: str) -> float:
    try:
        return float(raw)
    except (TypeError, ValueError):
        raise ValueError(f"invalid number for {name!r}: {raw!r}")


class SimulatorServer(BaseHTTPRequestHandler):
    simulator = Simulator(SimulatorConfig())

    def do_GET(self) -> None:
        try:
            self._route_get()
        except Exception:
            logger.exception("unhandled error in GET %s", self.path)
            self._send_json(
                _error("internal server error", status=500)
            )

    def do_POST(self) -> None:
        try:
            self._route_post()
        except Exception:
            logger.exception("unhandled error in POST %s", self.path)
            self._send_json(
                _error("internal server error", status=500)
            )

    def _route_get(self) -> None:
        if self.path.startswith("/api/status"):
            self._send_json(JsonResponse(self.simulator.snapshot()))
            return
        if self.path.startswith("/api/reset"):
            self.simulator.reset()
            self._send_json(JsonResponse(self.simulator.snapshot()))
            return
        if self.path.startswith("/api/run"):
            qs = parse_qs(urlparse(self.path).query)
            steps = _parse_int(qs.get("steps", ["1"])[0], "steps")
            if steps < 1:
                self._send_json(_error("steps must be >= 1"))
                return
            results = self.simulator.run(steps)
            self._send_json(JsonResponse({"results": results, "snapshot": self.simulator.snapshot()}))
            return
        if self.path.startswith("/api/step"):
            result = self.simulator.step()
            if result is None:
                self._send_json(
                    _error("dataset exhausted, load a new dataset or reset", status=409)
                )
                return
            self._send_json(JsonResponse({"result": result, "snapshot": self.simulator.snapshot()}))
            return
        if self.path.startswith("/api/compare"):
            qs = parse_qs(urlparse(self.path).query)
            policies = qs.get("policies", ["lru,fifo,random"])[0].split(",")
            for p in policies:
                policy_from_name(p)
            dataset = list(self.simulator._dataset)
            if not dataset:
                self._send_json(_error("no dataset loaded, load a dataset first"))
                return
            results = self.simulator.compare_policies(policies, dataset)
            self._send_json(JsonResponse({"results": results}))
            return
        self._serve_static()

    def _route_post(self) -> None:
        if self.path.startswith("/api/config"):
            body = self._read_json()
            if body is None:
                self._send_json(_error("invalid or missing JSON body"))
                return
            self._apply_config(body)
            self._send_json(JsonResponse(self.simulator.snapshot()))
            return
        if self.path.startswith("/api/dataset"):
            body = self._read_json()
            if body is None:
                self._send_json(_error("invalid or missing JSON body"))
                return
            self.simulator.load_dataset_from_params(
                pattern=body.get("pattern", "sequential"),
                size=_parse_int(body.get("size", 256), "size"),
                address_space=_parse_int(body.get("address_space", 2048), "address_space"),
                hotset_size=_parse_int(body.get("hotset_size", 16), "hotset_size"),
                matrix_rows=_parse_int(body.get("matrix_rows", 256), "matrix_rows"),
                matrix_cols=_parse_int(body.get("matrix_cols", 256), "matrix_cols"),
                tile=_parse_int(body.get("tile", 32), "tile"),
            )
            self._send_json(JsonResponse(self.simulator.snapshot()))
            return
        if self.path.startswith("/api/policy"):
            body = self._read_json()
            if body is None:
                self._send_json(_error("invalid or missing JSON body"))
                return
            policy_name = body.get("policy", "lru")
            self.simulator.set_policy(policy_from_name(policy_name))
            self._send_json(JsonResponse(self.simulator.snapshot()))
            return
        self._send_json(_error("not found", status=404))

    def _apply_config(self, body: Dict[str, Any]) -> None:
        config = SimulatorConfig(
            registers=_parse_int(body.get("registers", 16), "registers"),
            cache=_parse_int(body.get("cache", 128), "cache"),
            ram=_parse_int(body.get("ram", 2048), "ram"),
            storage=_parse_int(body.get("storage", 1_000_000), "storage"),
            cache_policy=body.get("cache_policy", "lru"),
            register_latency=_parse_float(body.get("register_latency", 1.0), "register_latency"),
            cache_latency=_parse_float(body.get("cache_latency", 8.0), "cache_latency"),
            ram_latency=_parse_float(body.get("ram_latency", 60.0), "ram_latency"),
            storage_latency=_parse_float(body.get("storage_latency", 300.0), "storage_latency"),
        )
        self.simulator = Simulator(config)

    def _serve_static(self) -> None:
        url_path = urlparse(self.path).path
        if url_path == "/":
            url_path = "/index.html"
        file_path = STATIC_DIR / url_path.lstrip("/")
        if not file_path.exists() or file_path.is_dir():
            self.send_error(404, "Not Found")
            return
        try:
            content = file_path.read_bytes()
        except OSError as exc:
            logger.error("failed to read %s: %s", file_path, exc)
            self.send_error(500, "Internal Server Error")
            return
        self.send_response(200)
        self.send_header("Content-Type", self._content_type(file_path))
        self.send_header("Content-Length", str(len(content)))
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
        except ValueError:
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
        self.end_headers()
        self.wfile.write(payload)


def run(host: str = "127.0.0.1", port: int = 8000) -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    os.chdir(ROOT)
    server = HTTPServer((host, port), SimulatorServer)
    logger.info("Simulator server running on http://%s:%s", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("shutting down")
        server.server_close()


if __name__ == "__main__":
    run()
