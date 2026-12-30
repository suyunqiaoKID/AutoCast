from math import dist, hypot
from typing import Literal

from .state import MatchState, Player

Style = Literal["balanced", "aggressive", "tactical", "cinematic"]
# Encounter weight, objective weight, minimum hold, switching margin
STYLES = {
    "balanced": (1, 1, 2.5, 10),
    "aggressive": (1.5, .7, 1.2, 5),
    "tactical": (.7, 1.7, 3, 12),
    "cinematic": (1, 1, 5, 22),
}


def proximity(p: Player, enemy: Player):
    if not p.position or not enemy.position:
        return 0
    d = dist(p.position, enemy.position)
    facing = 0
    if p.forward and d and hypot(*p.forward):
        facing = max(0, sum((b-a)*f for a, b, f in
                            zip(p.position, enemy.position, p.forward)) / (d*hypot(*p.forward)))
    return max(0, 1-d/1800) * (30 + 30*facing)


class MockCamera:
    def __init__(self):
        self.target = None
        self.since = -100

    def spectate_player(self, target, now):
        if target != self.target:
            self.target, self.since = target, now


class Director:
    def __init__(self):
        self.camera = MockCamera()
        self.style: Style = "balanced"
        self.manual = None
        self.last_round = None

    def decide(self, state: MatchState, now: float):
        encounter, tactical, hold, margin = STYLES[self.style]
        alive = [p for p in state.players.values() if p.alive]
        scores = {}
        for p in alive:
            opponents = [q for q in alive if p.side != q.side]
            near = max((proximity(p, q) for q in opponents), default=0)
            factors = {
                "近距离接敌可能": round(near*encounter),
                "近期交火": round(28*max(0, 1-(now-p.combat_at)/4)),
                "本回合击杀": min(3, p.round_kills or 0)*6,
                "携带 C4": round(14*tactical) if p.id == state.carrier else 0,
                "残局独守": round(30*tactical) if opponents and len(alive)-len(opponents) == 1 else 0,
                "拆包压力": round(12*tactical) if state.bomb == "planted" and p.side == "CT" else 0,
            }
            scores[p.id] = dict(score=sum(factors.values()),
                                reasons=[k for k, v in factors.items() if v] or ["存活候选"])
        best = max(scores, key=lambda k: scores[k]["score"], default=None)
        if self.manual not in scores:
            self.manual = None
        current = self.camera.target
        elapsed = now - self.camera.since
        target, reason = best, "当前最高分" if best else "无存活候选"
        if self.manual:
            target, reason = self.manual, "手动接管"
        elif current in scores and self.last_round == state.round:
            lead = scores[best]["score"] - scores[current]["score"]
            if best == current or elapsed < hold or lead < margin:
                target = current
                reason = "保持最高分镜头" if current == best else "最短停留或分差不足"
        elif current and current not in scores:
            reason = "原目标不可用，立即切换"
        self.camera.spectate_player(target, now)
        self.last_round = state.round
        if state.mode == "live":
            reason = "仅建议 · " + reason
        return dict(scores=scores, best=best, target=target, reason=reason, style=self.style,
                    manual=self.manual, current=target if state.mode == "mock" else state.observed)
