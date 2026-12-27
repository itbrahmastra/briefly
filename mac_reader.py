#!/usr/bin/env python3
"""
Reeder macOS Intelligence Launcher
Runs the FastAPI backend and opens a native macOS WebKit window via PyWebView.
"""
from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

APP_DIR = Path(__file__).resolve().parent


def find_free_port(start_port: int = 8520) -> int:
    for port in range(start_port, start_port + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start_port


def start_server(port: int):
    import asyncio
    import api
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    config = uvicorn.Config(
        api.app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        access_log=False
    )
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    loop.run_until_complete(server.serve())


def wait_for_server(url: str, timeout: float = 6.0) -> bool:
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            with urllib.request.urlopen(f"{url}/api/feeds", timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.15)
    return False


def main():
    parser = argparse.ArgumentParser(description="Briefly — Reeder-Style RSS Reader & Intelligence")
    parser.add_argument("--browser", action="store_true", help="Launch in default browser (Safari) instead of native window")
    parser.add_argument("--port", type=int, default=0, help="Custom port to bind to")
    args = parser.parse_args()

    port = args.port or find_free_port()
    url = f"http://127.0.0.1:{port}"

    # Start FastAPI server thread
    server_thread = threading.Thread(target=start_server, args=(port,), daemon=True)
    server_thread.start()

    print(f"🚀 Briefly backend starting on {url} ...")
    if not wait_for_server(url):
        print(f"⚠️ Server startup check timed out, attempting connection anyway...")

    if args.browser:
        print(f"🌐 Opening {url} in your browser...")
        webbrowser.open(url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nShutting down Briefly.")
            sys.exit(0)
    else:
        try:
            import webview
            print("✨ Launching Briefly native macOS window...")
            window = webview.create_window(
                title="Briefly",
                url=url,
                width=1280,
                height=840,
                min_size=(900, 600),
                text_select=True,
                zoomable=True,
                confirm_close=False
            )
            webview.start(debug=False)
            sys.exit(0)
        except Exception as e:
            print(f"⚠️ PyWebView native window encountered an issue ({e}). Falling back to browser...")
            webbrowser.open(url)
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                print("\nShutting down Briefly.")
                sys.exit(0)


if __name__ == "__main__":
    main()
