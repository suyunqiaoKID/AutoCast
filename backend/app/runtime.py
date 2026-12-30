import asyncio
import json
import time
from collections import deque

from .commentary import narrate
from .director import Director
from .deepseek import Booth
from .gsi import Observer
from .simulator import Simulator
from .review import LocalAnalyst, MatchReport
from .storage import Journal


class Runtime:
    def __init__(self, mode, path, delay, interval, provider=None):
        self.booth = Booth(provider) if provider else None
        self.mode, self.delay, self.interval = mode, delay, interval
        self.source = Simulator() if mode == "mock" else Observer()
        self.analyst = LocalAnalyst.configured() if mode == "mock" else None
        self.journal = Journal(path)
        self.director = Director()
        self.pending = deque(maxlen=8192)
        self.listeners = set()
        self.latest = None
        self.paused = False
        self.received = None
        self.next_tick = 0
        self.report = MatchReport()
        self.summary = None
        self.analysis = None
        self.review_announced = False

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

    def publish(self, now, raw, *, timer=False):
        s = self.state
        if not timer and self.mode == "mock":
            if not self.booth and self.report.rounds:
                for event in s.events:
                    if event["kind"] == "start":
                        event["previous"] = self.report.rounds[-1]
            self.report.observe(s)
            if self.summary is None and s.phase == "gameover":
                self.summary = self.report.result(s)
                if self.summary and self.analyst:
                    self.summary["method"] = "pending"
        air = 0
        if self.booth and not timer:
            blocked = self.mode == "live" and (
                self.source.complete_at is None or now - self.source.complete_at >= 12)
            air = self.booth.observe(s, self.report, now, self.paused or blocked)
        narrate(s, now)
        if not timer:
            self.decision = self.director.decide(s, now)
        frame = dict(**s.view(), director=self.decision, paused=self.paused, delay=self.delay)
        if self.mode == "live":
            full = self.source.complete_at
            frame["observer"] = {"complete": full is not None and now - full < 12}
        if self.booth:
            frame["deepseek"] = self.booth.view()
        if self.summary:
            frame["summary"] = self.summary
        self.journal.save(frame, raw)
        # Serialize now: mutable scores must not leak into earlier delayed frames.
        self.pending.append((now+self.delay, json.dumps(frame, ensure_ascii=False)))
        self.release(now)
        return air

    def tick_booth(self, now):
        if not self.booth:
            return
        s = self.state
        changed, line = self.booth.poll(s, now)
        if changed:
            s.seq += 1
            s.events.clear()
            if line:
                s.emit("dialogue", **line)
            self.publish(now, {"timer": "dialogue"}, timer=True)

    def ingest(self, packet, raw, now):
        muted = self.state.commentary.muted
        if not self.source.ingest(packet, now):
            return False
        self.received = now
        self.state.commentary.muted = muted
        self.publish(now, raw)
        return True

    def control(self, action, value, now):
        s = self.state
        if action == "style":
            self.director.style = value
        elif action == "auto":
            self.director.manual = None
        elif action in ("silence", "unsilence"):
            s.commentary.muted = action == "silence"
            if s.commentary.muted:
                s.commentary.silence()
                if self.summary:
                    self.review_announced = True
        elif self.mode != "mock":
            raise ValueError("Live mode is advisory only")
        elif action == "say":
            if self.paused or s.commentary.muted or s.commentary.closed or s.round == 0:
                raise ValueError("Commentary unavailable")
        elif action == "focus":
            if value not in s.players or not s.players[value].alive:
                raise ValueError("Target unavailable")
            self.director.manual = value
        elif action == "restart":
            self.cancel_analysis()
            self.report = MatchReport()
            self.summary = None
            self.review_announced = False
            self.source, self.director = Simulator(), Director()
            self.state.commentary.muted = s.commentary.muted
            self.paused = False
            self.pending.clear()
            self.next_tick = now + self.interval
        elif action == "pause":
            self.paused = True
            s.commentary.silence()
        elif action == "resume":
            self.paused = False
        self.state.seq += 1
        self.state.events.clear()
        if action == "say":
            self.state.emit("manual", **value)
        self.publish(now, {"action": action, "value": value})

    def tick_commentary(self, now):
        # Publish expirations even after gameover or between GSI heartbeats.
        if now >= self.state.commentary.due:
            self.state.seq += 1
            self.state.events.clear()
            self.publish(now, {"timer": "commentary"}, timer=True)

    def cancel_analysis(self):
        if self.analysis:
            self.analysis.cancel()
            self.analysis = None

    def tick_review(self, now):
        if not self.summary:
            return
        s = self.state
        if s.commentary.muted or self.paused:
            self.review_announced = True
        if self.summary["method"] == "pending":
            if self.analysis is None:
                self.analysis = asyncio.create_task(self.analyst.choose(self.summary["facts"]))
                return
            if not self.analysis.done():
                return
            try:
                self.summary.update(self.analysis.result())
            except Exception:
                # Provider failures must not stop the match or log provider payloads.
                self.summary.update(method="fallback", selected=0, tokens=None)
            self.analysis = None
        elif self.review_announced:
            return
        s.seq += 1
        s.events.clear()
        if not self.review_announced:
            s.emit("review", text=self.summary["facts"][self.summary["selected"]])
        self.review_announced = True
        self.publish(now, {"timer": "review"}, timer=True)

    async def run(self):
        while True:
            now = time.monotonic()
            if self.mode == "mock" and not self.paused and now >= self.next_tick:
                air = 0
                if self.source.advance(now):
                    air = self.publish(now, {"tick": self.source.tick, "events": self.state.events})
                self.next_tick = now + max(self.interval, air)
            self.tick_booth(now)
            self.tick_review(now)
            self.tick_commentary(now)
            self.release(now)
            await asyncio.sleep(.025)
