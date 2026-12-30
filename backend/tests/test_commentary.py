import json
import unittest

from backend.app.commentary import narrate
from backend.app.gsi import Snapshot
from backend.app.runtime import Runtime
from backend.app.state import MatchState


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.s = MatchState("mock", round=1)
        self.q = self.s.commentary

    def send(self, now, kind=None, **values):
        self.s.seq += 1
        self.s.events.clear()
        if kind:
            self.s.emit(kind, **values)
        narrate(self.s, now)

    def kill(self, now, count=1):
        self.send(now, "kill", count=count, killer="KID", victim=f"Enemy{count}")

    def test_duel_interrupts_clutch_but_not_plant(self):
        self.send(0, "live_call", reason="clutch", text="一打二")
        self.send(.1, "live_call", reason="duel", text="单挑")
        self.assertEqual(self.q.active.text, "单挑")
        self.send(.2, "plant")
        self.send(.3, "live_call", reason="duel", text="回防单挑")
        self.assertEqual(self.q.active.kind, "plant")
        self.assertEqual(self.q.interruptions, 2)
        self.send(1.2)
        self.assertEqual(self.q.active.text, "回防单挑")

    def test_latest_strength_expires_at_deadline(self):
        self.send(0, "live_call", reason="join", text="初始")
        self.send(.1, "live_call", reason="level", text="平局")
        self.send(.2, "live_call", reason="advantage", text="领先")
        self.assertEqual([t.text for t in self.q.pending], ["领先"])
        self.assertEqual(self.q.dropped, 1)
        self.send(self.q.due)
        self.assertFalse(self.q.pending)
        self.assertEqual(self.q.dropped, 2)

    def test_late_terminal_cannot_reopen_finish(self):
        self.send(0, "finish", team="Home")
        self.send(.1, "defuse")
        self.send(5, "win", side="CT", team="Home")
        self.assertFalse(self.q.active or self.q.pending)
        self.assertEqual(self.q.dropped, 2)
        self.send(6, "review", text="复盘")
        self.assertEqual(self.q.active.kind, "review")
        self.s.next_round(2)
        self.send(7, "defuse")
        self.assertEqual(self.q.active.kind, "defuse")

    def test_interrupt_and_dedupe(self):
        self.send(0, "start")
        opening = self.s.events[0]
        self.kill(.1)
        self.kill(.2, 5)
        self.assertIn("ACE", self.q.active.text)
        self.assertEqual(self.q.interruptions, 2)
        self.s.events.append(opening)
        narrate(self.s, .3)
        self.assertFalse(self.q.pending)
        self.assertEqual(len(self.q.history), 3)

    def test_cooldown_and_turn_taking(self):
        self.send(0, "manual", speaker="A", text="一")
        self.send(.1, "manual", speaker="A", text="二")
        self.send(.2, "manual", speaker="B", text="三")
        self.assertEqual(self.q.active.text, "一")
        self.send(3)
        self.assertEqual(self.q.active.text, "三")
        self.send(6)
        self.assertFalse(self.q.pending)
        self.assertEqual(self.q.dropped, 1)
        self.assertFalse(self.s.captions)
        self.assertEqual(len(self.q.history), 2)

    def test_bounded_queue(self):
        for i in range(30):
            self.send(i/100, "manual", speaker="A", text=str(i))
        self.assertEqual(len(self.q.pending), self.q.capacity)
        self.assertEqual(self.q.dropped, 29-self.q.capacity)
        self.kill(.5, 3)
        self.assertIn("三杀", self.q.active.text)

    def test_clear_each_round(self):
        self.kill(0)
        self.kill(.1)
        late = self.s.events[0]
        self.assertTrue(self.q.pending)
        self.s.next_round(2)
        self.s.events = [late]
        narrate(self.s, .2)
        self.assertFalse(self.q.pending or self.s.captions or self.q.history)
        self.send(.3, "start")
        self.assertEqual(self.q.active.speaker, "B")
        self.assertNotIn("现金", self.q.active.text)

    def test_end_of_round_combines_defuse(self):
        self.kill(0)
        self.kill(.1)
        self.s.events.clear()
        self.s.seq += 1
        self.s.bomb = "defused"
        self.s.emit("win", side="CT", team="Home")
        self.s.emit("defuse")
        narrate(self.s, .2)
        self.assertEqual(self.q.active.text, "拆包成功，Home 拿下这分。")
        self.assertFalse(self.q.pending)
        self.kill(.3)
        self.assertFalse(self.q.pending)
        self.send(.4, "finish", team="Home")
        self.assertEqual(self.q.active.kind, "finish")
        self.send(10)
        self.assertFalse(self.s.captions)

    def test_discard_old_kill_after_burst(self):
        self.kill(0)
        self.kill(.1)
        self.kill(.2, 2)
        self.assertEqual(self.q.dropped, 1)
        self.send(2)
        self.assertIn("双杀", self.q.active.text)
        self.assertFalse(self.q.pending)


class ClockTests(unittest.TestCase):
    def runtime(self, mode="mock", delay=0):
        rt = Runtime(mode, ":memory:", delay, 1)
        self.addCleanup(rt.journal.close)
        return rt

    def test_delayed_expiry_without_game_events(self):
        rt = self.runtime("live", 4)
        for i, status in enumerate(["carried", "planted"]):
            rt.ingest(Snapshot(provider={"timestamp": i}, bomb={"state": status}), {}, i)
        self.assertIsNone(rt.latest)
        rt.tick_commentary(4)
        rt.release(5)
        frame = json.loads(rt.latest)
        self.assertEqual(frame["captions"][0]["kind"], "plant")
        rt.release(8)
        expired = json.loads(rt.latest)
        self.assertFalse(expired["captions"] or expired["events"])
        self.assertEqual(expired["director"], frame["director"])
        self.assertEqual(len(expired["commentary"]["history"]), 1)
        rt.tick_commentary(50)
        self.assertEqual(rt.state.seq, 3)

    def test_pause_and_silence(self):
        rt = self.runtime()
        rt.source.advance(0)
        rt.publish(0, {})
        rt.control("pause", None, .1)
        self.assertFalse(rt.state.captions)
        rt.control("resume", None, .2)
        rt.control("silence", None, .3)
        rt.control("restart", None, 1)
        rt.source.advance(2)
        rt.publish(2, {})
        self.assertTrue(rt.state.commentary.muted)
        rt.control("unsilence", None, 3)
        self.assertFalse(rt.state.captions)
        rt.control("say", {"text": "开始测试", "speaker": "B"}, 4)
        self.assertEqual(rt.state.captions[0]["kind"], "manual")

    def test_live_new_map_stays_silent(self):
        rt = self.runtime("live")
        rt.control("silence", None, 0)
        for i, name in enumerate(["de_one", "de_two"]):
            rt.ingest(Snapshot(provider={"timestamp": i}, map={"name": name}), {}, i+1)
        self.assertTrue(rt.state.commentary.muted)
