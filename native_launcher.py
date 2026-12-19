"""Native messaging host: launch the background bridge only on request."""
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
PORT = 18745


def read_message(stream):
    header = stream.read(4)
    if len(header) != 4:
        return None
    length = struct.unpack("<I", header)[0]
    if not 0 < length <= 65536:
        return None
    payload = stream.read(length)
    if len(payload) != length:
        return None
    return json.loads(payload)


def reply(data):
    raw = json.dumps(data, separators=(",", ":")).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I", len(raw)) + raw)
    sys.stdout.buffer.flush()


def listener_ready():
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.15):
            return True
    except OSError:
        return False


def launch():
    if listener_ready():
        return {"ok": True, "state": "running"}
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    if not pythonw.is_file():
        return {"ok": False, "error": "Pythonw.exe not found"}
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    args = [str(pythonw), "-u", str(ROOT / "main.py")]
    options = dict(cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    try:
        subprocess.Popen(args, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **options)
    except OSError:
        subprocess.Popen(args, creationflags=flags, **options)
    for _ in range(30):
        if listener_ready():
            return {"ok": True, "state": "started"}
        time.sleep(0.1)
    return {"ok": False, "error": "SavageCloud did not open local port 18745"}


if __name__ == "__main__":
    if os.name == "nt":
        import msvcrt
        msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
        msvcrt.setmode(sys.stdout.fileno(), os.O_BINARY)
    try:
        message = read_message(sys.stdin.buffer)
        if isinstance(message, dict) and message.get("action") == "start":
            reply(launch())
        else:
            reply({"ok": False, "error": "Invalid action"})
    except Exception as exc:
        reply({"ok": False, "error": str(exc)})
