import re
from datetime import datetime, timezone

import markdown

from services.config import IST


MAX_CONTENT_LENGTH = 500


def time_ago(dt):
    now = datetime.now(timezone.utc)

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    diff = now - dt
    seconds = diff.total_seconds()
    minutes = seconds / 60
    hours = seconds / 3600

    if seconds < 60:
        return "just now"
    if minutes < 60:
        m = int(minutes)
        return f"{m} minute{'s' if m > 1 else ''} ago"
    if hours < 24:
        h = int(hours)
        return f"{h} hour{'s' if h > 1 else ''} ago"
    if hours < 48:
        return f"Yesterday, {dt.astimezone(IST).strftime('%I:%M %p')}"
    return dt.astimezone(IST).strftime('%d %B, %Y %I:%M %p')


def sanitize_headings(text):
    return re.sub(r"^(#{1,3})\s+(.+?)\s*$", r"\1 \2", text, flags=re.MULTILINE)


def process_post_content(content):
    clean = sanitize_headings(content)
    is_long = len(content) > MAX_CONTENT_LENGTH
    short = content[:MAX_CONTENT_LENGTH] + "..." if is_long else content
    return {
        "full": markdown.markdown(clean),
        "short": markdown.markdown(sanitize_headings(short)),
        "is_long": is_long,
    }
