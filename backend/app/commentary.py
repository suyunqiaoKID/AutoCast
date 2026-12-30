"""One per-match, event-driven commentary lane on the source's monotonic clock."""
from collections import deque
from dataclasses import dataclass
from math import inf
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .state import MatchState


def describe(event, state):
    """Short calls that still work if no language service is reachable."""
    kind = event["kind"]
    turn = state.round
    if kind == "live_call":
        return "A", event["text"]
    if kind == "live_result":
        return "A", ("这分让防守方守住了！" if event["side"] == "CT" else "进攻方把这分拿到了！")
    if kind == "kill":
        name, victim, count = event["killer"], event["victim"], event["count"]
        if event.get("opening"):
            return "A", (
                f"先看 {name}！{victim} 已经没了！",
                f"{name} 先把 {victim} 摘了！",
                f"首杀有了！{victim} 倒在 {name} 手上。",
                f"{victim} 先走，{name} 开张了！",
            )[turn % 4]
        if count >= 2:
            calls = {
                2: (f"{victim} 也倒了，{name} 双杀！", f"又是 {name}！收掉 {victim}，双杀！"),
                3: (f"{victim} 也没拦住！{name} 三杀！", f"还在杀！{name} 收掉 {victim}，三杀！"),
                4: (f"{victim} 一倒，{name} 都四杀了！", f"{name}！{victim} 是第四个！"),
                5: (f"最后是 {victim}！{name}，ACE！", f"{victim} 也没了！{name} 一个人包圆，ACE！"),
            }
            if count in calls:
                return "A", calls[count][turn % 2]
        alive = {side: sum(p.alive and p.side == side for p in state.players.values())
                 for side in ("CT", "T")}
        if alive["CT"] == alive["T"] == 1:
            return "A", f"{name} 带走 {victim}，真成单挑了！"
        if min(alive.values()) == 1 and max(alive.values()) >= 2:
            solo = next(p for p in state.players.values() if p.alive and alive[p.side] == 1)
            if name == solo.name:
                return "A", f"{name} 先过 {victim} 这关，还得再打！"
            return "A", f"{victim} 倒了！现在全指着 {solo.name} 了。"
        return "A", (f"{name} 把 {victim} 收了。", f"{victim} 没了，{name} 拿到这个人头。")[turn % 2]
    if kind == "win":
        side = event["side"]
        opponent = "T" if side == "CT" else "CT"
        a, b = state.teams[side]["score"], state.teams[opponent]["score"]
        name = event["team"]
        prefix = "拆包成功，" if state.bomb == "defused" else ""
        if None in (a, b):
            return "A", f"{prefix}{name} 拿下这分。"
        if a == b:
            return "A", f"{prefix}{name} 把比分追平了！"
        if a == b+1:
            return "A", f"{prefix}{name} 领先一分！"
        if a == 12 and state.mode == "mock":
            return "A", f"{prefix}{name}，赛点到了！"
        if a < b:
            return "A", f"{prefix}{name} 追回一分，还差 {b-a} 分。"
        return "A", f"{prefix}{a} 比 {b}，{name} 还在往前走。"
    if kind == "finish":
        return "A", f'比赛结束，恭喜 {event["team"]} 获胜！'
    if kind == "review":
        return "B", event["text"]
    if kind in ("manual", "dialogue"):
        return event["speaker"], event["text"]
    if kind == "start":
        if turn == 1:
            return "B", "来，先看这第一分，谁来开这个头？"
        if turn == 13 and state.mode == "mock":
            return "B", "换边了。刚才守的，这下得自己打进去了。"
        previous = event.get("previous")
        if previous:
            best = previous["best"]
            if best and best["count"] == 5:
                return "B", f'{best["player"]} 上把那个五杀，导播可真省事。'
            if previous["opening"] and previous["opening"] != previous["winner"]:
                return "B", ("上把先拿的首杀，回头一看，分怎么没了？",
                             "先收人头，最后把分送回去了，这账可不对啊。",
                             "上把谁先掉人谁赢，差点给我看反了。")[(turn // 3) % 3]
            if best and best["count"] >= 3 and best["team"] != previous["winner"]:
                return "B", f'{best["player"]} 上把杀了 {best["count"]} 个，还是差这口气。'
        a, b = state.teams["CT"]["score"], state.teams["T"]["score"]
        if None not in (a, b):
            if a == b:
                return "B", "又回到同一起跑线了，这一分谁都想要。"
            if max(a, b) == 12 and state.mode == "mock":
                return "B", "这一分再丢，可就没下一把了。"
            if abs(a-b) == 1:
                return "B", "就差一分，追平还是拉开？"
        balances = [[p.money for p in state.players.values() if p.side == side]
                    for side in ("CT", "T")]
        if all(len(team) == 5 and None not in team for team in balances):
            gap = sum(balances[0]) - sum(balances[1])
            if abs(gap) >= 4000:
                return "B", f'{"防守" if gap > 0 else "进攻"}方手里的余钱多，下一把可能好起一点。'
        return "B", ("看看这把谁先动手。", "这回谁能先打开局面？", "先别急着下结论，看第一波。")[turn % 3]
    if kind == "plant":
        return "A", ("包下了！这回得赶紧拆。", "包一放，压力给到防守方！",
                     "包下了，时间可不等人。")[turn % 3]
    return {
        "defuse": ("A", "拆掉了！这分守住了！"),
        "half": ("B", "上半场到这儿，接下来看换边。"),
    }.get(kind)


# Priority, maximum queue wait and minimum hold before an equal/lower call.
RULES = {
    "start": (10, 3, 3),
    "manual": (20, 5, 3),
    "dialogue": (18, 2, 2.3),
    "live_call": (50, 1.2, 1.7),
    "live_result": (90, 2, 2.2),
    "kill": (40, 2.6, 1.8),
    "plant": (78, 2, 1),
    "defuse": (85, 2, 1.6),
    "win": (90, 3, 3),
    "half": (95, 3, 3),
    "finish": (100, 3, 4),
    "review": (15, 8, 4),
}
TERMINAL = {"live_result", "win", "half", "finish", "defuse"}


@dataclass(frozen=True)
class Task:
    id: str
    kind: str
    speaker: str
    text: str
    priority: int
    deadline: float
    hold: float

    def public(self):
        return dict(id=self.id, kind=self.kind, speaker=self.speaker,
                    text=self.text, priority=self.priority)


class CommentaryScheduler:
    """Bounded, stable priority queue. A higher priority can interrupt immediately."""
    capacity = 12

    def __init__(self):
        self.muted = False
        self.dropped = self.interruptions = 0
        self.reset_round()

    def reset_round(self):
        self.active = None
        self.until = self.ready = -inf
        self.pending: list[Task] = []
        self.seen: set[str] = set()
        self.history = deque(maxlen=8)
        self.terminal_priority = 0

    @property
    def closed(self):
        return self.terminal_priority > 0

    def _drop_strength(self):
        before = len(self.pending)
        self.pending = [t for t in self.pending if t.kind != "live_call"]
        self.dropped += before - len(self.pending)

    def expire_strength(self):
        """A side is out or the round ended, even if no winner is known yet."""
        self._drop_strength()
        if self.active and self.active.kind == "live_call":
            self.active = None
            self.ready = self.until = -inf

    def stop_dialogue(self):
        if self.active and self.active.kind == "dialogue":
            self.active = None
            self.ready = self.until = -inf

    def silence(self):
        self.active = None
        self.pending.clear()
        self.ready = self.until = -inf

    @property
    def due(self):
        return min(self.until if self.active else inf,
                   self.ready if self.pending else inf,
                   min((t.deadline for t in self.pending), default=inf))

    def view(self):
        return dict(muted=self.muted, queued=len(self.pending), history=list(self.history),
                    dropped=self.dropped, interruptions=self.interruptions)

    def _submit(self, event, state, now):
        kind = event["kind"]
        if event["round"] != state.round or kind not in RULES or event["id"] in self.seen:
            return
        self.seen.add(event["id"])
        if self.muted or (self.closed and kind not in TERMINAL and kind not in ("review", "dialogue")):
            return
        priority, wait, hold = RULES[kind]
        if kind in TERMINAL and priority <= self.terminal_priority:
            self.dropped += 1
            return
        if kind == "live_call":
            self._drop_strength()
            priority = {"clutch": 70, "duel": 74}.get(event["reason"], priority)
        if kind == "kill":
            # Let the feed carry routine trades while both teams still have numbers.
            if event.get("opening") is False and event["count"] == 1 and all(
                    sum(p.alive and p.side == side for p in state.players.values()) >= 3
                    for side in ("CT", "T")):
                return
            if event.get("opening"):
                priority = 55
            elif event["count"] >= 2:
                priority = 60 + min(event["count"], 5)*4
        speaker, text = describe(event, state)
        self.pending.append(Task(event["id"], kind, speaker, text, priority, now+wait, hold))

    def advance(self, state: "MatchState", now: float):
        if self.active and now >= self.until:
            self.active = None
        for event in state.events:
            self._submit(event, state, now)

        before = len(self.pending)
        self.pending = [t for t in self.pending if t.deadline > now]
        # Stable order for ties, preferring the other speaker at equal priority.
        last = self.history[0]["speaker"] if self.history else None
        self.pending.sort(key=lambda t: (-t.priority, t.speaker == last))
        del self.pending[self.capacity:]
        self.dropped += before-len(self.pending)
        if not self.pending:
            return
        best = self.pending[0]
        urgent = self.active and best.priority > self.active.priority
        if not urgent and now < self.ready:
            return
        self.pending.pop(0)
        if urgent and now < self.ready:
            self.interruptions += 1
        if best.kind in TERMINAL:
            self.terminal_priority = best.priority
            self.dropped += len(self.pending)
            self.pending.clear()
        elif best.kind in ("kill", "plant", "live_call"):
            # Do not replay an earlier duel or analysis after a more important call.
            keep = [t for t in self.pending if t.kind not in ("start", "live_call")
                    and not (t.kind == "kill" and t.priority < best.priority)]
            self.dropped += len(self.pending) - len(keep)
            self.pending = keep
        self.active = best
        self.ready = now + best.hold
        self.until = now + min(7, max(best.hold, 2.5, len(best.text)/5))
        self.history.appendleft(best.public())


def narrate(state: "MatchState", now: float):
    state.commentary.advance(state, now)
