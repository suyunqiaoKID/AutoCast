import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app.gsi import Observer, Snapshot
from backend.observer_setup import FILENAME, configure_gsi, locate_cfg, prepare_live


class SetupTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.cfg = self.root / "game/csgo/cfg"
        self.cfg.mkdir(parents=True)

    def test_install_and_reuse_only_our_config(self):
        self.assertEqual(locate_cfg(str(self.root)), self.cfg.resolve())
        self.assertEqual(locate_cfg(str(self.cfg)), self.cfg.resolve())
        other = self.cfg / "gamestate_integration_another.cfg"
        other.write_text("unchanged")
        token, created = configure_gsi(self.cfg, 18009)
        self.assertTrue(created)
        data = (self.cfg / FILENAME).read_bytes()
        self.assertTrue(data.startswith(b'"AutoCaster Observer"'))
        self.assertIn(b"http://127.0.0.1:18009/api/gsi", data)
        self.assertIn(token.encode(), data)
        self.assertEqual(configure_gsi(self.cfg, 18009), (token, False))
        with self.assertRaises(ValueError):
            configure_gsi(self.cfg, 8000)
        self.assertEqual((self.cfg / FILENAME).read_bytes(), data)
        self.assertEqual(other.read_text(), "unchanged")

    def test_refuse_unrecognized_config(self):
        existing = self.cfg / FILENAME
        existing.write_text("private-custom")
        with self.assertRaises(ValueError):
            configure_gsi(self.cfg, 8000)
        self.assertEqual(existing.read_text(), "private-custom")

    def test_no_api_key_persisted_on_misconfiguration(self):
        with patch.dict(os.environ, DEEPSEEK_API_KEY="x"*20, AUTOCAST_GSI_TOKEN="x"*20):
            with self.assertRaises(ValueError):
                prepare_live(str(self.cfg), 8000)
        self.assertFalse((self.cfg / FILENAME).exists())

    def test_only_gsi_token_enters_cfg(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "secret-api"}, clear=True), patch("builtins.print"):
            prepare_live(str(self.cfg), 8000)
            tokens = {os.environ[f"AUTOCAST_{k}_TOKEN"] for k in ("ADMIN", "HUD", "GSI")}
            self.assertEqual(len(tokens), 3)
            self.assertEqual(os.environ["AUTOCAST_MODE"], "live")
            data = (self.cfg / FILENAME).read_text()
            self.assertNotIn("secret-api", data)
            self.assertEqual([t for t in tokens if t in data], [os.environ["AUTOCAST_GSI_TOKEN"]])


class LiveStateTests(unittest.TestCase):
    def setUp(self):
        self.source = Observer()

    def ingest(self, stamp, ct=4, t=3, phase="live", number=8, win=None, bomb="carried", partial=False):
        roster = {str(i): {"team": "CT" if i < 5 else "T",
                           "state": {"health": 100 if i % 5 < (ct if i < 5 else t) else 0}}
                  for i in range(10)}
        if partial:
            del roster["0"]["state"]
        packet = Snapshot(provider={"timestamp": stamp}, map={"name": "de_nuke", "round": number},
                          round={"phase": phase, "win_team": win}, allplayers=roster, bomb={"state": bomb})
        self.assertTrue(self.source.ingest(packet, stamp))
        return self.source.state.events

    def test_strength_expires_before_winner_is_known(self):
        for end in ({"ct": 0}, {"phase": "over", "partial": True}):
            with self.subTest(end=end):
                self.source = Observer()
                self.ingest(1)
                s = self.source.state
                q = s.commentary
                q.advance(s, 1)
                self.ingest(2, 3, 3)
                q.advance(s, 2)
                self.assertTrue(q.pending)
                self.ingest(3, **end)
                q.advance(s, 3)
                self.assertFalse(q.active or q.pending or q.closed)
                self.assertEqual(q.dropped, 1)
                self.ingest(4, phase="over", win="T")
                q.advance(s, 4)
                self.assertEqual(q.active.kind, "live_result")

    def test_join_no_fake_kills_and_end_once(self):
        self.assertEqual(self.ingest(1)[0]["reason"], "join")
        self.assertFalse(self.ingest(2))
        self.assertEqual(self.ingest(3, 3, 3)[0]["reason"], "level")
        self.assertEqual(self.ingest(4, 1, 2)[0]["reason"], "clutch")
        self.assertEqual(self.ingest(5, 1, 1)[0]["reason"], "duel")
        event = self.ingest(6, 1, 0, "over", 9, "CT")[0]
        self.assertEqual((event["kind"], event["side"], event["round"]), ("live_result", "CT", 9))
        self.assertFalse(self.ingest(7, 1, 0, "over", 9, "CT"))
        self.assertFalse(self.ingest(8, 5, 5, "freezetime", 9))
        self.assertEqual(self.source.state.round, 10)
        self.assertFalse(self.ingest(9, 5, 5, "live", 9))
        self.assertEqual(self.ingest(10, 5, 4, "live", 9)[0]["reason"], "advantage")
        self.assertFalse(self.source.state.feed)

    def test_missing_fields_and_aborted_defuse(self):
        self.assertFalse(self.ingest(1, partial=True))
        self.assertEqual(self.ingest(2, bomb="planted")[0]["kind"], "plant")
        self.assertFalse(self.ingest(3, bomb="defusing"))
        self.assertFalse(self.ingest(4, bomb="planted"))
        end = self.ingest(5, phase="over", win="CT", bomb="defused")
        self.assertEqual([e["kind"] for e in end], ["defuse"])
        self.assertFalse(self.ingest(6, phase="over", win="CT", bomb="defused"))
