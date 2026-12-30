"""Muse adapter interface.

The Discord side never talks to Muse directly. It calls an adapter with
ask(text, attachments, user_id, thread_id) and gets reply text back.
Wire your own Muse connection in a subclass; the stub below is for tests
and first run. Big actions must still wait for owner approval in Muse.
"""

class MuseAdapter:
    async def ask(self, text, attachments=None, user_id=0, thread_id=0):
        raise NotImplementedError

class StubAdapter(MuseAdapter):
    async def ask(self, text, attachments=None, user_id=0, thread_id=0):
        files = f" with {len(attachments)} file(s)" if attachments else ""
        return f"Stub reply{files}: received your question. Wire a real Muse adapter to answer."
