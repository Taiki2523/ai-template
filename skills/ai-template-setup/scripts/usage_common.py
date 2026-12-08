"""Shared helpers for the optional token usage report. Never reads message text."""
from datetime import datetime
import json
from pathlib import Path

FIELDS = ("input", "cache_read", "cache_write", "output", "total")


def parse_time(value):
    moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    # 時刻帯がない指定は、実行環境のローカル時刻とみなす。
    return moment if moment.tzinfo else moment.astimezone()


def records(path):
    """Yield JSON objects. A partial last line (still being written) is ignored."""
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                if line.endswith("\n"):
                    raise
                return
            if not isinstance(record, dict):
                raise ValueError("unknown record")
            yield record


def inside(cwd, projects):
    if not isinstance(cwd, str) or not cwd:
        return False
    path = Path(cwd)
    return any(path == project or project in path.parents for project in projects)


def counter(value):
    if type(value) is not int or value < 0:
        raise ValueError("unknown counter")
    return value


def bucket():
    return {"sessions": 0, "unmeasured": 0, **{name: 0 for name in FIELDS}}
