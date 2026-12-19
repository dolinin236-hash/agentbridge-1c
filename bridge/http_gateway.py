import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    from .config import Config
    from .dispatcher import Dispatcher
except ImportError:
    from config import Config
    from dispatcher import Dispatcher


class GatewayHandler(BaseHTTPRequestHandler):
    dispatcher = None
    token = ""
    server_version = "AgentBridgeGateway/1.0"

    def log_message(self, fmt, *args):
        return

    def _send(self, code: int, payload=None):
        body = b"" if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        if payload is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_GET(self):
        if self.path.rstrip("/") == "/healthz":
            self._send(200, {"ok": True})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path.rstrip("/") != "/mcp":
            self._send(404, {"error": "not found"})
            return
        expected = self.headers.get("Authorization", "")
        if not self.token or expected != f"Bearer {self.token}":
            self._send(401, {"error": "unauthorized"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError:
            length = 0
        if length <= 0 or length > 1_000_000:
            self._send(413, {"error": "bad payload size"})
            return
        try:
            message = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            self._send(400, {"error": "parse error"})
            return
        try:
            response = self.dispatcher.handle(message)
        except Exception as exc:
            self._send(500, {"error": str(exc)})
            return
        if response is None:
            self._send(202)
        else:
            self._send(200, response)


def make_server(host: str = "0.0.0.0", port: int = 8080, dispatcher: Dispatcher = None, token: str = ""):
    dispatcher = dispatcher or Dispatcher()
    token = token or dispatcher.config.gateway_token
    handler = type("BoundGatewayHandler", (GatewayHandler,), {"dispatcher": dispatcher, "token": token})
    return ThreadingHTTPServer((host, port), handler)


def main():
    config = Config()
    server = make_server(host="0.0.0.0", port=config.port, token=config.gateway_token)
    print(f"[agentbridge-1c] HTTP-шлюз слушает порт {config.port}", file=sys.stderr, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
