"""One-by-one question queue."""
import asyncio
import logging
from collections import defaultdict

class QuestionQueue:
    def __init__(self, maxsize=50):
        self.queue = asyncio.Queue(maxsize=max(1, maxsize))  # 0 would mean unlimited
        self.enabled = True
        self.per_key = defaultdict(int)

    def can_accept(self, key=None, max_per_key=0) -> bool:
        """Space check before creating a thread (audit #2)."""
        if not self.enabled or self.queue.full():
            return False
        return not (key is not None and max_per_key
                    and self.per_key.get(key, 0) >= max_per_key)

    async def submit(self, job, key=None, max_per_key=0) -> bool:
        """Queue a job without blocking. False means full, stopped, or
        this user already has max_per_key questions waiting."""
        if not self.enabled:
            return False
        if key is not None and max_per_key and self.per_key.get(key, 0) >= max_per_key:
            return False
        try:
            self.queue.put_nowait((job, key))
        except asyncio.QueueFull:
            return False
        if key is not None:
            self.per_key[key] += 1
        return True

    def _done_key(self, key):
        if key is not None and self.per_key.get(key, 0) > 0:
            self.per_key[key] -= 1
            if not self.per_key[key]:
                del self.per_key[key]

    async def worker(self, handler, on_drop=None):
        while True:
            job, key = await self.queue.get()
            try:
                if self.enabled:
                    await handler(job)
                elif on_drop:
                    await on_drop(job)  # killed while waiting: refund, do not vanish
            except Exception as error:
                # Type only: exception text can carry URLs/secrets.
                logging.warning("queue job failed: %s", type(error).__name__)
            finally:
                self._done_key(key)
                self.queue.task_done()

    def kill(self):
        """Stop and return the waiting jobs so the caller can refund them."""
        self.enabled = False
        dropped = []
        while True:
            try:
                job, key = self.queue.get_nowait()
            except asyncio.QueueEmpty:
                return dropped
            dropped.append(job)
            self._done_key(key)
            self.queue.task_done()

    def revive(self):
        self.enabled = True
