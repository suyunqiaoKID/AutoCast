import json
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.app.main import create_app
from backend.app.runtime import Runtime

ADMIN, GSI, HUD = "a"*20, "b"*20, "c"*20
AUTH = {"Authorization": f"Bearer {ADMIN}"}
URL = "http://127.0.0.1:8000"
ORIGIN = {"origin": URL}
PACKET = {
    "auth": {"token": GSI}, "provider": {"timestamp": 1234567890},
    "map": {"name": "de_test", "round": 3, "team_ct": {"score": 2}},
    "phase_countdowns": {"phase": "live", "phase_ends_in": "25.2"},
    "allplayers": {"42": {"team": "CT", "name": "Test", "state": {"health": 85},
                          "position": "1, 2, 3", "forward": "1,0,0",
                          "weapons": {"weapon_0": {"name": "weapon_awp", "state": "active"}}}},
}


def client(mode="mock"):
    with patch.dict(os.environ, AUTOCAST_MODE=mode, AUTOCAST_DEEPSEEK="0", AUTOCAST_DB=":memory:", AUTOCAST_PORT="8000",
                    AUTOCAST_ADMIN_TOKEN=ADMIN, AUTOCAST_GSI_TOKEN=GSI,
                    AUTOCAST_HUD_TOKEN=HUD, AUTOCAST_INTERVAL="2", AUTOCAST_DELAY="0"):
        return TestClient(create_app(), base_url=URL)


class ApiTests(unittest.TestCase):
    def test_mock_controls(self):
        with client() as c:
            self.assertEqual(c.post("/api/gsi", json=PACKET).status_code, 409)
            self.assertEqual(c.post("/api/control", json={"action": "pause"}).status_code, 401)
            with c.websocket_connect("ws://127.0.0.1:8000/ws/studio", headers=ORIGIN) as ws:
                ws.send_text("")
                self.assertEqual(len(ws.receive_json()["players"]), 10)
                for body in ({"action": "pause"}, {"action": "focus", "target": "1"},
                             {"action": "style", "style": "aggressive"}):
                    self.assertEqual(c.post("/api/control", headers=AUTH, json=body).status_code, 200)
                    frame = ws.receive_json()
                    self.assertTrue(frame["paused"])
                self.assertEqual(frame["director"]["current"], "1")
                self.assertEqual(frame["director"]["style"], "aggressive")

    def test_manual_commentary_access(self):
        body = {"action": "say", "speaker": "B", "text": "  战术暂停测试  "}
        with client() as c:
            self.assertEqual(c.post("/api/control", json=body).status_code, 401)
            for text in ("  ", "a"*81, "a\nb"):
                self.assertEqual(c.post("/api/control", json=dict(body, text=text),
                                        headers=AUTH).status_code, 422)
            self.assertEqual(c.post("/api/control", headers=AUTH, json=body).status_code, 200)
            with c.websocket_connect("ws://127.0.0.1:8000/ws/hud", headers=ORIGIN) as ws:
                ws.send_text("")
                line = ws.receive_json()["captions"][0]
                self.assertEqual(line["text"], body["text"].strip())
                self.assertEqual(line["kind"], "manual")
                c.post("/api/control", headers=AUTH, json={"action": "silence"})
                self.assertFalse(ws.receive_json()["captions"])
        with client("live") as c:
            self.assertEqual(c.post("/api/control", headers=AUTH, json=body).status_code, 409)

    def test_gsi(self):
        with client("live") as c:
            post = lambda data: c.post("/api/gsi", json=data)
            self.assertFalse(c.get("/api/health").json()["source"])
            self.assertEqual(post({}).status_code, 401)
            self.assertEqual(post(dict(PACKET, provider={})).status_code, 422)
            self.assertTrue(post(PACKET).json()["accepted"])
            self.assertFalse(post(PACKET).json()["accepted"])
            self.assertFalse(post(dict(PACKET, provider={"timestamp": 2})).json()["accepted"])
            self.assertTrue(post({"auth": PACKET["auth"], "provider": {"timestamp": 1234567891},
                                  "map": {"team_t": {"score": 1}}}).json()["accepted"])
            self.assertEqual(c.post("/api/control", headers=AUTH, json={"action": "restart"}).status_code, 409)
            for _ in range(2):
                with c.websocket_connect("ws://127.0.0.1:8000/ws/hud", headers=ORIGIN) as ws:
                    ws.send_text(HUD)
                    frame = ws.receive_json()
                    self.assertNotIn("position", str(frame))
                    self.assertNotIn(GSI, str(frame))
                    self.assertEqual(frame["players"][0]["hp"], 85)
                    self.assertEqual(frame["players"][0]["weapon"], "awp")
                    self.assertEqual(frame["seconds"], 26)
                    self.assertFalse(frame["feed"])
                    self.assertIsNone(frame["director"]["current"])

    def test_auth(self):
        with client("live") as c:
            with self.assertRaises(WebSocketDisconnect):
                with c.websocket_connect("ws://127.0.0.1:8000/ws/studio", headers=ORIGIN) as ws:
                    ws.send_text(HUD)
                    ws.receive_json()
            with self.assertRaises(WebSocketDisconnect):
                with c.websocket_connect("ws://127.0.0.1:8000/ws/hud", headers={"origin": "https://invalid.example"}):
                    pass

    def test_live_requires_credentials(self):
        with patch.dict(os.environ, AUTOCAST_MODE="live", AUTOCAST_ADMIN_TOKEN=""):
            with self.assertRaises(ValueError):
                create_app()

    def test_replay_and_delay(self):
        rt = Runtime("mock", ":memory:", 5, 1)
        self.addCleanup(rt.journal.close)
        for i in range(5):
            rt.source.advance(i)
            rt.publish(i, {})
        self.assertIsNone(rt.latest)
        rt.release(5)
        self.assertEqual(json.loads(rt.latest)["feed"], [])
        rt.release(9)
        frames = list(rt.journal.replay(rt.state.match))
        self.assertEqual(len(frames), 5)
        self.assertEqual(json.loads(rt.latest), frames[-1])
        self.assertEqual(len(frames[-1]["feed"]), 1)
