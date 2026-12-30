"""Exercise a complete, delayed broadcast using an ephemeral loopback port."""
import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

import httpx
import uvicorn
import websockets

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


async def verify(origin, db):
    async with httpx.AsyncClient(base_url=origin, trust_env=False) as client:
        page = await client.get("/?hud")
        page.raise_for_status()
        assert "/assets/" in page.text, "Build the frontend first"
        bundle = page.text.split('src="')[1].split('"')[0]
        (await client.get(bundle)).raise_for_status()

    async with websockets.connect(origin.replace("http:", "ws:")+"/ws/hud",
                                  origin=origin, proxy=None) as ws:
        await ws.send("")
        rounds = set()
        last = 0
        reviewed = False
        while True:
            frame = json.loads(await asyncio.wait_for(ws.recv(), 6))
            if frame.get("heartbeat"):
                continue
            assert frame["seq"] > last and frame["delay"] == .3
            last = frame["seq"]
            rounds.add(frame["round"])
            if frame["captions"]:
                line = frame["captions"][0]
                if line["kind"] == "review":
                    assert frame["summary"]["facts"][0] == line["text"]
                    reviewed = True
            elif reviewed:
                break
        assert rounds == set(range(1, 22))
        print("PASS: 21 rounds, delayed HUD, post-match call and expiry at frame", last)
    exported = json.loads(subprocess.check_output(
        [sys.executable, "-X", "utf8", str(ROOT/"scripts/export.py"),
         "--db", db, "--format", "summary"]))
    assert exported["summary"]["converted"] == 14
    assert exported["summary"] == frame["summary"]
    assert exported["teams"]["T"]["score"] == 13
    print("PASS: SQLite report matches WebSocket", exported["teams"])


async def main():
    with tempfile.TemporaryDirectory() as directory, socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        db = str(Path(directory)/"demo.sqlite")
        os.environ.update(AUTOCAST_PORT=str(port), AUTOCAST_MODE="mock", AUTOCAST_DEEPSEEK="0", AUTOCAST_DB=db,
                          AUTOCAST_INTERVAL="0.05", AUTOCAST_DELAY="0.3", AUTOCAST_REVIEW_MODEL="")
        server = uvicorn.Server(uvicorn.Config("backend.app.main:app", port=port,
                                               host="127.0.0.1", log_level="warning"))
        task = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            while not server.started:
                if task.done():
                    raise RuntimeError("Test server failed to start")
                await asyncio.sleep(.05)
            await verify(f"http://127.0.0.1:{port}", db)
        finally:
            server.should_exit = True
            await task


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(main(), 100))
