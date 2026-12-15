import asyncio
import json
from collections import defaultdict


class DriverBroadcaster:
    def __init__(self) -> None:
        # Maps driver_id -> set of active asyncio.Queue subscribers
        self._connections: dict[int, set[asyncio.Queue[str]]] = defaultdict(set)

    def subscribe(self, driver_id: int) -> asyncio.Queue[str]:
        queue: asyncio.Queue[str] = asyncio.Queue()
        self._connections[driver_id].add(queue)
        return queue

    def unsubscribe(self, driver_id: int, queue: asyncio.Queue[str]) -> None:
        self._connections[driver_id].discard(queue)
        if not self._connections[driver_id]:
            self._connections.pop(driver_id, None)

    async def publish(self, driver_id: int, payload: dict) -> None:
        message = json.dumps(payload)
        for queue in list(self._connections.get(driver_id, ())):
            await queue.put(message)


broadcaster = DriverBroadcaster()
