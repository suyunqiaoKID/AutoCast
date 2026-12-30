import asyncio
import json
import time
from collections import deque

from .commentary import narrate
from .director import Director
from .gsi import Observer
from .simulator import Simulator
from .storage import Journal


class Runtime:
    def __init__(self, mode, path, delay, interval):
        self.mode, self.delay, self.interval = mode, delay, interval
        self.source = Simulator() if mode == "mock" else Observer()
        self.journal = Journal(path)
        self.director = Director()
        self.pending = deque(maxlen=8192)
        self.listeners = set()
        self.latest = None
        self.paused = False
        self.received = None
        self.next_tick = 0

    @property
    def state(self):
        return self.source.state

    def release(self, now):
        while self.pending and self.pending[0][0] <= now:
            _, self.latest = self.pending.popleft()
            for queue in self.listeners:
                if queue.full():
                    queue.get_nowait()
                queue.put_nowait(self.latest)

    def publish(self, now, raw):
        s = self.state
        narrate(s, now)
        decision = self.director.decide(s, now)
        frame = dict(**s.view(), director=decision, paused=self.paused, delay=self.delay)
        self.journal.save(frame, raw)
        # Serialize now: mutable scores must not leak into earlier delayed frames.
        self.pending.append((now+self.delay, json.dumps(frame, ensure_ascii=False)))
        self.release(now)

    def ingest(self, packet, raw, now):
        self.received = now
        if not self.source.ingest(packet, now):
            return False
        self.publish(now, raw)
        return True

    def control(self, action, value, now):
        s = self.state
        if action == "style":
            self.director.style = value
        elif action == "auto":
            self.director.manual = None
        elif self.mode != "mock":
            raise ValueError("Live mode is advisory only")
        elif action == "focus":
            if value not in s.players or not s.players[value].alive:
                raise ValueError("Target unavailable")
            self.director.manual = value
        elif action == "restart":
            self.source, self.director = Simulator(), Director()
            self.paused = False
            self.pending.clear()
            self.next_tick = now + self.interval
        elif action == "pause":
            self.paused = True
        elif action == "resume":
            self.paused = False
        self.state.seq += 1
        self.state.events.clear()
        self.publish(now, {"action": action, "value": value})

    async def run(self):
        while True:
            now = time.monotonic()
            if self.mode == "mock" and not self.paused and now >= self.next_tick:
                if self.source.advance(now):
                    self.publish(now, {"tick": self.source.tick, "events": self.state.events})
                self.next_tick = now + self.interval
            self.release(now)
            await asyncio.sleep(.025)
