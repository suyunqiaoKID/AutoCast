"""Isolated protocol check. No installed CS2, user data, or paid traffic."""
import asyncio
import json
import os
import secrets
import socket
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import httpx
import uvicorn
import websockets

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.observer_setup import prepare_live
from backend.app.deepseek import DeepSeek


async def verify(origin, requests):
    async with httpx.AsyncClient(base_url=origin, trust_env=False) as client, websockets.connect(
            origin.replace("http:", "ws:") + "/ws/hud", origin=origin, proxy=None) as hud:
        await hud.send(os.environ["AUTOCAST_HUD_TOKEN"])
        assert not (await client.get("/api/health")).json()["source"]
        assert (await client.post("/api/gsi", json={})).status_code == 401
        packet = {
            "auth": {"token": os.environ["AUTOCAST_GSI_TOKEN"]},
            "provider": {"timestamp": 100},
            "map": {"name": "de_nuke", "round": 8, "phase": "live",
                    "team_ct": {"score": 5}, "team_t": {"score": 3}},
            "player": {"steamid": "1"},
            "round": {"phase": "live"}, "bomb": {"state": "carried"},
            "phase_countdowns": {"phase": "live", "phase_ends_in": "60.5"},
            "allplayers": {str(i): {"team": "CT" if i < 5 else "T", "name": f"local-player-{i}",
                                    "state": {"health": 0 if i in (4, 8, 9) else 100}}
                           for i in range(10)}}

        async def send():
            packet["provider"]["timestamp"] += 1
            r = await client.post("/api/gsi", json=packet)
            assert r.status_code == 200 and r.json()["accepted"]

        async def caption(kind):
            async with asyncio.timeout(6):
                while True:
                    raw = await hud.recv()
                    assert os.environ["AUTOCAST_GSI_TOKEN"] not in raw
                    assert os.environ["DEEPSEEK_API_KEY"] not in raw
                    frame = json.loads(raw)
                    if frame.get("captions") and frame["captions"][0]["kind"] == kind:
                        assert frame["mode"] == "live" and not frame["feed"]
                        return frame

        await send()
        first = await caption("live_call")
        assert first["round"] == 9 and first["observer"]["complete"]
        assert first["director"]["current"] == "1" and first["seconds"] == 61
        reply = await caption("dialogue")
        assert reply["deepseek"]["aired"] == 1 and reply["captions"][0]["speaker"] == "B"
        assert len(requests) == 1 and "local-player" not in requests[0]
        facts = json.loads(json.loads(requests[0])["messages"][1]["content"])["facts"]
        assert facts["防守存活"] == 4 and facts["进攻存活"] == 3
        packet["bomb"]["state"] = "planted"
        await send()
        assert (await caption("plant"))["bomb"] == "planted"
        packet["round"] = {"phase": "over", "win_team": "T"}
        packet["bomb"]["state"] = "exploded"
        await send()
        assert (await caption("live_result"))["phase"] == "over"
        assert len(requests) == 1
        print("PASS: isolated CS2 CFG, authenticated HTTP, round 9 join 4v3, stub DeepSeek B,"
              " delayed HUD, plant, confirmed T win")


async def main():
    requests = []

    def stub(request):
        requests.append(request.content.decode())
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {
            "content": json.dumps({"B": "人多也别急着往前送啊。"})}}]})

    with tempfile.TemporaryDirectory() as tmp, socket.socket() as listener, patch.dict(os.environ):
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        cfg = Path(tmp) / "game/csgo/cfg"
        cfg.mkdir(parents=True)
        os.environ.update(AUTOCAST_DB=":memory:", AUTOCAST_PORT=str(port), AUTOCAST_DELAY=".1",
                          AUTOCAST_ADMIN_TOKEN=secrets.token_hex(18), AUTOCAST_HUD_TOKEN=secrets.token_hex(18),
                          AUTOCAST_GSI_TOKEN="", AUTOCAST_DEEPSEEK="1", AUTOCAST_DEEPSEEK_LIMIT="1",
                          AUTOCAST_DEEPSEEK_MODEL="deepseek-flash", DEEPSEEK_API_KEY="offline-only")
        with patch("builtins.print"):
            prepare_live(str(cfg), port)
        from backend.app.main import create_app
        with patch("backend.app.main.DeepSeek", lambda s: DeepSeek(s, transport=httpx.MockTransport(stub))):
            server = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="warning"))
            task = asyncio.create_task(server.serve(sockets=[listener]))
            try:
                while not server.started:
                    if task.done():
                        raise RuntimeError("Test server failed")
                    await asyncio.sleep(.05)
                await verify(f"http://127.0.0.1:{port}", requests)
            finally:
                server.should_exit = True
                await task


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(main(), 28))
