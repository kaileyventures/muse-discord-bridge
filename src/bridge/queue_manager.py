"""One-by-one question queue."""
import asyncio

class QuestionQueue:
    def __init__(self):
        self.queue = asyncio.Queue(maxsize=50)
        self.enabled = True

    async def submit(self, job):
        await self.queue.put(job)

    async def worker(self, handler):
        while True:
            job = await self.queue.get()
            try:
                if self.enabled:
                    await handler(job)
            finally:
                self.queue.task_done()

    def kill(self):
        self.enabled = False

    def revive(self):
        self.enabled = True
