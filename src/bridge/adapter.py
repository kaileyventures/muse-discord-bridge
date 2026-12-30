"""Muse adapter interface.

The Discord side never talks to Muse directly. It calls an adapter with
ask(text, attachments, user_id, thread_id, is_owner) and gets reply text back.
Wire your own Muse connection in a subclass; the stub below is for tests
and first run.

Trust boundary (audit #1): member questions are untrusted prompt-injection
input. A real adapter MUST run member questions (is_owner=False) in a
separate tool-less, memory-less session with no access to the owner's
files, memory, accounts or actions, and must never auto-approve actions
coming from Discord. Only is_owner=True may use the owner's session, and
big actions still wait for owner approval inside Muse.

Attachment URLs are untrusted too: never download one without re-checking
size and type, never execute it, and never log the signed URL.
"""

class MuseAdapter:
    async def ask(self, text, attachments=None, user_id=0, thread_id=0,
                  is_owner=False):
        raise NotImplementedError

class StubAdapter(MuseAdapter):
    async def ask(self, text, attachments=None, user_id=0, thread_id=0,
                  is_owner=False):
        files = f" with {len(attachments)} file(s)" if attachments else ""
        return f"Stub reply{files}: received your question. Wire a real Muse adapter to answer."
