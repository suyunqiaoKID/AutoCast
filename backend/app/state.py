from dataclasses import asdict, dataclass, field
from uuid import uuid4

from .commentary import CommentaryScheduler


@dataclass
class Player:
    id: str
    name: str
    side: str
    hp: int | None = None
    armor: int | None = None
    money: int | None = None
    weapon: str | None = None
    kills: int | None = None
    deaths: int | None = None
    assists: int | None = None
    round_kills: int | None = None
    position: tuple[float, ...] | None = None
    forward: tuple[float, ...] | None = None
    combat_at: float = -100

    @property
    def alive(self):
        return self.hp is not None and self.hp > 0

    def view(self):
        return {k: v for k, v in asdict(self).items()
                if k not in {"position", "forward", "combat_at"}}


@dataclass
class MatchState:
    mode: str
    match: str = field(default_factory=lambda: uuid4().hex)
    seq: int = 0
    map: str = ""
    phase: str = "waiting"
    round: int = 0
    seconds: int | None = None
    bomb: str = ""
    carrier: str | None = None
    observed: str | None = None
    teams: dict = field(default_factory=lambda: {
        side: {"name": side, "score": None} for side in ("CT", "T")})
    players: dict[str, Player] = field(default_factory=dict)
    feed: list = field(default_factory=list)
    commentary: CommentaryScheduler = field(default_factory=CommentaryScheduler)
    events: list = field(default_factory=list)

    @property
    def captions(self):
        current = self.commentary.active
        return [current.public()] if current else []

    def emit(self, kind, **data):
        event = dict(kind=kind, id=f"{self.match}:{self.seq}:{len(self.events)}",
                     round=self.round, **data)
        self.events.append(event)
        if kind == "kill":
            self.feed = [event, *self.feed[:4]]

    def next_round(self, number):
        self.round = number
        self.feed.clear()
        self.commentary.reset_round()
        self.bomb, self.carrier, self.seconds = "", None, None
        for p in self.players.values():
            p.combat_at = -100
            p.round_kills = None

    def view(self):
        return dict(mode=self.mode, match=self.match, seq=self.seq, map=self.map,
                    phase=self.phase, round=self.round, seconds=self.seconds,
                    bomb=self.bomb, teams=self.teams, observed=self.observed,
                    players=[p.view() for p in self.players.values()],
                    feed=self.feed, captions=self.captions, events=self.events,
                    commentary=self.commentary.view())
