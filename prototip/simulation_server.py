"""Serve the self-contained HandPilot 3D simulation on localhost."""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from sys import argv
from threading import Timer
from webbrowser import open as open_browser


ROOT = Path(__file__).resolve().parent


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".mjs": "text/javascript"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_POST(self):
        self.send_error(405, "Simulasyon komut kabul etmez")


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 4180), Handler)
    print("HandPilot 3D Simülasyon: http://127.0.0.1:4180")
    if "--open" in argv[1:]:
        Timer(0.8, lambda: open_browser("http://127.0.0.1:4180/")).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
