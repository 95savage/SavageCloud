"""SavageCloud — local SoundCloud → Discord Rich Presence bridge."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path
import os
import struct
import uuid
import hmac
import json
import math
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, urlunsplit

CLIENT_ID = "1573318538976952443"
HOST, PORT = "127.0.0.1", 18745
BRIDGE_KEY = "sc-9ef147c78f594b6cb673ab4034d1aa49"
SMALL_IMAGE = "savagecloud_logo"
FALLBACK_IMAGE = "savagecloud_logo"
IDLE_IMAGE = "savagecloud_logo"
IDLE_STALE_AFTER = 8.0
PAUSE_LIMIT = 600.0
STALE_AFTER = 12.0
MIN_UPDATE_INTERVAL = 5.0


def clean_text(value, limit=128):
    return " ".join(value.split())[:limit] if isinstance(value, str) else ""


def safe_url(value, domains):
    if not isinstance(value, str) or len(value) > 2048:
        return ""
    try:
        parts = urlsplit(value)
        host = (parts.hostname or "").lower()
        if parts.scheme == "https" and not parts.username and not parts.password:
            if any(host == domain or host.endswith("." + domain) for domain in domains):
                return value
    except ValueError:
        pass
    return ""


def public_sc_url(value):
    url = safe_url(value, ("soundcloud.com",))
    if not url:
        return ""
    parts = urlsplit(url)
    # Do not expose query tracking or private share tokens to Discord viewers.
    segments = [part for part in parts.path.split("/") if part]
    if len(segments) >= 3 and segments[-1].startswith("s-"):
        segments.pop()
    path = "/" + "/".join(segments)
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def artist_page(item, track_url):
    explicit = public_sc_url(item.get("artist_url"))
    if explicit:
        return explicit
    if track_url:
        parts = urlsplit(track_url)
        path = [p for p in parts.path.split("/") if p]
        if len(path) >= 2 and parts.hostname in ("soundcloud.com", "www.soundcloud.com"):
            return urlunsplit((parts.scheme, parts.netloc, "/" + path[0], "", ""))
    return ""


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) and 0 <= value <= 864000 else None


@dataclass(frozen=True)
class Track:
    title: str
    artist: str
    artwork: str
    url: str
    artist_url: str
    position: float | None
    duration: float | None
    received: float
    wall_time: float

    @classmethod
    def read(cls, item):
        title = clean_text(item.get("title"))
        if item.get("playing") is not True or not title:
            return None
        duration = number(item.get("duration"))
        position = number(item.get("position"))
        if not duration or position is None or position > duration + 2:
            duration = position = None
        elif position > duration:
            position = duration
        track_url = public_sc_url(item.get("url"))
        return cls(
            title, clean_text(item.get("artist")),
            safe_url(item.get("artwork"), ("sndcdn.com", "soundcloud.com")),
            track_url, artist_page(item, track_url),
            position, duration, time.monotonic(), time.time(),
        )

    @property
    def identity(self):
        return self.url, self.title, self.artist, self.artist_url, self.artwork, self.duration

    @property
    def start(self):
        return None if self.position is None else self.wall_time - self.position

    def options(self, activity_type):
        result = {"activity_type": activity_type, "details": self.title}
        if self.artist:
            result["state"] = self.artist
            if self.artist_url:
                result["state_url"] = self.artist_url
        if self.url:
            result["details_url"] = self.url
            result["large_url"] = self.url
        if self.artwork or FALLBACK_IMAGE:
            result["large_image"] = self.artwork or FALLBACK_IMAGE
        if SMALL_IMAGE:
            result["small_image"] = SMALL_IMAGE
            result["small_text"] = "SavageCloud"
        if self.start is not None and self.duration is not None:
            result["start"] = int(self.start * 1000)
            result["end"] = int((self.start + self.duration) * 1000)
        return result


@dataclass(frozen=True)
class Idle:
    start: float

    @property
    def identity(self):
        return ("idle",)

    def options(self, activity_type):
        return {
            "activity_type": activity_type,
            "details": "SavageCloud",
            "state": "Exploring SoundCloud...",
            "large_image": IDLE_IMAGE,
            "large_text": "SavageCloud",
            "start": int(self.start * 1000),
        }


@dataclass(frozen=True)
class Paused:
    track: Track
    start: float
    paused_at: float

    @property
    def identity(self):
        return ("paused", self.track.title, self.track.url)

    def options(self, activity_type):
        suffix = " — On pause..."
        result = {
            "activity_type": activity_type,
            "details": "SavageCloud",
            "state": clean_text(self.track.title, 128 - len(suffix)) + suffix,
            "large_image": IDLE_IMAGE,
            "large_text": "SavageCloud",
            "start": int(self.start * 1000),
        }
        if self.track.url:
            result["state_url"] = self.track.url
        return result


class MediaStore:
    def __init__(self):
        self.lock = threading.Lock()
        self.sources = {}
        self.open_sources = {}
        self.last_played = {}
        self.paused = {}
        self.session_start = None

    def _prune(self, now):
        self.open_sources = {key: value for key, value in self.open_sources.items()
                             if now - value[0] <= IDLE_STALE_AFTER}
        self.sources = {key: value for key, value in self.sources.items()
                        if key in self.open_sources and now - value.received <= STALE_AFTER}
        self.last_played = {key: value for key, value in self.last_played.items()
                            if key in self.open_sources}
        self.paused = {key: value for key, value in self.paused.items()
                       if key in self.open_sources}
        if not self.open_sources:
            self.session_start = None

    def update(self, source, item):
        if source == "health":
            return
        track = Track.read(item)
        now = time.monotonic()
        with self.lock:
            self._prune(now)
            if item.get("event") == "close" or item.get("diagnostic") in ("page closed", "tab closed", "window closed"):
                self.open_sources.pop(source, None)
                self.sources.pop(source, None)
                self.last_played.pop(source, None)
                self.paused.pop(source, None)
                if not self.open_sources:
                    self.session_start = None
                return
            if self.session_start is None:
                self.session_start = time.time()
            started = self.open_sources.get(source, (now, time.time()))[1]
            self.open_sources[source] = (now, started)
            if item.get("event") == "lease":
                return
            if track:
                self.sources[source] = track
                self.last_played[source] = track
                self.paused.pop(source, None)
            elif item.get("playing") is False and not str(item.get("diagnostic", "")).startswith("reader error"):
                self.sources.pop(source, None)
                if source in self.last_played and source not in self.paused:
                    self.paused[source] = Paused(self.last_played[source], self.session_start, now)

    def active(self):
        with self.lock:
            now = time.monotonic()
            self._prune(now)
            track = max(self.sources.values(), key=lambda x: x.received, default=None)
            if track:
                return track
            paused = max((p for p in self.paused.values() if now - p.paused_at < PAUSE_LIMIT),
                         key=lambda p: p.paused_at, default=None)
            if paused:
                return paused
            if self.open_sources:
                return Idle(self.session_start)
            return None


store = MediaStore()
bridge_states = {}
bridge_lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path != "/presence":
            self.send_error(404)
            return
        if self.headers.get("Host") != f"{HOST}:{PORT}":
            self.send_error(403)
            return
        if not hmac.compare_digest(self.headers.get("X-SavageCloud-Key", ""), BRIDGE_KEY):
            self.send_error(403)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 16384:
                raise ValueError("Invalid length")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("Invalid payload")
            source = payload.get("source")
            if not isinstance(source, str) or not source or len(source) > 100:
                raise ValueError("Invalid source")
            store.update(source, payload)
            if payload.get("event") == "lease":
                self.send_response(204)
                self.end_headers()
                return
            state = (payload.get("playing") is True, clean_text(payload.get("title")),
                     clean_text(payload.get("artist")), clean_text(payload.get("diagnostic"), 300))
            with bridge_lock:
                if bridge_states.get(source) != state:
                    bridge_states[source] = state
                    print(f"[SoundCloud] Bridge OK | playing={state[0]} | {state[2]} - {state[1]} | {state[3]}", flush=True)
        except (ValueError, TypeError, UnicodeError):
            self.send_error(400)
            return
        self.send_response(204)
        self.end_headers()


def changed(old, new):
    if old is None or new is None:
        return old is not new
    if old.identity != new.identity:
        return True
    if old.start is None or new.start is None:
        return old.start != new.start
    return abs(old.start - new.start) > 3.5


class DirectRPC:
    """Discord IPC using the native Windows Proactor pipe transport."""

    def __init__(self, client_id):
        self.client_id = client_id
        self.loop = asyncio.new_event_loop()
        self.reader = self.writer = None
        self.pipe = None

    async def _send(self, opcode, data):
        raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.writer.write(struct.pack("<II", opcode, len(raw)) + raw)
        await asyncio.wait_for(self.writer.drain(), 3)

    async def _read(self):
        header = await self.reader.readexactly(8)
        opcode, size = struct.unpack("<II", header)
        if size > 1024 * 1024:
            raise RuntimeError("Invalid IPC frame size")
        raw = await self.reader.readexactly(size)
        return opcode, json.loads(raw)

    async def _expect(self, nonce=None):
        async with asyncio.timeout(4):
            while True:
                opcode, data = await self._read()
                if opcode == 3:  # PING -> PONG
                    await self._send(4, data)
                    continue
                if opcode == 2:
                    raise RuntimeError(f"IPC CLOSE: {data.get('code')}: {data.get('message')}")
                if opcode != 1:
                    continue
                if data.get("evt") == "ERROR" and (nonce is None or data.get("nonce") == nonce):
                    info = data.get("data") or {}
                    raise RuntimeError(f"RPC ERROR {info.get('code')}: {info.get('message')}")
                if nonce is None and data.get("evt") == "READY":
                    return data
                if nonce is not None and data.get("nonce") == nonce:
                    return data

    async def _close_pipe(self):
        writer, self.writer = self.writer, None
        self.reader = None
        if writer:
            writer.close()
            try:
                await asyncio.wait_for(writer.wait_closed(), 1)
            except Exception:
                pass

    async def _connect(self):
        errors = []
        for i in range(10):
            path = rf"\\.\pipe\discord-ipc-{i}"
            opened = False
            try:
                reader = asyncio.StreamReader()
                protocol = asyncio.StreamReaderProtocol(reader)
                transport, _ = await asyncio.wait_for(
                    self.loop.create_pipe_connection(lambda: protocol, path), 2
                )
                self.reader = reader
                self.writer = asyncio.StreamWriter(transport, protocol, reader, self.loop)
                opened = True
                await self._send(0, {"v": 1, "client_id": self.client_id})
                await self._expect()
                self.pipe = i
                return
            except Exception as exc:
                # Skip absent pipes, but distinguish an opened pipe whose handshake fails.
                if opened or getattr(exc, "winerror", None) not in (2, 3):
                    errors.append(f"pipe {i} ({'handshake' if opened else 'open'}): {type(exc).__name__}: {exc}")
                await self._close_pipe()
        raise RuntimeError("; ".join(errors) or "No Discord IPC pipe found (0-9)")

    def connect(self):
        self.loop.run_until_complete(self._connect())

    async def _activity(self, activity):
        nonce = uuid.uuid4().hex
        await self._send(1, {"cmd": "SET_ACTIVITY",
                              "args": {"pid": os.getpid(), "activity": activity},
                              "nonce": nonce})
        await self._expect(nonce)

    def update(self, **options):
        activity = {"type": int(options.get("activity_type", 2)), "status_display_type": 0}
        for field in ("details", "state", "details_url", "state_url"):
            if options.get(field):
                activity[field] = options[field]
        assets = {key: options[key] for key in ("large_image", "large_text", "large_url", "small_image", "small_text") if options.get(key)}
        if assets:
            activity["assets"] = assets
        timestamps = {key: options[key] for key in ("start", "end") if key in options}
        if timestamps:
            activity["timestamps"] = timestamps
        self.loop.run_until_complete(self._activity(activity))

    def clear(self):
        self.loop.run_until_complete(self._activity(None))

    def close(self):
        if not self.loop.is_closed():
            try:
                self.loop.run_until_complete(self._close_pipe())
            finally:
                self.loop.close()



def main():
    if os.name != "nt":
        print("SavageCloud direct IPC requires Windows.")
        return
    try:
        server = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError as exc:
        print(f"Cannot start local bridge: {exc}. Is SavageCloud already running?")
        return
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print("SavageCloud v2.2 | Waiting for SoundCloud and Discord...\n[Bridge] 127.0.0.1:18745 ready", flush=True)
    rpc = None
    published = None
    force_sync = False
    startup_deadline = time.monotonic() + 15
    empty_since = None
    last_write = -100.0
    last_error = None
    retry_at = 0
    try:
        while True:
            now = time.monotonic()
            current = store.active()
            if current is not None:
                empty_since = None
                startup_deadline = 0
            elif now >= startup_deadline:
                if empty_since is None:
                    empty_since = now
                # Clear the RPC first, and wait briefly for fast reopen.
                if now - empty_since >= 3 and (rpc is None or published is None):
                    print("[SoundCloud] No open tabs; background process stopped.", flush=True)
                    break
            if rpc is None and now >= retry_at:
                try:
                    rpc = DirectRPC(CLIENT_ID)
                    rpc.connect()
                    last_error = None
                    last_write = -100.0
                    published = None
                    force_sync = True
                    print(f"[Discord] Connected | discord-ipc-{rpc.pipe}", flush=True)
                except Exception as exc:
                    if rpc is not None:
                        try:
                            rpc.close()
                        except Exception:
                            pass
                    rpc = None
                    error = f"{type(exc).__name__}: {exc}"
                    if error != last_error:
                        print(f"[Discord] Waiting: {error}", flush=True)
                        last_error = error
                    retry_at = now + 5
            if rpc is not None:
                current = store.active()
                should_write = force_sync or changed(published, current) or (current is not None and now - last_write >= 45)
                if should_write and (current is None or now - last_write >= MIN_UPDATE_INTERVAL):
                    try:
                        if current:
                            rpc.update(**current.options(2))
                            if isinstance(current, Idle):
                                print("[Idle] Exploring SoundCloud...", flush=True)
                            elif isinstance(current, Paused):
                                print(f"[Paused] {current.track.title}", flush=True)
                            else:
                                print(f"[Playing] {current.artist} - {current.title}", flush=True)
                        else:
                            rpc.clear()
                            print("[SoundCloud] Presence cleared", flush=True)
                        published = current
                        force_sync = False
                        last_write = time.monotonic()
                    except Exception as exc:
                        print(f"[Discord] Reconnecting: {exc}", flush=True)
                        try:
                            rpc.close()
                        except Exception:
                            pass
                        rpc = None
                        published = None
                        retry_at = time.monotonic() + 5
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nSavageCloud | Stopped", flush=True)
    finally:
        if rpc is not None:
            try:
                rpc.clear()
            except Exception:
                pass
            try:
                rpc.close()
            except Exception:
                pass
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    # pythonw has no visible console; retain troubleshooting output.
    if sys.executable.lower().endswith("pythonw.exe") or sys.stdout is None or sys.stderr is None:
        log_path = Path(__file__).resolve().parent / "SavageCloud.log"
        if log_path.exists() and log_path.stat().st_size > 2 * 1024 * 1024:
            log_path.unlink()
        log_stream = log_path.open("a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = log_stream
    main()
