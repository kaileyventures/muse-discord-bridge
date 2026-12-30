"""Blocked words, spam and attachment filter."""
import os
import re
import unicodedata
from functools import lru_cache

MAX_ATTACHMENTS = 5
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
# Exact text types only: text/html renamed .txt must not pass (final audit).
ALLOWED_TYPES = ("image/", "text/plain", "text/markdown", "text/csv",
                 "application/pdf", "application/json")
# Extension must agree with the claimed type (audit #9).
ALLOWED_EXTS = {
    "image/": {".png", ".jpg", ".jpeg", ".gif", ".webp"},
    "text/plain": {".txt", ".log"},
    "text/markdown": {".md"},
    "text/csv": {".csv"},
    "application/pdf": {".pdf"},
    "application/json": {".json"},
}
# Leet and common homoglyph folds, blocked-word matching only (audit #11).
_FOLD = str.maketrans({
    "4": "a", "0": "o", "3": "e", "1": "i", "5": "s", "7": "t",
    "@": "a", "$": "s",
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x",
    "у": "y", "і": "i", "ѕ": "s", "һ": "h", "ј": "j",
})

def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if c not in "\u200b\u200c\u200d\ufeff").lower()

def _norm_blocked(text: str) -> str:
    return _norm(text).translate(_FOLD)

@lru_cache(maxsize=512)
def _blocked_pattern(word: str):
    parts = [re.escape(p) for p in word.split()]
    return re.compile(r"(?<![a-z0-9])" + r"[^a-z0-9]+".join(
        r"[^a-z0-9]*".join(map(re.escape, part)) for part in parts
    ) + r"(?![a-z0-9])")

def is_blocked(text: str, blocked_words) -> bool:
    """Word-boundary match, so 'ass' does not block 'class', but
    separator, leet and homoglyph evasion is still caught."""
    lowered = _norm_blocked(text)
    for word in blocked_words:
        word = _norm_blocked(str(word)).strip()
        if not word or len(word) > 100:
            continue
        if _blocked_pattern(word).search(lowered):
            return True
    return False

def looks_like_spam(text: str) -> bool:
    lowered = _norm(text)
    if len(re.findall(r"https?://|www\.", lowered)) >= 3:
        return True
    if re.search(r"discord(?:app)?\.com/invite\b|discord\.gg\b", lowered):
        return True  # server invite links are spam here (audit #11)
    if "@everyone" in lowered or "@here" in lowered:
        return True
    if len(re.findall(r"<@[!&]?\d+>", text)) > 5:
        return True
    if len(text) > 20 and len(set(text.replace(" ", ""))) <= 3:
        return True
    return False

def clean_name(name: str) -> str:
    """Thread-safe display name: no bidi/control spoofing, no markdown
    (audit #23)."""
    name = unicodedata.normalize("NFKC", str(name or ""))
    name = "".join(c for c in name
                   if unicodedata.category(c) not in ("Cc", "Cf")
                   and c not in "`*_~|>#[]()")
    return " ".join(name.split())[:60] or "member"

def attachments_ok(attachments):
    """Return (ok, reason). Caps count/size and allowlists file types,
    so the adapter never receives a huge or executable file URL.
    Missing type, size or filename is refused, not waved through."""
    if len(attachments) > MAX_ATTACHMENTS:
        return False, f"too many files, max {MAX_ATTACHMENTS}"
    for item in attachments:
        def field(key):
            return item.get(key) if isinstance(item, dict) else getattr(item, key, None)
        size, ctype, filename = field("size"), field("content_type"), field("filename")
        if not size or size > MAX_ATTACHMENT_BYTES:
            return False, "file too large, max 10 MB"
        if not ctype or not ctype.lower().startswith(ALLOWED_TYPES):
            return False, "that file type is not allowed"
        ext = os.path.splitext(str(filename or ""))[1].lower()
        allowed = next(v for k, v in ALLOWED_EXTS.items()
                       if ctype.lower().startswith(k))
        if ext not in allowed:
            return False, "that file type is not allowed"
    return True, "ok"
