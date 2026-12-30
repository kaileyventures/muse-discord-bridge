"""Daily and weekly usage report text."""

def daily_report(usage: dict) -> str:
    usage = {user: count for user, count in usage.items() if count > 0}
    if not usage:
        return "No usage today."
    ranked = sorted(usage.items(), key=lambda x: (-x[1], x[0]))
    lines = ["Daily usage report:"]
    for user_id, count in ranked[:20]:  # keep under Discord's 2000 char limit
        lines.append(f"- user {str(user_id)[:20]}: {str(count)[:10]}")
    if len(ranked) > 20:
        lines.append(f"- and {len(ranked) - 20} more user(s)")
    lines.append(f"Total weighted questions: {sum(usage.values())}")
    return "\n".join(lines)

def weekly_report(weekly) -> str:
    """Text bar chart from [(day, weighted total)], oldest first.
    Bars scale to the busiest day; a zero day gets no bar."""
    weekly = [(str(day)[:10], max(0, int(count))) for day, count in weekly]
    if not weekly:
        return "No usage this week."
    peak = max(count for _, count in weekly)
    lines = ["Weekly usage (weighted questions):"]
    for day, count in weekly:
        bar = "█" * round(count / peak * 20) if peak and count else ""
        lines.append(" ".join(p for p in (day, bar, str(count)) if p))
    lines.append(f"Total weighted questions: {sum(c for _, c in weekly)}")
    return "\n".join(lines)
