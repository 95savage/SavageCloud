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
import re
import threading
import time
from dataclasses import dataclass, replace
from datetime import date, timedelta
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, urlunsplit

CLIENT_ID = "1573318538976952443"
PROJECT_URL = "https://github.com/95savage/SavageCloud"
DOWNLOAD_URL = PROJECT_URL + "/releases/latest"
DOWNLOAD_LABEL = "Download SavageCloud"
SETTINGS_PATH = Path(__file__).resolve().with_name("settings.json")
WEEKLY_PATH = SETTINGS_PATH.with_name("weekly_artists.json")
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


def weekly_artist_suffix(weeks):
    if weeks <= 0:
        return ""
    return " • #1 last week" if weeks == 1 else f" • #1 for {weeks} weeks"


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
    repeat_count: int = 1
    weekly_top: int = 0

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
        return self.url, self.title, self.artist, self.artist_url, self.artwork, self.duration, self.repeat_count, self.weekly_top

    @property
    def start(self):
        return None if self.position is None else self.wall_time - self.position

    def options(self, activity_type, large_logo_tooltip=True):
        result = {"activity_type": activity_type, "details": self.title}
        if self.artist:
            suffix = weekly_artist_suffix(self.weekly_top)
            result["state"] = clean_text(self.artist, 128 - len(suffix)) + suffix
            if suffix:
                result["weekly_suffix"] = suffix
            if self.artist_url:
                result["state_url"] = self.artist_url
        if self.url:
            result["details_url"] = self.url
        if self.artwork:
            result["large_image"] = self.artwork
            if self.url:
                result["large_url"] = self.url
        elif FALLBACK_IMAGE:
            result["large_image"] = FALLBACK_IMAGE
            result["large_url"] = PROJECT_URL
            if large_logo_tooltip:
                result["large_text"] = "SavageCloud"
        if SMALL_IMAGE:
            result["small_image"] = SMALL_IMAGE
            result["small_text"] = "SavageCloud"
            result["small_url"] = PROJECT_URL
        if self.repeat_count >= 3:
            result["repeat_text"] = f"×{self.repeat_count} on repeat"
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

    def options(self, activity_type, large_logo_tooltip=True):
        result = {
            "activity_type": activity_type,
            "details": "SavageCloud",
            "details_url": PROJECT_URL,
            "state": "Exploring SoundCloud...",
            "large_image": IDLE_IMAGE,
            "large_url": PROJECT_URL,
            "start": int(self.start * 1000),
        }
        if large_logo_tooltip:
            result["large_text"] = "SavageCloud"
        return result


@dataclass(frozen=True)
class Paused:
    track: Track
    start: float
    paused_at: float

    @property
    def identity(self):
        return ("paused", self.track.title, self.track.url)

    def options(self, activity_type, large_logo_tooltip=True):
        suffix = " — On pause..."
        result = {
            "activity_type": activity_type,
            "details": "SavageCloud",
            "details_url": PROJECT_URL,
            "state": clean_text(self.track.title, 128 - len(suffix)) + suffix,
            "large_image": IDLE_IMAGE,
            "large_url": PROJECT_URL,
            "start": int(self.start * 1000),
        }
        if large_logo_tooltip:
            result["large_text"] = "SavageCloud"
        if self.track.url:
            result["state_url"] = self.track.url
        return result


def same_song(a, b):
    if a.url and b.url:
        first, second = urlsplit(a.url), urlsplit(b.url)
        return first.path.rstrip("/") == second.path.rstrip("/") and (
            (first.hostname or "").removeprefix("www.") == (second.hostname or "").removeprefix("www."))
    return (a.title, a.artist) == (b.title, b.artist)


def artist_key(name):
    # Compare display names, not uploader URLs: case variants are one artist.
    return unicodedata.normalize("NFC", clean_text(name)).casefold()


# SoundCloud often lists multiple artists in its display-name field.
# Split separators, not arbitrary substrings (e.g. "x" inside a name).
ARTIST_SEPARATOR = re.compile(
    r"\s*[,;]\s*|\s+(?:&|x|×|\+|feat\.?|ft\.?|featuring)\s+",
    re.IGNORECASE,
)


def artist_keys(name):
    if not isinstance(name, str):
        return ()
    # Parenthetical feature credits are also common, e.g. "A (feat. B)".
    name = re.sub(r"\s*\((?:feat\.?|ft\.?|featuring)\s+([^()]*)\)", r", \1",
                  name, flags=re.IGNORECASE)
    return tuple(dict.fromkeys(key for part in ARTIST_SEPARATOR.split(name)
                               if (key := artist_key(part))))


def week_start(day):
    return day - timedelta(days=day.weekday())


class WeeklyArtists:
    """Local weekly counts; no network, account credentials or track history."""
    def __init__(self, path=None, today=date.today):
        self.path = Path(path) if path is not None else None
        self.today = today
        self.weeks = {}
        self.winners = {}
        if self.path is not None:
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    # v2.6.0 stored the weeks directly at the root.
                    if raw.get("version") in (2, 3):
                        counts_data = raw.get("weeks", {})
                        winners_data = raw.get("winners", {})
                    else:
                        counts_data, winners_data = raw, {}
                    if isinstance(winners_data, dict):
                        for week, artist in winners_data.items():
                            try:
                                day = date.fromisoformat(week)
                            except ValueError:
                                continue
                            if day.weekday() == 0 and artist_key(artist):
                                self.winners[day.isoformat()] = artist_key(artist)
                    if not isinstance(counts_data, dict):
                        counts_data = {}
                    for week, artists in counts_data.items():
                        try:
                            day = date.fromisoformat(week)
                            if day.weekday() != 0 or not isinstance(artists, dict):
                                continue
                        except ValueError:
                            continue
                        counts = {}
                        for name, count in artists.items():
                            keys = (artist_key(name),) if raw.get("version") == 3 else artist_keys(name)
                            if type(count) is int and count > 0:
                                for key in keys:
                                    if key:
                                        counts[key] = counts.get(key, 0) + count
                        self.weeks[day.isoformat()] = counts
                    # Persist the migrated totals immediately. Archived winner
                    # names are preserved; their original counts no longer exist.
                    if raw.get("version") != 3:
                        self._save()
            except FileNotFoundError:
                pass
            except (OSError, ValueError):
                print("[Weekly] Could not read saved artist counts.", flush=True)

    def record(self, artist):
        keys = artist_keys(artist)
        if not keys:
            return False
        monday = week_start(self.today())
        current = monday.isoformat()
        previous = (monday - timedelta(days=7)).isoformat()
        # Keep recent totals and archive only the winner of older weeks.
        # An absent week remains absent: it breaks a winning streak.
        for week, counts in list(self.weeks.items()):
            if week < previous:
                winner = self._winner_of(counts)
                if winner:
                    self.winners[week] = winner
                del self.weeks[week]
        counts = self.weeks.setdefault(current, {})
        for key in keys:
            counts[key] = counts.get(key, 0) + 1
        self._save()
        return True

    def _save(self):
        if self.path is not None:
            temp = self.path.with_suffix(".tmp")
            try:
                temp.write_text(json.dumps({"version": 3, "weeks": self.weeks,
                                            "winners": self.winners}, ensure_ascii=False), encoding="utf-8")
                os.replace(temp, self.path)
            except OSError as exc:
                print(f"[Weekly] Could not save artist counts: {exc}", flush=True)

    @staticmethod
    def _winner_of(counts):
        # Deterministic winner when play counts tie.
        return min(counts, key=lambda key: (-counts[key], key)) if counts else None

    def _winner_for(self, monday):
        week = monday.isoformat()
        if week in self.weeks:
            return self._winner_of(self.weeks[week])
        return self.winners.get(week)

    def champion(self):
        """Previous completed week's winner and consecutive winning weeks."""
        monday = week_start(self.today()) - timedelta(days=7)
        winner = self._winner_for(monday)
        if not winner:
            return None, 0
        weeks = 1
        while monday.toordinal() > 7:
            monday -= timedelta(days=7)
            if self._winner_for(monday) != winner:
                break
            weeks += 1
        return winner, weeks

    def winner(self):
        return self.champion()[0]

    def streak_for(self, artist):
        winner, weeks = self.champion()
        return weeks if winner and winner in artist_keys(artist) else 0

    def is_top(self, artist):
        return self.streak_for(artist) > 0


class RepeatStreak:
    """Count successive plays from observed playback, not repeated heartbeats."""
    def __init__(self):
        self.last = None
        self.count = 1
        self.covered = 0.0
        self.paused = False
        self.weekly_counted = False

    def observe(self, track):
        prev = self.last
        if prev is None or not same_song(prev, track):
            self.count = 1
            self.covered = 0.0
            self.weekly_counted = False
        elif (prev.position is not None and track.position is not None
              and prev.duration is not None and track.duration is not None
              and abs(prev.duration - track.duration) <= 3):
            duration = track.duration
            delta = track.position - prev.position
            elapsed = max(0.0, track.received - prev.received)
            # Tolerate polling/whole-second timestamp rounding at the loop boundary.
            edge = min(10.0, max(2.5, duration * 0.06))
            wrapped = (delta < -max(2.0, duration * 0.4)
                       and prev.position >= duration - edge
                       and track.position <= edge)
            if wrapped:
                # Require observed playback across most of the last pass.
                # This avoids counting a typical seek-to-end/seek-to-start.
                if self.covered >= duration * 0.65:
                    self.count += 1
                    self.weekly_counted = False
                self.covered = track.position if track.position <= edge else 0.0
            elif delta > 0:
                plausible = (3.0 if self.paused else elapsed * 1.5 + 2.0)
                if delta <= plausible and (elapsed <= 20 or self.paused):
                    self.covered += delta
                else:
                    self.covered = 0.0
            elif delta < -2:
                self.covered = 0.0
        # Keep the last valid sample across occasional missing DOM timestamps,
        # but never infer a completed pass solely from missing data.
        if (prev is None or not same_song(prev, track)
                or (track.position is not None and track.duration is not None)):
            self.last = track
        self.paused = False
        return replace(track, repeat_count=self.count)


class MediaStore:
    def __init__(self, weekly=None):
        self.weekly = weekly if weekly is not None else WeeklyArtists()
        self.lock = threading.Lock()
        self.sources = {}
        self.open_sources = {}
        self.last_played = {}
        self.paused = {}
        self.repeats = {}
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
        self.repeats = {key: value for key, value in self.repeats.items()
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
                self.repeats.pop(source, None)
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
                streak = self.repeats.setdefault(source, RepeatStreak())
                track = streak.observe(track)
                # Count once per observed play, after at least 30 seconds of
                # real progress (half the duration for tracks under a minute).
                if (not streak.weekly_counted and track.duration
                        and streak.covered >= min(30.0, track.duration / 2)):
                    streak.weekly_counted = self.weekly.record(track.artist)
                self.sources[source] = track
                self.last_played[source] = track
                self.paused.pop(source, None)
            elif item.get("playing") is False and not str(item.get("diagnostic", "")).startswith("reader error"):
                self.sources.pop(source, None)
                if source in self.repeats:
                    self.repeats[source].paused = True
                if source in self.last_played and source not in self.paused:
                    self.paused[source] = Paused(self.last_played[source], self.session_start, now)

    def active(self):
        with self.lock:
            now = time.monotonic()
            self._prune(now)
            track = max(self.sources.values(), key=lambda x: x.received, default=None)
            if track:
                return replace(track, weekly_top=self.weekly.streak_for(track.artist))
            paused = max((p for p in self.paused.values() if now - p.paused_at < PAUSE_LIMIT),
                         key=lambda p: p.paused_at, default=None)
            if paused:
                return paused
            if self.open_sources:
                return Idle(self.session_start)
            return None


store = MediaStore(WeeklyArtists(WEEKLY_PATH))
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


def load_settings():
    try:
        settings = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        if isinstance(settings, dict):
            return settings
    except (OSError, ValueError):
        pass
    return {}


def classify_discord_path(path):
    # Discord's Phoenix and Electron builds may have the same executable name.
    # Use the installation path, not the name alone. Unknown is conservative.
    parts = str(path or "").replace("/", "\\").lower().split("\\")
    if any("phoenix" in part for part in parts):
        return "phoenix"
    if parts[-1] in ("discord.exe", "discordcanary.exe", "discordptb.exe", "discorddevelopment.exe") and any(part.startswith("app-") for part in parts):
        return "classic"
    return "unknown"


def pipe_server_image(transport):
    """Read only the executable path of the local RPC pipe server, if available."""
    if os.name != "nt":
        return ""
    try:
        import ctypes
        from ctypes import wintypes
        pipe = transport.get_extra_info("pipe")
        if pipe is None:
            return ""
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetNamedPipeServerProcessId.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.ULONG)]
        kernel.GetNamedPipeServerProcessId.restype = wintypes.BOOL
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        kernel.QueryFullProcessImageNameW.restype = wintypes.BOOL
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel.CloseHandle.restype = wintypes.BOOL
        pid = wintypes.ULONG()
        if not kernel.GetNamedPipeServerProcessId(pipe.fileno(), ctypes.byref(pid)):
            return ""
        process = kernel.OpenProcess(0x1000, False, pid.value)  # QUERY_LIMITED_INFORMATION
        if not process:
            return ""
        try:
            capacity = wintypes.DWORD(32768)
            buffer = ctypes.create_unicode_buffer(capacity.value)
            if kernel.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(capacity)):
                return buffer.value
        finally:
            kernel.CloseHandle(process)
    except (OSError, AttributeError, TypeError, ValueError):
        pass
    return ""


class RPCRejected(RuntimeError):
    def __init__(self, code, message):
        super().__init__(f"RPC ERROR {code}: {message}")
        self.code = code


class DirectRPC:
    """Discord IPC using the native Windows Proactor pipe transport."""

    def __init__(self, client_id):
        self.client_id = client_id
        self.loop = asyncio.new_event_loop()
        self.reader = self.writer = None
        self.pipe = None
        settings = load_settings()
        mode = settings.get("discord_client", "auto")
        self.mode = mode if mode in ("auto", "classic", "phoenix") else "auto"
        self.tooltip_override = settings.get("large_logo_tooltip", "auto")
        self.client_kind = "unknown"
        self.payload_level = 0

    @property
    def large_logo_tooltip(self):
        # Phoenix currently renders large_text as a third row in this layout.
        if isinstance(self.tooltip_override, bool):
            return self.tooltip_override
        return self.client_kind == "classic"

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
                    raise RPCRejected(info.get("code"), info.get("message"))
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
                self.client_kind = self.mode if self.mode != "auto" else classify_discord_path(pipe_server_image(transport))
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

    def build_activity(self, options):
        activity = {"type": int(options.get("activity_type", 2))}
        if self.payload_level == 0:
            activity["status_display_type"] = 0
        for field in ("details", "state", "details_url", "state_url"):
            if options.get(field) and (self.payload_level < 2 or not field.endswith("_url")):
                activity[field] = options[field]
        assets = {key: options[key] for key in ("large_image", "large_text", "large_url", "small_image", "small_text", "small_url")
                  if options.get(key) and (self.payload_level < 2 or not key.endswith("_url"))}
        repeat_text = options.get("repeat_text")
        if repeat_text:
            if self.client_kind == "classic":
                suffix = " · " + repeat_text
                state = activity.get("state", "")
                weekly_suffix = options.get("weekly_suffix", "")
                if weekly_suffix and state.endswith(weekly_suffix):
                    suffix = weekly_suffix + suffix
                    state = state.removesuffix(weekly_suffix)
                artist = clean_text(state, 128 - len(suffix))
                activity["state"] = artist + suffix if artist else repeat_text
            else:
                # Phoenix renders this asset caption below the artist. On
                # unidentified clients the field may instead be a tooltip.
                assets["large_text"] = repeat_text
        if assets:
            activity["assets"] = assets
        if self.payload_level < 3:
            activity["buttons"] = [{"label": DOWNLOAD_LABEL, "url": DOWNLOAD_URL}]
        # Classic Discord RPC uses epoch seconds. Phoenix has been observed
        # working with the previous millisecond payload, retained for it.
        divisor = 1000 if self.client_kind == "classic" else 1
        timestamps = {key: int(options[key] // divisor) for key in ("start", "end") if key in options}
        if timestamps:
            activity["timestamps"] = timestamps
        return activity

    def update(self, **options):
        while True:
            try:
                self.loop.run_until_complete(self._activity(self.build_activity(options)))
                return
            except RPCRejected as exc:
                # Older clients can reject newer optional fields. Negotiate
                # a reduced payload only after an explicit validation error.
                if str(exc.code) != "4000" or self.payload_level >= 3:
                    raise
                self.payload_level += 1
                print(f"[Discord] Activity compatibility level {self.payload_level}: {exc}", flush=True)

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
    print("SavageCloud v2.6.2 | Waiting for SoundCloud and Discord...\n[Bridge] 127.0.0.1:18745 ready", flush=True)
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
                    print(f"[Discord] Connected | discord-ipc-{rpc.pipe} | client={rpc.client_kind}", flush=True)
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
                            rpc.update(**current.options(2, rpc.large_logo_tooltip))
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
