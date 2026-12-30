"""Opt-in, short Chinese exchanges grounded in one broadcast beat."""
import asyncio
import json
import os
import re
from collections import deque
from dataclasses import dataclass, field
from time import perf_counter

import httpx

from .state import MatchState

ENDPOINT = "https://api.deepseek.com/chat/completions"

# No player-controlled strings are included in either message. Curly-brace
# references are expanded only on the trusted backend, after validation.
SYSTEM = """你在给本地 CS 比赛写中文双人解说。参考玩机器和马西西搭档解说时的反应速度、临场幽默与熟人接话。
用原创台词，不自称本人，不照搬真实语录。听感像两个一起打过很多年比赛的朋友看同一块屏幕。
A 是主喊，眼快，爱反问，偶尔把自己刚才的判断拿来开玩笑。真到关键枪，短句停顿，别一直喊。
B 是搭档，先接 A 的话，再慢半拍点破一个具体矛盾。可以逗 A，不损选手。两个人说话要互相有影响。
有主喊时接他的话，准备阶段或残局可以自己起头。看 facts，只挑一个反差。
首杀后别急着定胜负。下包看哪一方被时间逼着动。回合结束回扣先手、个人发挥和最终得分之间的关系。别再报一遍比分和击杀。说人话，允许留白。
比如，仅当拿到首杀却输掉回合，B 可以说“这首杀，怎么还得倒贴啊？”，A 接“人头他收了，分让人拿走了。”
如果包已经下了，B 可以说“你能等，他得拆，谁先急？” 不照搬例句，别每次都提问，避免重复 recent。
不是每句都要抖包袱。不要主持腔、教科书、贬损、口号、固定口头禅或自报身份。
只能用所给事实。没有画面，不能编枪法、走位、地点、武器、道具、血量、经济、历史、战术意图或人名。
未发生的事只能说可能性。只有 facts 明确说包已下才谈拆包。不要预测结果。不要写具体数字、击杀数或比分。
facts 中的花括号是可原样引用的事实短语，不得自己造。每句四到十八个汉字，适合直接念，不写括号动作。
仅输出 json。按 turns 给出相应字段，B 先开口。单句示例 {"B":"这下着急的该换人了。"}
双句示例 {"B":"你刚才是不是想提前给分？","A":"还好我没敢点头。"}。缺少依据可以返回 {}。"""


@dataclass(frozen=True)
class Settings:
    key: str = field(repr=False)
    model: str = "deepseek-flash"
    limit: int = 64

    @classmethod
    def configured(cls):
        if os.getenv("AUTOCAST_DEEPSEEK") != "1":
            return None
        key = os.getenv("DEEPSEEK_API_KEY", "").strip()
        if not key or not key.isascii() or not key.isprintable() or " " in key:
            raise ValueError("Set DEEPSEEK_API_KEY or disable AUTOCAST_DEEPSEEK")
        model = os.getenv("AUTOCAST_DEEPSEEK_MODEL", "deepseek-flash")
        if model not in ("deepseek-flash", "deepseek-v4-pro"):
            raise ValueError("Unsupported DeepSeek model")
        limit = int(os.getenv("AUTOCAST_DEEPSEEK_LIMIT", "64"))
        if not 1 <= limit <= 250:
            raise ValueError("AUTOCAST_DEEPSEEK_LIMIT must be 1..250")
        return cls(key, model, limit)


@dataclass(frozen=True)
class Beat:
    kind: str
    facts: dict
    slots: dict = field(default_factory=dict)
    turns: tuple = ("B",)


def strength(state):
    sides = [[p for p in state.players.values() if p.side == side] for side in ("CT", "T")]
    if not all(len(team) == 5 and all(p.hp is not None for p in team) for team in sides):
        return None
    return tuple(sum(p.alive for p in team) for team in sides)


def situation(s: MatchState, report):
    """Build facts exclusively from normalized fields. Never pass GSI text to the model."""
    kinds = {e["kind"] for e in s.events}
    if s.mode == "live":
        for event in s.events:
            if event["kind"] == "live_result" and s.phase == "over":
                return Beat("result", {"阶段": "回合结束", "胜方": event["side"], "主喊已报": "胜负"})
            if event["kind"] == "live_call":
                label = {"join": "观战接入", "duel": "单挑", "clutch": "残局",
                         "advantage": "人数优势", "level": "人数回到均势"}[event["reason"]]
                return Beat(event["reason"], {"阶段": label, "主喊已报": "双方存活人数",
                            "防守存活": event["ct"], "进攻存活": event["t"],
                            "包已下": s.bomb in ("planted", "defusing")})
    if "win" in kinds and report.rounds:
        r = report.rounds[-1]
        # Only the mock simulator has authoritative kill / round winner events here.
        if s.mode != "mock" or s.teams[r["side"]]["score"] == 13 or s.round == 12:
            return None
        score = s.teams[r["side"]]["score"]
        other = s.teams["CT" if r["side"] == "T" else "T"]["score"]
        facts = {"主喊已报": "回合结束，已报胜方", "胜方": r["side"],
                 "胜方当前得分": score, "对方当前得分": other,
                 "首杀方最后": "获胜" if r["opening"] == r["winner"] else "输掉回合",
                 "拆包成功": s.bomb == "defused"}
        slots = {}
        best = r["best"]
        if best and best["count"] >= 2:
            facts["{主角}"] = {"本轮击杀数": best["count"],
                              "所在队获胜": best["team"] == r["winner"]}
            slots["{主角}"] = best["player"]
        return Beat("wrap", facts, slots, ("B", "A"))
    if s.phase in ("gameover", "over", "warmup", "intermission", "paused"):
        return None
    if "plant" in kinds and s.bomb == "planted":
        return Beat("plant", {"主喊已报": "包已下，进攻方可以拖时间，防守方需要拆包"})
    first = next((e for e in s.events if e["kind"] == "kill" and e.get("opening")), None)
    if first and s.mode == "mock":
        return Beat("opening", {"主喊已报": "首杀", "首杀方": first["side"],
                               "{主角}": "拿到首杀的人"}, {"{主角}": first["killer"]})
    if s.mode == "live" and s.phase == "freezetime" and s.round > 0:
        ct, t = s.teams["CT"]["score"], s.teams["T"]["score"]
        if ct is not None and t is not None and ct+t:
            return Beat("freeze", {"阶段": "回合准备", "防守方比分": ct, "进攻方比分": t},
                        turns=("B", "A"))
    return None


def parse_lines(content, beat):
    result = json.loads(content)
    if not isinstance(result, dict) or set(result) != set(beat.turns):
        raise ValueError("Wrong dialogue shape")
    lines = []
    for speaker in beat.turns:
        text = result[speaker]
        if not isinstance(text, str) or not 4 <= len(text) <= 24:
            raise ValueError("Invalid length")
        plain = text
        for slot in beat.slots:
            plain = plain.replace(slot, "")
        # Keep externally supplied markup, numbers, identities and common unobserved
        # claims out. Linguistic checks are a guardrail, not a proof of truth.
        if not re.fullmatch(r"[一-鿿，。！？、…：—～]+", plain):
            raise ValueError("Unexpected token")
        if re.search(r"爆头|穿烟|穿墙|盲狙|闪光|烟雾|燃烧|大狙|手枪|步枪|架枪|拉枪|残血|满血|滴血|"
                     r"中路|小道|包点|拐角|身后|脚步|战术暂停|选手席|观众朋友|玩机器|马西西|"
                     r"[一二两三四五六七八九十零]+[杀枪秒人比打分局]|比分|已经赢|已经输", plain):
            raise ValueError("Unsupported claim")
        if re.search(r"拆(?!开|散|分)|下包|包已|守包|埋包|包下|炸弹", plain) and not (
                beat.kind == "plant" or beat.facts.get("拆包成功") or beat.facts.get("包已下")):
            raise ValueError("Unverified bomb fact")
        if beat.kind not in ("wrap", "result") and re.search(
                r"赢了|输了|拿下了|翻盘了|拆掉了|结束了|团灭|打完了", plain):
            raise ValueError("Premature result")
        if beat.kind == "freeze" and re.search(r"首杀|杀了|残局|翻盘|拿下了", plain):
            raise ValueError("Not in play")
        if text in [t for _, t in lines]:
            raise ValueError("Duplicate dialogue")
        lines.append((speaker, text))
    return lines


class DeepSeek:
    def __init__(self, settings, transport=None):
        self.settings = settings
        self.client = httpx.AsyncClient(transport=transport, follow_redirects=False,
                                        trust_env=False, timeout=4)
        self.tokens = 0
        self.metered = 0

    async def generate(self, beat, recent):
        data = {"facts": beat.facts, "turns": beat.turns, "recent": recent}
        body = {"model": self.settings.model, "thinking": {"type": "disabled"},
                "messages": [{"role": "system", "content": SYSTEM},
                             {"role": "user", "content": json.dumps(data, ensure_ascii=False)}],
                "response_format": {"type": "json_object"}, "max_tokens": 160,
                "stream": False}
        headers = {"Authorization": "Bearer " + self.settings.key}
        async with asyncio.timeout(4), self.client.stream(
                "POST", ENDPOINT, headers=headers, json=body) as response:
            response.raise_for_status()
            raw = bytearray()
            async for chunk in response.aiter_bytes():
                if len(raw) + len(chunk) > 65536:
                    raise ValueError("Oversized response")
                raw.extend(chunk)
        payload = json.loads(raw)
        usage = payload.get("usage")
        total = usage.get("total_tokens") if isinstance(usage, dict) else None
        if type(total) is int and 0 <= total < 2**40:
            self.tokens += total
            self.metered += 1
        pick = payload["choices"][0]
        if pick["finish_reason"] != "stop":
            raise ValueError("Incomplete output")
        return parse_lines(pick["message"]["content"], beat)


class Booth:
    """A single cancellable writing job. The game loop never waits for the network."""
    def __init__(self, provider):
        self.provider = provider
        self.scope = None
        self.seen = set()
        self.recent = deque(maxlen=5)
        self.task = self.beat = self.guard = None
        self.lines = deque()
        self.attempts = self.aired = self.rejected = 0
        self.backoff = 0
        self.error = None
        self.latency = None
        self.until = self.started = 0

    def view(self):
        return dict(model=self.provider.settings.model, calls=self.attempts,
                    limit=self.provider.settings.limit, aired=self.aired, dropped=self.rejected,
                    pending=bool(self.task or self.lines), error=self.error, latency=self.latency,
                    tokens=self.provider.tokens, metered=self.provider.metered)

    @staticmethod
    def signature(s):
        return (s.match, s.round, s.phase, s.bomb, strength(s),
                s.teams["CT"]["score"], s.teams["T"]["score"],
                s.feed[0]["id"] if s.feed else None)

    def discard(self):
        if self.task or self.lines:
            self.rejected += 1
        if self.task:
            if self.task.done() and not self.task.cancelled():
                self.task.exception()
            self.task.cancel()
        self.task = self.beat = self.guard = None
        self.lines.clear()

    async def close(self):
        task = self.task
        self.discard()
        if task:
            await asyncio.gather(task, return_exceptions=True)
        await self.provider.client.aclose()

    def observe(self, s, report, now, paused):
        scope = (s.match, s.round)
        if self.scope != scope:
            if not self.scope or self.scope[0] != s.match:
                self.recent.clear()
            self.seen.clear()
            self.scope = scope
        signature = self.signature(s)
        if signature != self.guard or paused or s.commentary.muted or any(
                e["kind"] == "manual" for e in s.events):
            self.discard()
            s.commentary.stop_dialogue()
        if (paused or s.commentary.muted or self.task or self.lines or now < self.backoff
                or self.attempts >= self.provider.settings.limit):
            return 0
        beat = situation(s, report)
        if not beat or beat.kind in self.seen or len(self.seen) >= 3:
            return 0
        # Reserve the final live opportunity for a clutch, plant or round result.
        if s.mode == "live" and len(self.seen) >= 2 and beat.kind in ("join", "level", "advantage"):
            return 0
        self.seen.add(beat.kind)
        self.guard, self.beat = signature, beat
        self.attempts += 1
        self.started, self.until = perf_counter(), now + 4.5
        self.task = asyncio.create_task(self.provider.generate(beat, list(self.recent)))
        # Only the scripted exhibition can leave extra air for a response.
        return 7 if beat.kind == "wrap" else 4.8

    def poll(self, s, now):
        """Return (state changed, optional on-air turn) for a due snapshot."""
        if not self.beat:
            return False, None
        if now >= self.until or self.signature(s) != self.guard or s.commentary.muted:
            self.discard()
            return True, None
        changed = False
        if self.task:
            if not self.task.done():
                return False, None
            task, self.task = self.task, None
            self.latency = round((perf_counter()-self.started)*1000)
            changed = True
            try:
                self.lines.extend(task.result())
                if any(text in self.recent for _, text in self.lines):
                    raise ValueError("Repeated line")
                self.error = None
            except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError,
                    AttributeError, IndexError, RecursionError, asyncio.CancelledError) as exc:
                # Never expose bearer tokens, response bodies or exception text.
                if isinstance(exc, httpx.HTTPStatusError):
                    code = exc.response.status_code
                    self.error = f"HTTP {code}"
                    self.backoff = float("inf") if code in (400, 401, 402, 403, 404, 422) else now+30
                elif isinstance(exc, (TimeoutError, httpx.HTTPError)):
                    self.error = "连接超时或失败"
                    self.backoff = now+15
                else:
                    self.error = "输出未通过校验"
                self.lines.clear()
                self.rejected += 1
                self.discard()
                return True, None
        if s.commentary.pending or now < s.commentary.ready:
            return changed, None
        speaker, text = self.lines.popleft()
        self.recent.append(text)
        for slot, value in self.beat.slots.items():
            text = text.replace(slot, value)
        self.aired += 1
        if self.lines:
            self.until = now+3.5
        else:
            self.beat = None
        return True, dict(speaker=speaker, text=text)


async def audition(provider, output=print):
    """One real request against a deterministic finished round, without starting a server."""
    from .commentary import describe
    from .review import MatchReport
    from .simulator import Simulator

    sim, report = Simulator(), MatchReport()
    for tick in range(100):
        sim.advance(tick)
        state = sim.state
        report.observe(state)
        if state.round == 3 and state.phase == "over":
            beat = situation(state, report)
            break
    else:
        raise RuntimeError("Missing demo round")
    event = next(e for e in state.events if e["kind"] == "win")
    output("模拟赛第 3 回合 · 拿到首杀的一方最后输了这分")
    output("A（本地） " + describe(event, state)[1])
    try:
        lines = await provider.generate(beat, [])
    except httpx.HTTPStatusError as exc:
        output(f"DeepSeek HTTP {exc.response.status_code}，请检查密钥、额度或服务状态。")
        return 1
    except (TimeoutError, httpx.HTTPError):
        output("DeepSeek 连接失败或超过四秒。")
        return 1
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError):
        output("回复未通过格式或内容校验，本次没有播出。")
        return 1
    for speaker, text in lines:
        for slot, value in beat.slots.items():
            text = text.replace(slot, value)
        output(f"{speaker}（DeepSeek） {text}")
    if provider.metered:
        output(f"本次用量 {provider.tokens} tokens")
    return 0


async def run_audition():
    provider = DeepSeek(Settings.configured())
    try:
        return await audition(provider)
    finally:
        await provider.client.aclose()
