"""Short, event-bound calls. One subtitle at a time, scoped to a round."""
from .state import MatchState


def describe(event, state):
    kind = event["kind"]
    if kind == "kill":
        label = {2: "双杀", 3: "三杀", 4: "四杀", 5: "ACE"}.get(event["count"])
        text = f'{event["killer"]} 用 {event["weapon"]} 击杀 {event["victim"]}'
        return "A", text + (f"，拿到{label}！" if label else "！")
    if kind == "win":
        ct, t = state.teams["CT"], state.teams["T"]
        score = f'{ct["name"]} {ct["score"]} 比 {t["score"]} {t["name"]}'
        prefix = "拆包成功，" if state.bomb == "defused" else ""
        return "B", f'{prefix}{event["team"]} 拿下这分。{score}。'
    if kind == "finish":
        return "B", f'比赛结束，恭喜 {event["team"]} 获胜！'
    return {
        "start": ("B", f"第 {state.round} 回合，双方进入准备阶段。"),
        "plant": ("A", "C4 已安装，倒计时开始！"),
        "defuse": ("A", "C4 已拆除！"),
        "half": ("B", "上半场结束，双方即将交换阵营。"),
    }.get(kind)


def narrate(state: MatchState, now: float):
    if state.captions and now >= state.captions[0]["expires"]:
        state.captions.clear()
    for event in state.events:
        line = describe(event, state)
        if not line or event["round"] != state.round:
            continue
        speaker, text = line
        if state.captions and state.captions[0]["id"] == event["id"]:
            continue
        state.captions[:0] = [dict(id=event["id"], speaker=speaker, text=text, expires=now+5)]
        del state.captions[10:]
