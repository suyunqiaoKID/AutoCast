"""Run a private backend and Vite, exercise the same endpoints as the two views."""
import asyncio
import json
import os
import secrets
import sys
from statistics import quantiles
from time import perf_counter
from pathlib import Path

import httpx
import uvicorn
import websockets

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ORIGIN = "http://127.0.0.1:5173"


async def smoke():
    token = secrets.token_hex(20)
    os.environ.update(AUTOCAST_MODE="mock", AUTOCAST_DEEPSEEK="0", AUTOCAST_DB=":memory:", AUTOCAST_INTERVAL="0.2",
                      AUTOCAST_DELAY="0", AUTOCAST_REVIEW_MODEL="", AUTOCAST_ADMIN_TOKEN=token)
    port = int(os.getenv("AUTOCAST_PORT", "8000"))
    backend = uvicorn.Server(uvicorn.Config("backend.app.main:app", host="127.0.0.1",
                                            port=port, log_level="warning"))
    task = asyncio.create_task(backend.serve())
    vite = await asyncio.create_subprocess_exec(
        "node", "node_modules/vite/bin/vite.js", "--host", "127.0.0.1",
        "--port", "5173", "--strictPort", cwd=ROOT / "frontend")
    try:
        async with httpx.AsyncClient(base_url=ORIGIN, trust_env=False, timeout=3) as http:
            for _ in range(60):
                if vite.returncode is not None or task.done():
                    raise RuntimeError(f"Check ports {port} and 5173")
                try:
                    if backend.started and (await http.get("/api/health")).is_success:
                        break
                except httpx.TransportError:
                    pass
                await asyncio.sleep(.15)
            else:
                raise RuntimeError("No response from Vite proxy")
            for route in ("/", "/?hud", "/src/main.tsx", "/src/style.css"):
                (await http.get(route)).raise_for_status()
            def open_socket(name):
                return websockets.connect("ws://127.0.0.1:5173/ws/"+name, origin=ORIGIN, proxy=None, max_queue=256)
            async with open_socket("studio") as studio, open_socket("hud") as hud:
                await studio.send("")
                await hud.send("")
                async def kill_frame(ws):
                    while True:
                        frame = json.loads(await ws.recv())
                        if len(frame.get("feed", [])) == 1 and any(e["kind"] == "kill" for e in frame["events"]):
                            return frame
                a, b = await asyncio.wait_for(asyncio.gather(kill_frame(studio), kill_frame(hud)), 8)
                assert a == b and len(a["players"]) == 10
                assert a["feed"][0]["victim"] in b["captions"][0]["text"]
                response = await http.post("/api/control", json={"action": "pause"},
                                           headers={"Authorization": "Bearer "+token})
                response.raise_for_status()
                async def read_paused():
                    while not json.loads(await asyncio.wait_for(hud.recv(), 3)).get("paused"):
                        pass
                await read_paused()
                print("PASS: Vite HTTP + two WebSocket clients + kill/subtitle + pause")
                latency = []
                for index in range(100):
                    style = ("tactical", "balanced")[index % 2]
                    start = perf_counter()
                    response = await http.post("/api/control", json={"action": "style", "style": style},
                                               headers={"Authorization": "Bearer "+token})
                    response.raise_for_status()
                    received = json.loads(await asyncio.wait_for(hud.recv(), 3))
                    latency.append((perf_counter()-start)*1000)
                    assert received["director"]["style"] == style
                print(f"HTTP command to decoded HUD snapshot: n=100, P95={quantiles(latency,n=100)[94]:.2f} ms")
                render = await asyncio.create_subprocess_exec(
                    "node", "test-render.mjs", cwd=ROOT/"frontend", stdin=asyncio.subprocess.PIPE)
                from backend.app.runtime import Runtime
                demo = Runtime("mock", ":memory:", 0, 1)
                try:
                    for tick in range(600):
                        if not demo.source.advance(tick):
                            break
                        demo.publish(tick, {})
                    data = {"frame": a, "summary": demo.summary}
                    await render.communicate(json.dumps(data).encode())
                finally:
                    demo.journal.close()
                assert render.returncode == 0
    finally:
        backend.should_exit = True
        if vite.returncode is None:
            vite.terminate()
        await vite.wait()
        await task


if __name__ == "__main__":
    asyncio.run(smoke())
