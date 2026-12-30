"""Blocked words, spam and attachment filter."""
import re
import unicodedata

MAX_ATTACHMENTS = 5
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
ALLOWED_TYPES = ("image/", "text/", "application/pdf", "application/json")

def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if c not in "\u200b\u200c\u200d\ufeff").lower()

def is_blocked(text: str, blocked_words) -> bool:
    """Word-boundary match, so 'ass' does not block 'class', but
    separator evasion like 'b.a.d.w.o.r.d' is still caught."""
    lowered = _norm(text)
    for word in blocked_words:
        word = _norm(str(word)).strip()
        if not word or len(word) > 100:
            continue
        parts = [re.escape(p) for p in word.split()]
        pattern = r"(?<![a-z0-9])" + r"[^a-z0-9]+".join(
            r"[^a-z0-9]*".join(map(re.escape, part)) for part in parts
        ) + r"(?![a-z0-9])"
        if re.search(pattern, lowered):
            return True
    return False

def looks_like_spam(text: str) -> bool:
    lowered = _norm(text)
    if len(re.findall(r"https?://|www\.", lowered)) >= 3:
        return True
    if "@everyone" in lowered or "@here" in lowered:
        return True
    if len(re.findall(r"<@[!&]?\d+>", text)) > 5:
        return True
    if len(text) > 20 and len(set(text.replace(" ", ""))) <= 3:
        return True
    return False

def attachments_ok(attachments):
    """Return (ok, reason). Caps count/size and allowlists file types,
    so the adapter never receives a huge or executable file URL."""
    if len(attachments) > MAX_ATTACHMENTS:
        return False, f"too many files, max {MAX_ATTACHMENTS}"
    for item in attachments:
        size = item.get("size", 0) if isinstance(item, dict) else getattr(item, "size", 0)
        ctype = item.get("content_type") if isinstance(item, dict) else getattr(item, "content_type", None)
        if size and size > MAX_ATTACHMENT_BYTES:
            return False, "file too large, max 10 MB"
        if ctype and not ctype.lower().startswith(ALLOWED_TYPES):
            return False, "that file type is not allowed"
    return True, "ok"
