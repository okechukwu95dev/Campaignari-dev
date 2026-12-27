"""Single-worker Socket Mode listener for individually reviewed originals."""
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import sqlite3
import threading
import wave
from contextlib import closing
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit

import yt_dlp
from slack_sdk import WebClient
from slack_sdk.socket_mode import SocketModeClient
from slack_sdk.socket_mode.response import SocketModeResponse


def features(private=None):
    defaults = json.loads(Path(__file__).with_name("features.json").read_text())
    keys = {"show_progress", "show_output_format"}
    if not isinstance(defaults, dict) or set(defaults) != keys:
        raise ValueError("Invalid release flag names")
    override = {} if private is None else private
    if not isinstance(override, dict) or set(override) - keys:
        raise ValueError("Unknown private flag")
    if any(type(value) is not bool for source in (defaults, override) for value in source.values()):
        raise ValueError("Expected Boolean flags")
    return {**defaults, **override}


def canonical(text):
    link = text.strip().removeprefix("!audio ").strip().strip("<>").split("|")[0]
    u = urlsplit(link)
    if u.scheme != "https" or u.username is not None or u.port is not None:
        raise ValueError
    if u.hostname == "youtu.be":
        key = u.path[1:]
    elif u.hostname in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"):
        if u.path == "/watch":
            key, = parse_qs(u.query).get("v", [])
        else:
            key = re.sub("^/(shorts|embed|live)/", "", u.path)
    else:
        raise ValueError
    if not re.fullmatch("[A-Za-z0-9_-]{11}", key):
        raise ValueError
    return key


class Excluded(Exception):
    pass


def preferences(title, channel, settings):
    # Optional owner choices only. Both lists start empty. No URL blocklist.
    # Example structure: {"exclude": [], "excluded_channels": []}
    if channel in settings.get("excluded_channels", []):
        raise Excluded
    for phrase in settings.get("exclude", []):
        if phrase.strip() and phrase.strip().casefold() in title.casefold():
            raise Excluded


def gate(meta, key, policy, settings=None):
    if (meta.get("id") != key or meta.get("_type", "video") != "video"
            or meta.get("is_live") or meta.get("track")
            or meta.get("channel_id") != policy["channel_id"]
            or meta.get("uploader_id") != policy["handle"]
            or not 0 < (meta.get("duration") or 0) < 3600):
        raise PermissionError
    preferences(meta.get("title") or "", meta["channel_id"], settings or {})
    preferences(meta.get("title") or "", meta["channel_id"], policy)  # legacy per-item exclusions


def verify(path):
    with path.open("rb") as f:
        h = f.read(12)
    if h[:4] != b"RIFF" or h[8:] != b"WAVE" or int.from_bytes(h[4:8], "little")+8 != path.stat().st_size:
        raise ValueError
    with wave.open(str(path)) as f:
        if f.getparams()[:3] != (2, 2, 44100) or not f.getnframes():
            raise ValueError
        f.setpos(f.getnframes()-1)
        if len(f.readframes(1)) != 4:
            raise ValueError


def supplied(source, destination):
    """Convert one operator-supplied local audio file. Never used for Slack text."""
    source = source.resolve(strict=True)
    if not source.is_file() or destination.exists():
        raise ValueError("Expected an input file and a new output path")
    with TemporaryDirectory(dir=destination.parent) as tmp:
        path = Path(tmp)/"converted.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
                        "-format_whitelist", "wav,flac,mp3,ogg", "-i", str(source),
                        "-map", "0:a:0", "-map_metadata", "-1", "-vn", "-ar", "44100",
                        "-ac", "2", "-c:a", "pcm_s16le", str(path)], check=True, timeout=600)
        verify(path)
        path.rename(destination)


def review_status(policy):
    if not isinstance(policy, dict) or not policy.get("handle") or not policy.get("channel_id"):
        return "Missing source review or uploader identity."
    if policy.get("basis", "original") not in ("original", "authorized", "public-domain"):
        return "Unknown rights basis."
    evidence = policy.get("evidence")
    if policy.get("basis", "original") != "original" and not (isinstance(evidence, str) and evidence.strip()):
        return "Missing review evidence."
    return None


def diagnose(cfg, link):
    flags = features(cfg.get("features"))
    try:
        key = canonical(link)
    except ValueError:
        return dict(features=flags, status="invalid", reason="Expected one supported HTTPS video link.")
    reason = review_status(cfg.get("approved", {}).get(key))
    return dict(features=flags, status="blocked" if reason else "pending",
                reason=reason or "Review recorded. Live identity, metadata, preferences and access still require checks.")


def extract(key, root, approved, settings=None):
    # Required external-source checks. Local supplied files never enter this path.
    policy = approved.get(key)
    reason = review_status(policy)
    if reason:
        raise PermissionError(reason)
    url = "https://www.youtube.com/watch?v=" + key
    opts = dict(quiet=True, noplaylist=True, format="bestaudio/best", cachedir=False,
                retries=0, extractor_retries=0, fragment_retries=0,
                abort_on_unavailable_fragment=True)
    with yt_dlp.YoutubeDL(opts) as client:
        meta = client.extract_info(url, download=False)
    gate(meta, key, policy, settings)
    target = root / (key + ".wav")
    if target.exists():
        verify(target)
        return target

    def check(item, *, incomplete=False):
        if not incomplete:
            gate(item, key, policy, settings)

    with TemporaryDirectory(dir=root) as tmp:
        opts.update(match_filter=check, outtmpl=str(Path(tmp)/"clip.%(ext)s"),
                    postprocessors=[dict(key="FFmpegExtractAudio", preferredcodec="wav")],
                    postprocessor_args={"extractaudio+ffmpeg_o":
                                        ["-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le"]})
        with yt_dlp.YoutubeDL(opts) as client:
            client.process_ie_result(meta, download=True)
        path = Path(tmp)/"clip.wav"
        verify(path)
        path.replace(target)
    return target


class Queue:
    def __init__(self, root, config, web):
        self.root, self.config, self.web = root, config, web
        self.flags = features(config.get("features"))
        self.db = root / "jobs.sqlite"
        with closing(sqlite3.connect(self.db)) as db, db:
            if db.execute("PRAGMA user_version").fetchone()[0] not in (0, 1):
                raise ValueError("Unsupported ledger version")
            db.execute("CREATE TABLE IF NOT EXISTS jobs(ts TEXT PRIMARY KEY, video TEXT, state TEXT)")
            db.execute("PRAGMA user_version=1")

    def receive(self, client, request):
        payload = request.payload
        event = payload.get("event", {})
        if (request.type == "events_api" and payload.get("team_id") == self.config["team"]
                and event.get("type") == "message" and event.get("channel") == self.config["channel"]
                and event.get("user") in self.config["users"] and event.get("ts")
                and not any(event.get(k) for k in ("bot_id", "subtype", "thread_ts"))
                and "http" in event.get("text", "")):
            try:
                key = canonical(event["text"])
            except ValueError:
                key = None
            with closing(sqlite3.connect(self.db)) as db, db:
                db.execute("INSERT OR IGNORE INTO jobs VALUES(?,?,'queued')", (event["ts"], key))
        client.send_socket_mode_response(SocketModeResponse(envelope_id=request.envelope_id))

    def step(self):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            job = db.execute("SELECT ts,video FROM jobs WHERE state='queued' ORDER BY rowid LIMIT 1").fetchone()
            if not job:
                return False
            ts, key = job
            db.execute("UPDATE jobs SET state='working' WHERE ts=?", (ts,))
        route = dict(channel=self.config["channel"], thread_ts=ts)
        state = "failed"
        try:
            if not key:
                raise ValueError
            if self.flags["show_progress"]:
                suffix = " Output: 44.1 kHz stereo PCM16 WAV." if self.flags["show_output_format"] else ""
                self.web.chat_postMessage(**route, text="Checking source and access." + suffix)
            wav = extract(key, self.root, self.config.get("approved", {}), self.config.get("preferences", {}))
            verify(wav)
            state = "uncertain"
            self.web.files_upload_v2(**route, file=str(wav), filename=wav.name, title=wav.name)
            state = "sent"
        except Exception as error:
            message = "Delivery unconfirmed. Check the thread before retrying." if state == "uncertain" else (
                "Excluded by your preferences." if isinstance(error, Excluded) else
                "Rights record missing or source metadata mismatch." if isinstance(error, PermissionError) else
                "Provider access failed." if isinstance(error, yt_dlp.utils.DownloadError) else
                "Check the link or conversion.")
            try:
                self.web.chat_postMessage(**route, text=message)
            except Exception:
                pass
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE jobs SET state=? WHERE ts=?", (state, ts))
        return True


def main():
    from fcntl import flock, LOCK_EX, LOCK_NB
    root = Path("/data")
    lock = (root/"listener.lock").open("a")
    flock(lock, LOCK_EX | LOCK_NB)
    cfg = json.loads(Path("/run/secrets/config").read_text())
    if cfg["schema"] != 1 or not cfg["channel"] or not cfg["team"] or not cfg["users"]:
        raise ValueError("Invalid config")
    web = WebClient(token=Path("/run/secrets/bot").read_text().strip(), retry_handlers=[])
    auth = web.auth_test()
    scopes = auth.headers.get("x-oauth-scopes", [])
    if isinstance(scopes, list):
        scopes = ",".join(scopes)
    if auth["team_id"] != cfg["team"] or not {"groups:history", "chat:write", "files:write"} <= set(scopes.replace(" ", "").split(",")):
        raise PermissionError
    web.conversations_history(channel=cfg["channel"], limit=1)
    jobs = Queue(root, cfg, web)
    socket = SocketModeClient(app_token=Path("/run/secrets/app").read_text().strip(), web_client=web)
    socket.socket_mode_request_listeners.append(jobs.receive)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    socket.connect()
    while not stop.is_set():
        if socket.is_connected():
            Path("/tmp/ready").touch()
        else:
            Path("/tmp/ready").unlink(missing_ok=True)
        if not jobs.step():
            stop.wait(1)
    socket.close()


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--supplied":
        supplied(Path(sys.argv[2]), Path(sys.argv[3]))
    elif len(sys.argv) == 3 and sys.argv[1] == "--check":
        print(json.dumps(diagnose(json.loads(Path("/run/secrets/config").read_text()), sys.argv[2])))
    elif len(sys.argv) == 1:
        main()
    else:
        raise SystemExit("Usage: worker.py [--supplied INPUT OUTPUT | --check URL]")
