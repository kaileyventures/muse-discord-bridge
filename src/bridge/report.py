"""Daily usage report."""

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
