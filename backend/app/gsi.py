"""Observer snapshots only. Never infer a killer from aggregate statistics."""
import hashlib
from collections import deque
from math import ceil
from typing import Annotated

from pydantic import BaseModel, Field, field_validator

from .state import MatchState, Player

Count = Annotated[int, Field(ge=0, le=1000000)]
Percent = Annotated[int, Field(ge=0, le=100)]
Name = Annotated[str, Field(max_length=128)]


class Team(BaseModel):
    score: Count | None = None
    name: Name | None = None


class Map(BaseModel):
    name: Name | None = None
    phase: Name | None = None
    round: Count | None = None
    team_ct: Team | None = None
    team_t: Team | None = None


class Stats(BaseModel):
    kills: Count | None = None
    deaths: Count | None = None
    assists: Count | None = None


class Vitals(BaseModel):
    health: Percent | None = None
    armor: Percent | None = None
    money: Count | None = None
    round_kills: Count | None = None


class Weapon(BaseModel):
    name: Name
    state: Name | None = None


class Entry(BaseModel):
    team: Name | None = None
    name: Name | None = None
    state: Vitals | None = None
    match_stats: Stats | None = None
    weapons: dict[str, Weapon] | None = None
    position: tuple[float, float, float] | None = None
    forward: tuple[float, float, float] | None = None

    @field_validator("position", "forward", mode="before")
    @classmethod
    def vector(cls, v):
        if v is None:
            return
        if isinstance(v, str):
            v = v.split(",")
        if not isinstance(v, (list, tuple)) or len(v) != 3:
            raise ValueError("invalid vector")
        if not all(isinstance(x, (float, int, str)) and abs(float(x)) < 1e7 for x in v):
            raise ValueError("invalid component")
        return v


class Provider(BaseModel):
    timestamp: Annotated[int, Field(ge=0, le=2**53)]


class Focus(BaseModel):
    steamid: Name | None = None


class Round(BaseModel):
    phase: Name | None = None
    bomb: Name | None = None


class Bomb(BaseModel):
    state: Name | None = None
    player: Name | None = None


class Timer(BaseModel):
    phase: Name | None = None
    phase_ends_in: float | None = Field(None, ge=-100, le=86400, allow_inf_nan=False)


class Snapshot(BaseModel):
    provider: Provider
    map: Map | None = None
    round: Round | None = None
    player: Focus | None = None
    bomb: Bomb | None = None
    phase_countdowns: Timer | None = None
    allplayers: dict[Name, Entry] | None = Field(None, max_length=128)


class Observer:
    def __init__(self):
        self.state = MatchState("live")
        self.recent = deque(maxlen=256)
        self.timestamp = -1

    def ingest(self, packet: Snapshot, now: float):
        stamp = packet.provider.timestamp
        digest = hashlib.sha256(packet.model_dump_json().encode()).digest()
        if stamp < self.timestamp or digest in self.recent:
            return False
        self.timestamp = stamp
        self.recent.append(digest)
        m = packet.map or Map()
        s = self.state
        if (s.map and m.name and m.name != s.map) or (
                s.phase == "gameover" and m.phase in ("warmup", "live")) or (
                m.phase == "warmup" and s.phase not in ("waiting", "warmup")):
            self.state = s = MatchState("live")
        s.events.clear()
        s.seq += 1
        s.map = m.name or s.map
        r = packet.round or Round()
        timer = packet.phase_countdowns or Timer()
        if m.round is not None:
            number = m.round + (0 if m.phase == "gameover" else 1)
            if number != s.round:
                s.next_round(number)
        phase = timer.phase or r.phase or m.phase
        if m.phase in ("warmup", "intermission", "gameover"):
            phase = m.phase
        if phase and phase != s.phase:
            s.seconds = None
            s.phase = phase
        if timer.phase_ends_in is not None:
            s.seconds = max(0, ceil(timer.phase_ends_in))
        for side, team in (("CT", m.team_ct), ("T", m.team_t)):
            if team:
                s.teams[side].update(team.model_dump(exclude_none=True))
        if packet.player:
            s.observed = packet.player.steamid
        bomb = packet.bomb or Bomb()
        status = bomb.state or r.bomb
        if status:
            if status != s.bomb and s.bomb:
                if status in ("planted", "defused"):
                    s.emit("plant" if status == "planted" else "defuse")
            s.bomb = status
            s.carrier = bomb.player if status == "carried" else None
        for pid, entry in (packet.allplayers or {}).items():
            old = s.players.get(pid)
            side = entry.team or (old.side if old else None)
            if side not in ("CT", "T"):
                if entry.team:
                    s.players.pop(pid, None)
                continue
            p = s.players.setdefault(pid, Player(pid, "—", side))
            p.side = side
            p.name = entry.name or p.name
            p.forward = entry.forward or p.forward
            p.position = entry.position or p.position
            if entry.state:
                if (entry.state.health is not None and p.hp is not None
                        and entry.state.health < p.hp):
                    p.combat_at = now
                for key, value in entry.state.model_dump(exclude_none=True).items():
                    setattr(p, "hp" if key == "health" else key, value)
            if entry.match_stats:
                for key, value in entry.match_stats.model_dump(exclude_none=True).items():
                    setattr(p, key, value)
            if entry.weapons is not None:
                p.weapon = next((w.name.removeprefix("weapon_") for w in entry.weapons.values()
                                 if w.state == "active"), None)
        return True
