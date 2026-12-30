"""Compressed, deterministic MR12 exhibition match. No external game data."""
from random import Random

from .state import MatchState, Player

ROSTERS = (("SPEEDY TURTLE", ["KID", "Tide", "echo", "Moss", "Vega"]),
           ("NIGHTFALL", ["Nox", "Kestrel", "orbit", "Flint", "Lux"]))


class Simulator:
    def __init__(self):
        self.state = s = MatchState("mock", map="de_mirage", phase="warmup")
        self.tick = -1
        self.rng = Random(42)
        for i, side in enumerate(("CT", "T")):
            name, roster = ROSTERS[i]
            s.teams[side] = dict(name=name, score=0)
            for slot, nick in enumerate(roster):
                pid = str(5 * i + slot)
                s.players[pid] = Player(pid, nick, side, kills=0, deaths=0, assists=0)
        self.reset_players()

    def reset_players(self):
        s = self.state
        for p in s.players.values():
            ct = p.side == "CT"
            p.hp, p.armor, p.round_kills = 100, 100, 0
            p.money = self.rng.randrange(1, 46) * 100
            p.weapon = "AWP" if int(p.id) % 5 == 1 else ("M4A1-S" if ct else "AK-47")
            p.forward = (1 if ct else -1, 0, 0)
            p.position = (0 if ct else 2200, 300 * (int(p.id) % 5), 0)
        s.carrier = next(p.id for p in s.players.values() if p.side == "T")
        s.bomb = "carried"

    def start_round(self):
        s = self.state
        if s.round == 12:
            s.teams["CT"], s.teams["T"] = s.teams["T"], s.teams["CT"]
            for p in s.players.values():
                p.side = "T" if p.side == "CT" else "CT"
        s.next_round(s.round + 1)
        self.reset_players()
        s.phase, s.seconds = "freezetime", 3
        winner_name = ROSTERS[0 if s.round % 5 in (1, 2, 4) else 1][0]
        self.winner = next(side for side, t in s.teams.items() if t["name"] == winner_name)
        winners = [p for p in s.players.values() if p.side == self.winner]
        losers = [p for p in s.players.values() if p.side != self.winner]
        self.rng.shuffle(winners)
        self.rng.shuffle(losers)
        # Keep the bomb carrier alive until the plant.
        for group in (winners, losers):
            group.sort(key=lambda p: p.id == s.carrier)
        self.duels = []
        for i in range(5):
            if i < 2 + s.round % 3:
                self.duels.append((losers[-1], winners[i]))
            killer = winners[-1] if s.round % 4 == 0 or i >= 2 else winners[i+1]
            self.duels.append((killer, losers[i]))
        # Both opening duelists are alive for either ordering. Include holds and comebacks.
        if s.round % 3 != 0:
            self.duels[0], self.duels[1] = self.duels[1], self.duels[0]
        s.emit("start")

    def advance(self, now):
        s = self.state
        if s.phase == "gameover":
            return False
        self.tick += 1
        s.seq += 1
        s.events.clear()
        t = self.tick
        if t == 0:
            self.start_round()
        elif t < 3:
            s.seconds = 3 - t
        elif t < 3 + 2 * len(self.duels):
            s.phase = "live"
            attacker, victim = self.duels[(t-3)//2]
            if t == 9:
                s.bomb, s.carrier = "planted", None
                s.emit("plant")
            s.seconds = 40 - (t-9)*3 if t >= 9 else 115 - (t-3)*12
            if t % 2:
                for p in (attacker, victim):
                    p.position = (900 if p.side == "CT" else 1100, t*90, 0)
                victim.hp = self.rng.randint(12, 64)
                victim.combat_at = now
            else:
                victim.hp = 0
                victim.deaths += 1
                attacker.kills += 1
                attacker.round_kills += 1
                attacker.combat_at = now
                s.emit("kill", opening=not s.feed, killer=attacker.name, victim=victim.name,
                       weapon=attacker.weapon, side=attacker.side, count=attacker.round_kills)
        elif s.phase == "live":
            if self.winner == "CT" and s.bomb == "planted":
                s.bomb = "defused"
                s.emit("defuse")
            s.phase, s.seconds = "over", 0
            team = s.teams[self.winner]
            team["score"] += 1
            s.emit("win", team=team["name"], side=self.winner)
        elif s.phase == "over" and s.teams[self.winner]["score"] == 13:
            s.phase = "gameover"
            s.emit("finish", team=s.teams[self.winner]["name"])
        elif s.round == 12 and s.phase == "over":
            s.phase = "halftime"
            s.emit("half")
        else:
            self.tick = -1
        return True
