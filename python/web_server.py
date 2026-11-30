"""Lightweight Python web server for playing Freedox in a browser."""

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from typing import Any, Dict
from urllib.parse import parse_qs, urlparse
import webbrowser

from maze import generate_maze

ROOT_DIR = Path(__file__).resolve().parent.parent  # project root (serves index.html)


def build_maze_payload(size: int) -> Dict[str, Any]:
    """Generate a square maze using Python maze.py and serialize it to JSON."""
    clamped_size = max(5, min(25, size))
    maze = generate_maze(size=clamped_size)
    walls = [
        [dict(maze.grid[r][c].walls) for c in range(clamped_size)]
        for r in range(clamped_size)
    ]
    return {
        "size": clamped_size,
        "start": list(maze.start),
        "goal": list(maze.goal),
        "walls": walls,
    }


class FreedoxHTTPHandler(SimpleHTTPRequestHandler):
    """Serves static web files and /api/maze JSON powered by maze.py."""

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/maze":
            query = parse_qs(parsed.query)
            try:
                size = int(query.get("size", ["10"])[0])
            except ValueError:
                size = 10
            payload = json.dumps(build_maze_payload(size)).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)
            return

        if parsed.path == "/":
            self.path = "/index.html"
        super().do_GET()

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Keep console output clean unless debugging
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Freedox web server")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on (default: 8000)")
    parser.add_argument("--open", action="store_true", help="Open browser automatically")
    args = parser.parse_args()

    handler = partial(FreedoxHTTPHandler, directory=str(ROOT_DIR))
    server = ThreadingHTTPServer((args.host, args.port), handler)
    url = f"http://{args.host}:{args.port}/"
    print(f"Freedox website running at {url} (Press Ctrl+C to stop)")

    if args.open:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Freedox web server...")
    finally:
        server.server_close()


run_server = main


if __name__ == "__main__":
    main()
