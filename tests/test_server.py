"""Unit tests for server.py"""

import json
from http.server import HTTPServer
from io import BytesIO
from unittest.mock import patch

from server import JsonResponse, SimulatorServer


class MockRequest:
    """Minimal mock for socket request."""

    def __init__(self, method: str, path: str, body: bytes = b""):
        self.method = method
        self.path = path
        self.body = body

    def makefile(self, mode, **kwargs):
        if "r" in mode:
            request_line = f"{self.method} {self.path} HTTP/1.1\r\n"
            if self.body:
                headers = f"Content-Length: {len(self.body)}\r\n\r\n"
            else:
                headers = "\r\n"
            full_request = (request_line + headers).encode() + self.body
            return BytesIO(full_request)
        return BytesIO()


def make_handler(method: str, path: str, body: dict = None) -> SimulatorServer:
    """Create a SimulatorServer handler with a mock request."""
    body_bytes = json.dumps(body).encode() if body else b""
    request_data = f"{method} {path} HTTP/1.1\r\n"
    if body_bytes:
        request_data += f"Content-Length: {len(body_bytes)}\r\n"
    request_data += "Host: localhost\r\n\r\n"
    raw = request_data.encode() + body_bytes

    class FakeSocket:
        def __init__(self, data):
            self._file = BytesIO(data)
            self.output = BytesIO()

        def makefile(self, mode, *args, **kwargs):
            if "r" in mode:
                return self._file
            return self.output

        def sendall(self, data):
            self.output.write(data)

        def setsockopt(self, *args, **kwargs):
            pass

    sock = FakeSocket(raw)
    handler = SimulatorServer(sock, ("127.0.0.1", 8000), None)
    return handler


class TestJsonResponse:
    def test_creation(self):
        r = JsonResponse({"key": "value"}, status=201)
        assert r.data == {"key": "value"}
        assert r.status == 201

    def test_default_status(self):
        r = JsonResponse({"ok": True})
        assert r.status == 200


class TestSimulatorServerIntegration:
    def setup_method(self):
        """Reset the class-level simulator before each test."""
        from core.simulator import Simulator, SimulatorConfig

        SimulatorServer.simulator = Simulator(SimulatorConfig())

    def test_get_status(self):
        handler = make_handler("GET", "/api/status")
        output = handler.request.output.getvalue()
        assert b"200" in output
        body = self._extract_json(output)
        assert "levels" in body
        assert "metrics" in body

    def test_get_reset(self):
        handler = make_handler("GET", "/api/reset")
        output = handler.request.output.getvalue()
        assert b"200" in output

    def test_get_step(self):
        # First load dataset
        SimulatorServer.simulator.load_dataset([1, 2, 3])
        handler = make_handler("GET", "/api/step")
        output = handler.request.output.getvalue()
        assert b"200" in output
        body = self._extract_json(output)
        assert "result" in body
        assert "snapshot" in body

    def test_get_run(self):
        SimulatorServer.simulator.load_dataset([1, 2, 3, 4, 5])
        handler = make_handler("GET", "/api/run?steps=3")
        output = handler.request.output.getvalue()
        assert b"200" in output
        body = self._extract_json(output)
        assert "results" in body
        assert "snapshot" in body

    def test_post_config(self):
        handler = make_handler("POST", "/api/config", {"registers": 8, "cache": 32})
        output = handler.request.output.getvalue()
        assert b"200" in output

    def test_post_config_invalid_json(self):
        # POST with no body
        handler = make_handler("POST", "/api/config")
        output = handler.request.output.getvalue()
        assert b"400" in output

    def test_post_dataset(self):
        handler = make_handler("POST", "/api/dataset", {"pattern": "sequential", "size": 10})
        output = handler.request.output.getvalue()
        assert b"200" in output

    def test_post_policy(self):
        handler = make_handler("POST", "/api/policy", {"policy": "fifo"})
        output = handler.request.output.getvalue()
        assert b"200" in output

    def test_post_unknown_path(self):
        handler = make_handler("POST", "/api/unknown")
        output = handler.request.output.getvalue()
        assert b"404" in output

    def test_get_compare(self):
        SimulatorServer.simulator.load_dataset([1, 2, 3, 4, 5])
        handler = make_handler("GET", "/api/compare?policies=lru,fifo")
        output = handler.request.output.getvalue()
        assert b"200" in output
        body = self._extract_json(output)
        assert "results" in body

    def _extract_json(self, raw_output: bytes) -> dict:
        """Extract JSON body from raw HTTP response."""
        text = raw_output.decode("utf-8", errors="replace")
        # Find the JSON body after headers
        parts = text.split("\r\n\r\n", 1)
        if len(parts) == 2:
            try:
                return json.loads(parts[1])
            except json.JSONDecodeError:
                pass
        return {}
