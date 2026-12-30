import asyncio
import json
import os
import unittest
from collections import Counter
from unittest.mock import AsyncMock, patch

import httpx

from backend.app.review import LocalAnalyst, MatchReport
from backend.app.runtime import Runtime
from backend.app.simulator import Simulator
from backend.app.state import MatchState


class ReportTests(unittest.TestCase):
    def test_results_against_events(self):
        sim = Simulator()
        report = MatchReport()
        wins, opening, kills = Counter(), Counter(), Counter()
        dead = set()
        for tick in range(600):
            if not sim.advance(tick):
                break
            for event in sim.state.events:
                if event["kind"] == "start":
                    dead.clear()
                if event["kind"] == "kill":
                    self.assertNotIn(event["killer"], dead)
                    self.assertNotIn(event["victim"], dead)
                    if not dead:
                        opening[event["killer"]] += 1
                    dead.add(event["victim"])
                    kills[sim.state.round, event["killer"]] += 1
                if event["kind"] == "win":
                    wins[event["team"]] += 1
            report.observe(sim.state)
            report.observe(sim.state)
        result = report.result(sim.state)
        self.assertEqual(len(result["rounds"]), 21)
        self.assertEqual(result["converted"], 14)
        self.assertEqual(wins, {"SPEEDY TURTLE": 13, "NIGHTFALL": 8})
        self.assertEqual(wins, Counter(r["winner"] for r in result["rounds"]))
        self.assertEqual(len(result["players"]), 10)
        for p in result["players"]:
            self.assertEqual(p["opening"], opening[p["name"]])
            counts = [count for (_, name), count in kills.items() if p["name"] == name]
            self.assertEqual(p["kills"], sum(counts))
            self.assertEqual(p["multi"], sum(c >= 2 for c in counts))
        for r in result["highlights"]:
            self.assertEqual(kills[r["number"], r["best"]["player"]], 5)
        self.assertIsNone(report.result(MatchState("live", phase="gameover")))

    def test_automatic_summary_and_reset(self):
        rt = Runtime("mock", ":memory:", 1, 1)
        self.addCleanup(rt.journal.close)
        rt.analyst = None
        for tick in range(600):
            if not rt.source.advance(tick):
                break
            rt.publish(tick, {})
            rt.tick_review(tick)
            rt.tick_commentary(tick)
        self.assertNotIn("summary", json.loads(rt.latest))
        rt.release(tick)
        self.assertEqual(json.loads(rt.latest)["summary"]["method"], "rules")
        self.assertEqual(rt.state.captions[0]["speaker"], "A")
        rt.tick_commentary(tick+4)
        self.assertEqual(rt.state.captions[0]["speaker"], "B")
        self.assertEqual(rt.state.captions[0]["text"], rt.summary["facts"][0])
        rt.control("restart", None, tick+6)
        rt.release(tick+7)
        self.assertNotIn("summary", json.loads(rt.latest))
        self.assertEqual(rt.report.rounds, [])

    def test_live_never_configures_model(self):
        with patch.dict(os.environ, AUTOCAST_REVIEW_MODEL="example", AUTOCAST_REVIEW_PORT="invalid"):
            rt = Runtime("live", ":memory:", 0, 1)
            self.addCleanup(rt.journal.close)
            self.assertIsNone(rt.analyst)


class AnalystTests(unittest.IsolatedAsyncioTestCase):
    async def test_selection(self):
        def respond(request):
            self.assertEqual(str(request.url), "http://127.0.0.1:11434/v1/chat/completions")
            data = json.loads(request.content)
            self.assertEqual(data["model"], "test")
            self.assertEqual(json.loads(data["messages"][1]["content"]), {"0":"甲", "1":"乙"})
            return httpx.Response(200, json={
                "choices": [{"message": {"content": '{"index":1}'}}],
                "usage": {"total_tokens": 42}})
        result = await LocalAnalyst("test", 11434).choose(
            ["甲", "乙"], transport=httpx.MockTransport(respond))
        self.assertEqual(result, dict(method="local", selected=1, tokens=42))

    async def test_bad_model_output_falls_back(self):
        for content in ('{"index":true}', '{"index":1,"text":"编造"}', '{"index":-1}',
                        '{"index":2}', 'not json', 'x' * 66000):
            def respond(request):
                return httpx.Response(200, json={"choices":[{"message":{"content":content}}]})
            result = await LocalAnalyst("test", 11434).choose(
                ["甲", "乙"], transport=httpx.MockTransport(respond))
            self.assertEqual(result, dict(method="fallback", selected=0, tokens=None))

    async def test_timeout(self):
        def timeout(request):
            raise httpx.ReadTimeout("offline")
        result = await LocalAnalyst("test", 11434).choose(
            ["fact"], transport=httpx.MockTransport(timeout))
        self.assertEqual(result["method"], "fallback")

    async def test_restart_cancels_inflight_review(self):
        rt = Runtime("mock", ":memory:", 0, 1)
        self.addCleanup(rt.journal.close)
        rt.summary = dict(facts=["old"], method="pending")
        rt.analyst = AsyncMock()
        async def blocked(facts):
            await asyncio.Event().wait()
        rt.analyst.choose.side_effect = blocked
        rt.tick_review(0)
        task = rt.analysis
        await asyncio.sleep(0)
        rt.control("restart", None, .1)
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertIsNone(rt.summary)
        self.assertIsNone(rt.analysis)
        self.assertFalse(rt.state.captions)
