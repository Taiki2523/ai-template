"""Sum Claude Code usage per API response, separating subagents."""
import re

from usage_common import bucket, counter, inside, parse_time, records

KEYS = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")


def start_cwd(path):
    return next((record["cwd"] for record in records(path) if record.get("cwd")), None)


def has_usage(record):
    message = record.get("message")
    return isinstance(message, dict) and "usage" in message


def collect(logs, projects, since, until):
    result = {"main": bucket(), "subagent": bucket()}
    responses = {}  # (message id, request id) -> (kind, session, counts)
    broken = set()
    # ログのディレクトリ名は、開始ディレクトリの記号を - に置き換えたもの。
    names = [re.sub(r"[^A-Za-z0-9]", "-", str(p)) for p in projects]
    for path in sorted(logs.rglob("*.jsonl")):
        parts = path.relative_to(logs).parts
        kind = "subagent" if "subagents" in parts else "main"
        origin = path
        if kind == "subagent":
            # サブエージェントは、親セッションの開始ディレクトリで判定する。
            parent = logs.joinpath(*parts[:parts.index("subagents")]).with_suffix(".jsonl")
            origin = parent if parent.is_file() else path
        selected = None
        try:
            # Codex と同じく開始ディレクトリで選び、途中で移動した後の応答も数える。
            cwd = start_cwd(origin)
            if cwd is None:
                if any(has_usage(record) for record in records(path)):
                    raise ValueError("unknown format")
                continue
            selected = inside(cwd, projects)
            if not selected:
                continue
            for record in records(path):
                if record.get("type") != "assistant":
                    if has_usage(record):
                        raise ValueError("unknown format")
                    continue
                if not since <= parse_time(record["timestamp"]) <= until:
                    continue
                message = record["message"]
                if message.get("model") == "<synthetic>":
                    continue
                usage = message["usage"]
                counts = tuple(counter(usage[key]) for key in KEYS)
                # 1回の応答は複数行に記録され、ログの複製もあり得るため ID でまとめる。
                key = (message["id"], record.get("requestId"))
                previous = responses.get(key)
                if previous is None or counts[-1] > previous[2][-1]:
                    responses[key] = (kind, path.stem, counts)
        except (OSError, UnicodeError, ValueError, KeyError, TypeError, AttributeError):
            # 開始ディレクトリを読む前に壊れた場合も、更新時刻が範囲内なら黙って除かない。
            if path.stat().st_mtime >= since.timestamp() and (selected or any(
                    parts[0] == name or parts[0].startswith(name + "-") for name in names)):
                broken.add((kind, path.stem))
    sessions = {"main": set(), "subagent": set()}
    for kind, session, counts in responses.values():
        if (kind, session) in broken:
            continue
        sessions[kind].add(session)
        row = result[kind]
        for name, value in zip(("input", "cache_read", "cache_write", "output"), counts):
            row[name] += value
        row["total"] += sum(counts)
    for kind, row in result.items():
        row["sessions"] = len(sessions[kind])
        row["unmeasured"] = sum(1 for broken_kind, _ in broken if broken_kind == kind)
    return result
