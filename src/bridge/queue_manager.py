"""One-by-one question queue."""
import asyncio

class QuestionQueue:
    def __init__(self, maxsize=50):
        self.queue = asyncio.Queue(maxsize=maxsize)
        self.enabled = True

    async def submit(self, job) -> bool:
        """Queue a job without blocking. False means the queue is full."""
        try:
            self.queue.put_nowait(job)
            return True
        except asyncio.QueueFull:
            return False

    async def worker(self, handler):
        while True:
            job = await self.queue.get()
            try:
                if self.enabled:
                    await handler(job)
            except Exception:
                pass  # one bad job must not kill the worker
            finally:
                self.queue.task_done()

    def kill(self):
        self.enabled = False

    def revive(self):
        self.enabled = True
