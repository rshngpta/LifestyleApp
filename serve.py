"""
serve.py — One command to run everything locally.

Usage:
    python serve.py

This starts:
  • FastAPI backend  → http://localhost:8000
  • Frontend HTML    → http://localhost:3000/frontend.html
  • Swagger docs     → http://localhost:8000/docs
"""

import subprocess
import threading
import http.server
import socketserver
import os
import sys
import time
import webbrowser

FRONTEND_PORT = 3000
API_PORT      = 8000
FRONTEND_FILE = "frontend.html"


# ── Simple static file server for the frontend ──────────────
class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # suppress request logs to keep terminal clean


def serve_frontend():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    with socketserver.TCPServer(("", FRONTEND_PORT), QuietHandler) as httpd:
        print(f"  🌐  Frontend  → http://localhost:{FRONTEND_PORT}/{FRONTEND_FILE}")
        httpd.serve_forever()


# ── Start FastAPI via uvicorn ────────────────────────────────
def start_api():
    print(f"  ⚡  FastAPI   → http://localhost:{API_PORT}")
    print(f"  📖  Swagger   → http://localhost:{API_PORT}/docs")
    subprocess.run(
        [sys.executable, "-m", "uvicorn", "main:app",
         "--host", "0.0.0.0",
         "--port", str(API_PORT),
         "--reload"],
        check=True
    )


if __name__ == "__main__":
    print("\n" + "─" * 50)
    print("  LifeRhythm — Local Dev Server")
    print("─" * 50)

    # Start frontend server in background thread
    t = threading.Thread(target=serve_frontend, daemon=True)
    t.start()

    # Short delay then open browser
    def open_browser():
        time.sleep(2)
        url = f"http://localhost:{FRONTEND_PORT}/{FRONTEND_FILE}"
        print(f"\n  ✅  Opening browser → {url}\n")
        webbrowser.open(url)

    threading.Thread(target=open_browser, daemon=True).start()

    # Start API (blocking — runs in foreground so Ctrl+C stops everything)
    try:
        start_api()
    except KeyboardInterrupt:
        print("\n\n  Stopped. Goodbye!\n")