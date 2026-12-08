"""Sum Claude Code usage per API response, separating subagents."""
from usage_common import bucket, counter, inside, parse_time, records

KEYS = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")


def collect(logs, projects, since, until):
    result = {"main": bucket(), "subagent": bucket()}
    responses = {}  # (message id, request id) -> (kind, session, counts)
    broken = set()
    for path in sorted(logs.rglob("*.jsonl")):
        kind = "subagent" if path.parent.name == "subagents" else "main"
        related = False
        try:
            for record in records(path):
                related = related or inside(record.get("cwd"), projects)
                if record.get("type") != "assistant" or not inside(record.get("cwd"), projects):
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
            # プロジェクトと分かる前に壊れた場合も、更新時刻が範囲内なら黙って除かない。
            if related or path.stat().st_mtime >= since.timestamp() and any(p.name in str(path) for p in projects):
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
