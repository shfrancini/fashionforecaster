# AI-assisted implementation; see ATTRIBUTION.md.
"""Serve the dashboard and grounded chat locally."""
import argparse
import functools
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from unified_chat import UnifiedChatService


class DashboardHandler(SimpleHTTPRequestHandler):
    """Serve only web/, plus bounded same-origin chat endpoints."""

    chat = None
    broad_chat = None

    def json_response(self, value, status=200):
        content = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def same_origin(self):
        host = self.headers.get("Host", "")
        allowed = {
            f"127.0.0.1:{self.server.server_port}",
            f"localhost:{self.server.server_port}",
        }
        origin = self.headers.get("Origin")
        return host in allowed and (
            not origin or origin in {"http://" + item for item in allowed}
        )

    def do_GET(self):
        if not self.same_origin():
            self.json_response({"error": "Local access only"}, 403)
        elif self.path == "/health":
            self.json_response(
                {
                    "status": "ok",
                    "dataset_file": self.broad_chat.datafile,
                    "scope": self.broad_chat.status()["scope"],
                }
            )
        elif self.path == "/api/broad-chat/status":
            self.json_response(self.broad_chat.status())
        elif self.path == "/api/chat/status":
            self.json_response(self.chat.status())
        elif urlsplit(self.path).path == "/api/source":
            source_id = parse_qs(urlsplit(self.path).query).get("id", [""])[0]
            source = self.broad_chat.retriever.by_id.get(source_id)
            self.json_response(
                source if source else {"error": "Source not found"},
                200 if source else 404,
            )
        else:
            super().do_GET()

    def do_POST(self):
        if not self.same_origin():
            self.json_response({"error": "Same-origin requests only"}, 403)
            return
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            self.json_response({"error": "Use application/json"}, 415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 16384:
                raise ValueError("Request is too large or empty")
            body = json.loads(self.rfile.read(length))
            if self.path == "/api/broad-chat":
                self.json_response(self.broad_chat.ask(body))
            elif self.path == "/api/chat":
                self.json_response(self.chat.ask(body))
            elif self.path == "/api/chat/clear":
                if not isinstance(body, dict) or not isinstance(
                    body.get("session_id"), str
                ):
                    raise ValueError("Invalid session")
                    self.broad_chat.clear(body["session_id"])
                self.json_response({"cleared": True})
            else:
                self.json_response({"error": "Not found"}, 404)
        except (ValueError, TypeError):
            self.json_response(
                {"error": "Invalid question, context, or JSON request"}, 400
            )

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404, "Not found")
        return None


def main():
    parser = argparse.ArgumentParser(
        description="Open the local Fashion Forecaster dashboard"
    )
    parser.add_argument("--port", type=int, default=8786)
    args = parser.parse_args()
    DashboardHandler.broad_chat = UnifiedChatService()
    DashboardHandler.chat = DashboardHandler.broad_chat
    handler = functools.partial(DashboardHandler, directory=str(ROOT / "web"))
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(
            f"Fashion Forecaster: http://127.0.0.1:{args.port} — Ctrl+C to stop",
            flush=True,
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
