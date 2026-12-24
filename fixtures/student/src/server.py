"""A small local HTTP API."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer

from .engine import RagError, Searcher, answer


class Handler(BaseHTTPRequestHandler):
    """Answers POST /search and POST /answer."""

    def do_POST(self) -> None:
        """Handle one question."""
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length))
            question = str(body["query"])
            sources = Searcher().search(question, body.get("k", 5))
        except (KeyError, TypeError, ValueError, OSError, RagError) as error:
            self.reply(400, {"error": str(error)})
            return
        result: dict[str, object] = {
            "retrieved_sources": [source.model_dump() for source in sources]
        }
        if self.path == "/answer":
            result["answer"] = answer(question, sources)
        elif self.path != "/search":
            self.reply(404, {"error": "unknown path"})
            return
        self.reply(200, result)

    def reply(self, status: int, body: dict[str, object]) -> None:
        """Send JSON."""
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def serve(port: int) -> None:
    """Serve until stopped."""
    with HTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"Listening on http://127.0.0.1:{port}", flush=True)
        server.serve_forever()
