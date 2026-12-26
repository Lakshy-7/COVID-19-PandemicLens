"""Start PandemicLens:  python run.py [--port 8000] [--no-browser]"""
from __future__ import annotations

import argparse
import logging
import socket
import sys
import threading
import webbrowser

import uvicorn

from app.config import get_settings
from app.main import create_app


def port_is_free(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.5)
        return probe.connect_ex(("127.0.0.1" if host == "0.0.0.0" else host, port)) != 0


def main() -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Run the PandemicLens dashboard")
    parser.add_argument("--port", type=int, default=settings.port)
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if not port_is_free(settings.host, args.port):
        print(f"Port {args.port} is already in use. Try: python run.py --port {args.port % 65535 + 1}",
              file=sys.stderr)
        return 1

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    url = f"http://127.0.0.1:{args.port}"
    print(f"\n  PandemicLens is starting at {url}  (press Ctrl+C to stop)\n")
    if not args.no_browser:
        threading.Timer(3.0, webbrowser.open, args=(url,)).start()
    uvicorn.run(create_app(settings), host=settings.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
