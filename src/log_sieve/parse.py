"""Line parsing."""

import re
from datetime import UTC, datetime

_LINE = re.compile(r"^(\S+) (DEBUG|INFO|WARN|ERROR) (.+)$")


def parse_line(line: str) -> tuple[datetime, str, str] | None:
    """Parse a log line into (UTC timestamp, level, trimmed message).

    Returns None for any line that does not match the supported format.
    """
    m = _LINE.match(line.rstrip("\r\n"))
    if m is None:
        return None
    try:
        ts = datetime.fromisoformat(m.group(1))
    except ValueError:
        return None
    ts = ts.replace(tzinfo=UTC) if ts.tzinfo is None else ts.astimezone(UTC)
    message = m.group(3).strip()
    if not message:
        return None
    return ts, m.group(2), message
