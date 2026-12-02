#!/usr/bin/env python3
"""Stream cava spectrum frames from the system output to the Gallery over local SSE.

A web page cannot hear desktop audio, so Gallery listens on http://127.0.0.1:47831/
for lines of 0-1000 bar values. cava only runs while a page is connected and the
bridge exits after a minute with no listeners.
"""
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get('VOLUTA_CAVA_PORT', '47831'))
BARS = 64
CONFIG = f"""[general]
bars = {BARS}
framerate = 30
[input]
method = pulse
source = auto
[output]
method = raw
raw_target = /dev/stdout
data_format = ascii
ascii_max_range = 1000
bar_delimiter = 59
frame_delimiter = 10
"""

lock = threading.Lock()
clients = set()
state = {'process': None, 'idle_since': time.monotonic()}


def pump(process, config):
    for line in process.stdout:
        with lock:
            if not re.fullmatch(r'[0-9;]+;?\s*', line):
                continue  # cava prints a terminal title before the frames.
            for client in list(clients):
                client.append(line)
    os.unlink(config)
    with lock:
        if state['process'] is process:
            state['process'] = None


def ensure_cava():
    with lock:
        process = state['process']
        if process and process.poll() is None:
            return
        handle = tempfile.NamedTemporaryFile('w', suffix='.conf', delete=False)
        handle.write(CONFIG)
        handle.close()
        try:
            process = subprocess.Popen(['cava', '-p', handle.name], stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, text=True)
        except OSError:
            os.unlink(handle.name)
            raise
        state['process'] = process
        threading.Thread(target=pump, args=(process, handle.name), daemon=True).start()


def stop_cava():
    process = state['process']
    if process and process.poll() is None:
        process.terminate()
    state['process'] = None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        queue = []
        with lock:
            queue_holder = _Queue(queue)
            clients.add(queue_holder)
        try:
            ensure_cava()
            while True:
                time.sleep(1 / 30)
                with lock:
                    lines, queue[:] = queue[-1:], []
                if lines:
                    self.wfile.write(f'data: {lines[-1].strip()}\n\n'.encode())
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            with lock:
                clients.discard(queue_holder)
                if not clients:
                    state['idle_since'] = time.monotonic()
                    stop_cava()


class _Queue:
    """List-like sink so pump() can append without knowing the handler."""
    def __init__(self, items):
        self.items = items

    def append(self, line):
        self.items.append(line)


def watchdog(server):
    while True:
        time.sleep(5)
        with lock:
            idle = not clients and time.monotonic() - state['idle_since'] > 60
        if idle:
            server.shutdown()
            return


def main():
    try:
        server = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    except OSError:
        return 0  # Another bridge already serves this port.
    server.daemon_threads = True
    threading.Thread(target=watchdog, args=(server,), daemon=True).start()
    server.serve_forever()
    return 0


if __name__ == '__main__':
    sys.exit(main())
