import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from yt_dlp.postprocessor.ffmpeg import FFmpegExtractAudioPP
import worker


class Flow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.web = Mock()
        self.meta = dict(id="Synthetic01", uploader_id="@fixture", channel_id="fixture", duration=1)
        cfg = dict(team="team", channel="room", users=["tester"],
                   approved={"Synthetic01": dict(handle="@fixture", channel_id="fixture")})
        self.jobs = worker.Queue(self.root, cfg, self.web)
        self.event = dict(type="message", channel="room", user="tester", ts="1.1",
                          text="!audio https://youtu.be/Synthetic01")

    def submit(self, **change):
        client = Mock()
        self.jobs.receive(client, SimpleNamespace(type="events_api", envelope_id="fixture",
                          payload=dict(team_id="team", event={**self.event, **change})))
        client.send_socket_mode_response.assert_called_once()

    def state(self):
        with sqlite3.connect(self.jobs.db) as db:
            return db.execute("SELECT state FROM jobs").fetchall()

    def test_original(self):
        def local(client, info, download):
            client.params["match_filter"](info)
            src = Path(client.params["outtmpl"]["default"]).with_suffix(".flac")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "sine=frequency=440:sample_rate=16000:duration=1", str(src)], check=True)
            FFmpegExtractAudioPP(client, preferredcodec="wav").run(dict(filepath=str(src), ext="flac"))

        self.submit()
        self.submit()
        with patch.object(worker.yt_dlp.YoutubeDL, "extract_info", return_value=self.meta), \
             patch.object(worker.yt_dlp.YoutubeDL, "process_ie_result", local):
            self.jobs.step()
            self.assertEqual(self.state(), [("sent",)])
            self.web.files_upload_v2.assert_called_once()
            self.assertEqual(self.web.files_upload_v2.call_args.kwargs["thread_ts"], "1.1")
            path = self.root/"Synthetic01.wav"
            worker.verify(path)
            with worker.wave.open(str(path)) as audio:
                self.assertEqual(audio.getnframes(), 44100)
            self.web.files_upload_v2.side_effect = TimeoutError
            self.submit(ts="2.2")
            self.jobs.step()
            self.submit(ts="2.2")
            self.assertFalse(self.jobs.step())
            self.assertIn(("uncertain",), self.state())
            path.write_bytes(b"broken")
            with self.assertRaises(ValueError):
                worker.verify(path)

    def test_boundaries(self):
        for change in [dict(user="other"), dict(thread_ts="1"), dict(bot_id="bot"),
                       dict(channel="other"), dict(subtype="message_changed")]:
            self.submit(**change)
        self.assertFalse(self.jobs.step())
        with patch.object(worker.yt_dlp, "YoutubeDL") as client:
            self.submit(text="https://invalid.example/video")
            self.submit(text="https://youtu.be/Unlisted001", ts="2")
            self.jobs.step()
            self.jobs.step()
            client.assert_not_called()
            self.assertEqual(self.state(), [("failed",), ("failed",)])
        self.web.files_upload_v2.assert_not_called()
        for change in [dict(is_live=True), dict(track="track"), dict(channel_id="other")]:
            with self.assertRaises(PermissionError):
                worker.gate({**self.meta, **change}, "Synthetic01", self.jobs.config["approved"]["Synthetic01"])

    def test_preferences_and_rights(self):
        key = self.meta["id"]
        record = self.jobs.config["approved"][key]
        meta = dict(self.meta, title="An example phrase")
        worker.gate(meta, key, record, {})
        for settings in [dict(exclude=["EXAMPLE phrase"]), dict(excluded_channels=["fixture"])]:
            with self.assertRaises(worker.Excluded):
                worker.gate(meta, key, record, settings)
        with patch.object(worker.yt_dlp, "YoutubeDL") as client:
            for rights in [{}, {key: dict(record, basis="public-domain")}]:
                with self.assertRaises(PermissionError):
                    worker.extract(key, self.root, rights, {})
            client.assert_not_called()

    def test_supplied(self):
        src = self.root/"fixture.flac"
        dst = self.root/"out.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "sine=frequency=500:duration=0.2", str(src)], check=True)
        worker.supplied(src, dst)
        worker.verify(dst)
        with self.assertRaises(ValueError):
            worker.supplied(src, dst)

    def test_release_flags_and_diagnostics(self):
        flags = worker.features()
        self.assertEqual(set(flags), {"show_progress", "show_output_format"})
        self.assertFalse(worker.features({"show_progress": False})["show_progress"])
        for invalid in [{"unknown": True}, {"show_progress": "false"}, []]:
            with self.assertRaises(ValueError):
                worker.features(invalid)
        with patch.object(worker.yt_dlp, "YoutubeDL") as client:
            link = self.event["text"]
            self.assertEqual(worker.diagnose({}, link)["status"], "blocked")
            self.assertEqual(worker.diagnose(self.jobs.config, link)["status"], "pending")
            self.assertEqual(worker.diagnose({}, "invalid")["status"], "invalid")
            client.assert_not_called()
