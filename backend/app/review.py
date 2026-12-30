"""Post-match analysis from the simulator's confirmed events, never GSI deltas."""
import asyncio
import json
import os
from collections import Counter
from dataclasses import dataclass, field

import httpx

from .state import MatchState


class MatchReport:
    """Teams are recorded at event time, before the simulator switches sides."""
    def __init__(self):
        self.openings = Counter()
        self.multis = Counter()
        self.rounds = []
        self.seen = set()
        self.best = None
        self.opening_team = None

    def observe(self, state: MatchState):
        if state.mode != "mock":
            return
        for e in state.events:
            if e["id"] in self.seen or e["kind"] not in ("start", "kill", "win"):
                continue
            self.seen.add(e["id"])
            if e["kind"] == "start":
                self.best = self.opening_team = None
            elif e["kind"] == "kill":
                team = state.teams[e["side"]]["name"]
                if e.get("opening"):
                    self.opening_team = team
                    self.openings[e["killer"]] += 1
                if e["count"] == 2:
                    self.multis[e["killer"]] += 1
                if not self.best or self.best["count"] < e["count"]:
                    self.best = dict(player=e["killer"], count=e["count"], team=team)
            else:
                self.rounds.append(dict(number=e["round"], winner=e["team"], side=e["side"],
                                        opening=self.opening_team, best=self.best))

    def result(self, state: MatchState):
        if state.mode != "mock" or state.phase != "gameover" or not self.rounds:
            return None
        table = [dict(name=p.name, team=state.teams[p.side]["name"], kills=p.kills,
                      deaths=p.deaths, opening=self.openings[p.name], multi=self.multis[p.name])
                 for p in state.players.values()]
        table.sort(key=lambda p: (-p["kills"], p["deaths"], p["name"]))
        highlights = [r for r in self.rounds if r["best"] and r["best"]["count"] >= 2]
        highlights.sort(key=lambda r: (-r["best"]["count"], r["best"]["team"] != r["winner"],
                                       -r["number"]))
        converted = sum(r["opening"] == r["winner"] for r in self.rounds)
        lead = table[0]
        facts = [
            f'{lead["name"]} 全场拿到 {lead["kills"]} 个击杀，击杀数全场最高。',
            f'{len(self.rounds)} 个回合中，首杀方赢下了 {converted} 个回合。',
        ]
        for r in highlights[:3]:
            best = r["best"]
            facts.append(f'第 {r["number"]} 回合，{best["player"]} 单局拿下 {best["count"]} 杀。')
        return dict(players=table, rounds=self.rounds, highlights=highlights[:3],
                    converted=converted, facts=facts, selected=0, method="rules", tokens=None)


@dataclass(frozen=True)
class LocalAnalyst:
    """An optional loopback-only fact selector. Free-form model text is never aired."""
    model: str
    port: int
    key: str = field(default="", repr=False)

    @classmethod
    def configured(cls):
        model = os.getenv("AUTOCAST_REVIEW_MODEL", "").strip()
        if not model:
            return None
        port = int(os.getenv("AUTOCAST_REVIEW_PORT", "11434"))
        if not 1 <= port <= 65535:
            raise ValueError("Invalid review port")
        return cls(model, port, os.getenv("AUTOCAST_REVIEW_KEY", ""))

    async def choose(self, facts, *, transport=None):
        messages = [
            {"role": "system", "content": "你是赛事复盘编辑。选出最值得播报的事实。仅输出 JSON 对象，"
             "其中 index 为所选事实的整数编号，编号从 0 开始。"},
            {"role": "user", "content": json.dumps(dict(enumerate(facts)), ensure_ascii=False)},
        ]
        headers = {"Authorization": "Bearer " + self.key} if self.key else {}
        url = f"http://127.0.0.1:{self.port}/v1/chat/completions"
        tokens = None
        try:
            async with asyncio.timeout(4), httpx.AsyncClient(
                    trust_env=False, follow_redirects=False, transport=transport) as client:
                async with client.stream("POST", url, headers=headers, json={
                    "model": self.model, "messages": messages, "stream": False,
                    "response_format": {"type": "json_object"},
                }) as response:
                    response.raise_for_status()
                    raw = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(raw)+len(chunk) > 65536:
                            raise ValueError("Oversized completion")
                        raw.extend(chunk)
            payload = json.loads(raw)
            usage = payload.get("usage") or {}
            total = usage.get("total_tokens")
            if type(total) is int and 0 <= total < 2**53:
                tokens = total
            choice = json.loads(payload["choices"][0]["message"]["content"])
            index = choice["index"]
            if (set(choice) != {"index"} or type(index) is not int
                    or not 0 <= index < len(facts)):
                raise ValueError("Invalid selection")
            return dict(selected=index, method="local", tokens=tokens)
        except (TimeoutError, httpx.HTTPError, ValueError, TypeError, AttributeError,
                IndexError, KeyError, RecursionError):
            return dict(selected=0, method="fallback", tokens=tokens)
