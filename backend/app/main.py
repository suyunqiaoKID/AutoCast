import asyncio
import json
import os
import secrets
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel

from .director import Style
from .gsi import Snapshot
from .runtime import Runtime

ROOT = Path(__file__).resolve().parents[2]


class Command(BaseModel):
    action: Literal["pause", "resume", "restart", "focus", "auto", "style"]
    target: str | None = None
    style: Style | None = None


def matches(value, secret):
    return bool(secret and isinstance(value, str) and
                secrets.compare_digest(value.encode(), secret.encode()))


def create_app():
    mode = os.getenv("AUTOCAST_MODE", "mock")
    admin = os.getenv("AUTOCAST_ADMIN_TOKEN")
    gsi = os.getenv("AUTOCAST_GSI_TOKEN")
    hud = os.getenv("AUTOCAST_HUD_TOKEN")
    delay = float(os.getenv("AUTOCAST_DELAY", "0"))
    interval = float(os.getenv("AUTOCAST_INTERVAL", "1"))
    path = os.getenv("AUTOCAST_DB", str(ROOT / ".local/matches.sqlite"))
    if mode not in ("mock", "live") or not 0 <= delay <= 300 or not .05 <= interval <= 10:
        raise ValueError("Invalid mode or timing")
    if mode == "live" and (not all((admin, gsi, hud)) or len({admin, gsi, hud}) != 3
                           or min(map(len, (admin, gsi, hud))) < 16
                           or gsi == "REPLACE_WITH_PRIVATE_GSI_TOKEN"):
        raise ValueError("Live mode requires three distinct tokens of at least 16 characters")

    @asynccontextmanager
    async def lifespan(app):
        runtime = app.state.runtime = Runtime(mode, path, delay, interval)
        task = asyncio.create_task(runtime.run())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            runtime.journal.close()

    api = FastAPI(title="AutoCaster", lifespan=lifespan, docs_url=None, redoc_url=None)
    api.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @api.get("/api/health")
    async def health():
        rt = api.state.runtime
        healthy = mode == "mock" or (rt.received is not None and time.monotonic()-rt.received < 12)
        return {"mode": mode, "delay": delay, "source": healthy}

    @api.post("/api/gsi")
    async def receive(request: Request):
        if mode != "live":
            raise HTTPException(409, "Mock mode")
        body = bytearray()
        async for part in request.stream():
            if len(body)+len(part) > 524288:
                raise HTTPException(413)
            body.extend(part)
        try:
            data = json.loads(body)
            auth = data.pop("auth", None) if isinstance(data, dict) else None
            if not isinstance(auth, dict) or not matches(auth.get("token"), gsi):
                raise HTTPException(401)
            packet = Snapshot.model_validate(data)
        except (ValueError, RecursionError, OverflowError):
            raise HTTPException(422, "Invalid snapshot") from None
        # Persist only recognized source blocks. Ignore previously/added, which may contain auth.
        raw = packet.model_dump(exclude_unset=True)
        accepted = api.state.runtime.ingest(packet, raw, time.monotonic())
        return {"accepted": accepted}

    @api.post("/api/control")
    async def control(command: Command, authorization: str = Header("")):
        if not admin or not matches(authorization, "Bearer " + admin):
            raise HTTPException(401, "Admin token required")
        if command.action == "style" and not command.style:
            raise HTTPException(422, "Missing style")
        try:
            value = command.style if command.action == "style" else command.target
            api.state.runtime.control(command.action, value, time.monotonic())
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None
        return {"accepted": True}

    @api.websocket("/ws/{role}")
    async def stream(ws: WebSocket, role: str):
        origins = {f"http://{host}:{port}" for host in ("localhost", "127.0.0.1")
                   for port in (5173, 8000)}
        if role not in ("hud", "studio") or ws.headers.get("origin") not in origins:
            return await ws.close(code=1008)
        await ws.accept()
        rt = api.state.runtime
        queue = asyncio.Queue(maxsize=1)
        try:
            key = await asyncio.wait_for(ws.receive_text(), 5)
            if mode == "live" and not matches(key, hud if role == "hud" else admin):
                return await ws.close(code=4401)
            rt.listeners.add(queue)
            if rt.latest:
                queue.put_nowait(rt.latest)
            while True:
                try:
                    frame = await asyncio.wait_for(queue.get(), 3)
                    await ws.send_text(frame)
                except TimeoutError:
                    await ws.send_json({"heartbeat": True})
        except (WebSocketDisconnect, TimeoutError, OSError):
            pass
        finally:
            rt.listeners.discard(queue)

    dist = ROOT / "frontend/dist"
    if dist.is_dir():
        api.mount("/", StaticFiles(directory=dist, html=True))
    return api


app = create_app()
