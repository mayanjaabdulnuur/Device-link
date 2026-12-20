"""In-memory WebSocket registry (single instance - suited to Render's free tier)."""
from typing import Dict, Iterable, Set

import anyio
from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self.parents: Dict[int, Set[WebSocket]] = {}
        self.devices: Dict[int, WebSocket] = {}

    # parents -------------------------------------------------------------
    def add_parent(self, user_id: int, ws: WebSocket) -> None:
        self.parents.setdefault(user_id, set()).add(ws)

    def remove_parent(self, user_id: int, ws: WebSocket) -> None:
        conns = self.parents.get(user_id)
        if conns:
            conns.discard(ws)
            if not conns:
                self.parents.pop(user_id, None)

    async def publish(self, user_ids: Iterable[int], payload: dict) -> None:
        for uid in set(user_ids):
            for ws in list(self.parents.get(uid, ())):
                try:
                    await ws.send_json(payload)
                except Exception:
                    self.remove_parent(uid, ws)

    # devices -------------------------------------------------------------
    def add_device(self, device_id: int, ws: WebSocket) -> None:
        self.devices[device_id] = ws

    def remove_device(self, device_id: int, ws: WebSocket) -> None:
        if self.devices.get(device_id) is ws:
            self.devices.pop(device_id, None)

    def is_connected(self, device_id: int) -> bool:
        return device_id in self.devices

    async def send_device(self, device_id: int, payload: dict) -> bool:
        ws = self.devices.get(device_id)
        if not ws:
            return False
        try:
            await ws.send_json(payload)
            return True
        except Exception:
            self.devices.pop(device_id, None)
            return False

    async def drop_device(self, device_id: int, reason: str) -> None:
        ws = self.devices.pop(device_id, None)
        if ws:
            try:
                await ws.send_json({"type": "disconnect", "reason": reason})
                await ws.close(code=4403)
            except Exception:
                pass


manager = ConnectionManager()


def push(user_ids: Iterable[int], payload: dict) -> None:
    """Publish from a synchronous (threadpool) route handler."""
    ids = list(user_ids)
    if not ids:
        return
    try:
        anyio.from_thread.run(manager.publish, ids, payload)
    except RuntimeError:
        pass  # not inside a worker thread (e.g. startup tasks)


def push_device(device_id: int, payload: dict) -> bool:
    try:
        return anyio.from_thread.run(manager.send_device, device_id, payload)
    except RuntimeError:
        return False


def drop_device(device_id: int, reason: str) -> None:
    try:
        anyio.from_thread.run(manager.drop_device, device_id, reason)
    except RuntimeError:
        pass
