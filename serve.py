#!/usr/bin/env python3
"""Play Meeko on this machine without Docker. Standard library only.

    python serve.py              http://localhost:8080
    python serve.py --lan        reachable from other machines on the network
"""
import argparse, functools, pathlib, webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, '.js': 'text/javascript', '.webp': 'image/webp', '.bin': 'application/octet-stream'}

    def end_headers(self):
        self.send_header('Cache-Control', 'no-cache'); super().end_headers()

    def log_message(self, *a): pass


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--port', type=int, default=8080); ap.add_argument('--lan', action='store_true'); ap.add_argument('--open', action='store_true'); a = ap.parse_args()
    root = pathlib.Path(__file__).resolve().parent / 'web'; url = f'http://localhost:{a.port}'; print('Meeko is at', url, '(Ctrl+C to stop)', flush=True)
    if a.open: webbrowser.open(url)
    try: ThreadingHTTPServer(('0.0.0.0' if a.lan else '127.0.0.1', a.port), functools.partial(Handler, directory=str(root))).serve_forever()
    except KeyboardInterrupt: pass
