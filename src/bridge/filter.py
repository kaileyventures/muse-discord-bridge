"""Blocked words and spam filter."""

def is_blocked(text: str, blocked_words) -> bool:
    lowered = text.lower()
    return any(word and word.lower() in lowered for word in blocked_words)

def looks_like_spam(text: str) -> bool:
    if text.lower().count("http") >= 3:
        return True
    if len(text) > 20 and len(set(text.replace(" ", ""))) <= 3:
        return True
    return False
