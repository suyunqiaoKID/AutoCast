"""One per-match, event-driven commentary lane on the source's monotonic clock."""
from collections import deque
from dataclasses import dataclass
from math import inf
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .state import MatchState


def describe(event, state):
    kind = event["kind"]
    if kind == "kill":
        label = {2: "双杀", 3: "三杀", 4: "四杀", 5: "ACE"}.get(event["count"])
        text = f'{event["killer"]} 击杀 {event["victim"]}'
        if event.get("opening"):
            return "A", text + "，拿到首杀！"
        return "A", text + (f"，{label}！" if label else "！")
    if kind == "win":
        side = event["side"]
        enemy = "T" if side == "CT" else "CT"
        a, b = state.teams[side]["score"], state.teams[enemy]["score"]
        score = "" if None in (a, b) else f"比分 {a} 比 {b}。"
        prefix = "拆包成功，" if state.bomb == "defused" else ""
        return "B", f'{prefix}{event["team"]} 拿下这分。{score}'
    if kind == "finish":
        return "A", f'比赛结束，恭喜 {event["team"]} 获胜！'
    if kind == "review":
        return "B", event["text"]
    if kind == "manual":
        return event["speaker"], event["text"]
    if kind == "start":
        # Compare remaining cash, not loadout strength or predicted strategy.
        line = f"第 {state.round} 回合。"
        balances = [[p.money for p in state.players.values() if p.side == side]
                    for side in ("CT", "T")]
        if all(len(team) == 5 and None not in team for team in balances):
            gap = sum(balances[0]) - sum(balances[1])
            if gap:
                line += f'{"防守" if gap > 0 else "进攻"}方现金多 {abs(gap)}。'
        return "B", line
    return {
        "plant": ("A", "C4 已安装！"),
        "defuse": ("A", "C4 已拆除！"),
        "half": ("B", "上半场结束，双方即将交换阵营。"),
    }.get(kind)


# Priority, maximum queue wait and minimum hold before an equal/lower call.
RULES = {
    "start": (10, 3, 3),
    "manual": (20, 5, 3),
    "kill": (40, 2.6, 1.8),
    "plant": (78, 2, 1),
    "defuse": (85, 2, 1.6),
    "win": (90, 3, 3),
    "half": (95, 3, 3),
    "finish": (100, 3, 4),
    "review": (15, 8, 4),
}
TERMINAL = {"win", "half", "finish", "defuse"}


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
        self.closed = False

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
        if self.muted or (self.closed and kind not in TERMINAL and kind != "review"):
            return
        priority, wait, hold = RULES[kind]
        if kind == "kill":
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
            self.closed = True
            self.dropped += len(self.pending)
            self.pending.clear()
        elif best.kind in ("kill", "plant"):
            # Do not replay an earlier duel or analysis after a more important call.
            keep = [t for t in self.pending if t.kind != "start"
                    and not (t.kind == "kill" and t.priority < best.priority)]
            self.dropped += len(self.pending) - len(keep)
            self.pending = keep
        self.active = best
        self.ready = now + best.hold
        self.until = now + min(7, max(best.hold, 2.5, len(best.text)/5))
        self.history.appendleft(best.public())


def narrate(state: "MatchState", now: float):
    state.commentary.advance(state, now)
