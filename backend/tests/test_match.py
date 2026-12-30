import unittest

from backend.app.commentary import narrate
from backend.app.director import Director
from backend.app.simulator import Simulator


class MatchTests(unittest.TestCase):
    def test_match(self):
        sim, director = Simulator(), Director()
        s = sim.state
        seen, phases, scores = set(), set(), {}
        quiet_trades = 0
        for tick in range(600):
            if not sim.advance(tick):
                break
            phases.add(s.phase)
            decision = director.decide(s, tick)
            self.assertTrue(s.players[decision["target"]].alive)
            narrate(s, tick)
            for e in s.events:
                self.assertNotIn(e["id"], seen)
                seen.add(e["id"])
                if e["kind"] == "start":
                    self.assertEqual(sum(p.alive for p in s.players.values()), 10)
                    self.assertEqual(len(s.feed), 0)
                    self.assertEqual(len(s.captions), 1)
                if e["kind"] == "kill":
                    self.assertTrue(next(p for p in s.players.values() if p.name == e["killer"]).alive)
                    self.assertEqual(s.feed[0]["victim"], e["victim"])
                    if s.captions and s.captions[0]["id"] == e["id"]:
                        self.assertIn(e["victim"], s.captions[0]["text"])
                    else:
                        self.assertFalse(e["opening"])
                        self.assertEqual(e["count"], 1)
                        for side in ("CT", "T"):
                            self.assertGreaterEqual(sum(p.alive and p.side == side
                                                        for p in s.players.values()), 3)
                        quiet_trades += 1
                if e["kind"] == "win":
                    scores[e["team"]] = scores.get(e["team"], 0)+1
            for team in s.teams.values():
                self.assertEqual(team["score"], scores.get(team["name"], 0))
        self.assertGreater(quiet_trades, 0)
        self.assertIn("halftime", phases)
        self.assertEqual(s.phase, "gameover")
        self.assertEqual(max(scores.values()), 13)
        self.assertEqual(sum(scores.values()), s.round)

    def test_before_kill_manual_and_death(self):
        sim, d = Simulator(), Director()
        for i in range(4):
            sim.advance(i)
            decision = d.decide(sim.state, i)
        self.assertFalse(sim.state.feed)
        self.assertIn("近距离接敌可能", decision["scores"][decision["best"]]["reasons"])
        victim = sim.duels[0][1].id
        d.manual = victim
        self.assertEqual(d.decide(sim.state, 3)["current"], victim)
        sim.advance(4)
        self.assertNotEqual(d.decide(sim.state, 4)["current"], victim)
        self.assertIsNone(d.manual)

    def test_hold_and_expiry(self):
        sim, d = Simulator(), Director()
        sim.advance(0)
        s = sim.state
        first = d.decide(s, 0)["current"]
        s.carrier = "9"
        self.assertEqual(d.decide(s, .1)["current"], first)
        self.assertEqual(d.decide(s, 5)["current"], "9")
        narrate(s, 0)
        s.events.clear()
        narrate(s, 6)
        self.assertFalse(s.captions)
