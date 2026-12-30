"""Daily usage report."""

def daily_report(usage: dict) -> str:
    if not usage:
        return "No usage today."
    lines = ["Daily usage report:"]
    for user_id, count in sorted(usage.items(), key=lambda x: -x[1]):
        lines.append(f"- user {user_id}: {count}")
    lines.append(f"Total weighted questions: {sum(usage.values())}")
    return "\n".join(lines)
