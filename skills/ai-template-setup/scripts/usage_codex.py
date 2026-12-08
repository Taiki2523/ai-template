"""Take the difference of Codex cumulative counters inside a time window."""
from usage_common import bucket, counter, inside, parse_time, records

KEYS = ("input_tokens", "cached_input_tokens", "output_tokens", "total_tokens")
ZERO = (0,) * len(KEYS)


def parent_of(meta):
    source = meta.get("source")
    subagent = source.get("subagent") if isinstance(source, dict) else None
    spawn = subagent.get("thread_spawn") if isinstance(subagent, dict) else None
    return meta.get("parent_thread_id") or (spawn or {}).get("parent_thread_id")


def session_index(logs):
    """Read only the first record of each rollout."""
    sessions, unreadable = {}, []
    for path in sorted(logs.rglob("rollout-*.jsonl")):
        try:
            first = next(records(path), None)
            if first is None:
                continue
            if first.get("type") != "session_meta":
                raise ValueError("unknown format")
            meta = first["payload"]
            session = sessions.setdefault(meta["id"], {
                "paths": [], "parent": None, "cwd": meta.get("cwd"),
                "created": parse_time(first["timestamp"]), "fork": meta.get("forked_from_id"),
                "review": isinstance(meta.get("source"), dict) and meta["source"].get("subagent") == "review"})
            session["paths"].append(path)
            session["parent"] = session["parent"] or parent_of(meta)
        except (OSError, UnicodeError, ValueError, KeyError, TypeError, AttributeError):
            unreadable.append(path)
    return sessions, unreadable


def read_events(paths):
    """Return cumulative counters in time order and the time of the last record."""
    events, latest = set(), None
    for path in paths:
        for record in records(path):
            moment = parse_time(record["timestamp"])
            latest = moment if latest is None else max(latest, moment)
            payload = record.get("payload")
            if record.get("type") != "event_msg" or payload.get("type") != "token_count":
                continue
            info = payload.get("info")
            if not info:
                continue
            total, last = info["total_token_usage"], info["last_token_usage"]
            events.add((moment, tuple(counter(total[k]) for k in KEYS),
                        tuple(counter(last[k]) for k in KEYS)))
    ordered, previous = [], ZERO
    for moment, current, increment in sorted(events):
        if current == previous:
            continue
        if any(new < old for old, new in zip(previous, current)):
            raise ValueError("counter reset")
        if previous == ZERO and increment != current:
            raise ValueError("first counter inherited or missing")
        previous = current
        ordered.append((moment, current))
    return ordered, latest


def inherited(events, session, sessions):
    """Return the parent's counters copied into a forked session's log."""
    if not session["fork"]:
        return ZERO
    # 親のログがなければ複製分を区別できないので、KeyError で未計測にする。
    parent, _ = read_events(sessions[session["fork"]]["paths"])
    copied = ZERO
    for (_, mine), (_, theirs) in zip(events, parent):
        if mine != theirs:
            break
        copied = mine
    return copied


def at(events, boundary):
    return next((counts for moment, counts in reversed(events) if moment <= boundary), ZERO)


def collect(logs, projects, since, until):
    row = bucket()
    sessions, unreadable = session_index(logs)
    selected = {key for key, s in sessions.items() if inside(s["cwd"], projects)}
    # レビューなどの子セッションは、親が対象なら含める。
    while True:
        children = {key for key, s in sessions.items() if s["parent"] in selected} - selected
        if not children:
            break
        selected |= children
    reviewed = {sessions[key]["parent"] for key in selected if sessions[key]["review"]}
    for key in selected:
        session = sessions[key]
        if session["created"] > until:
            continue
        try:
            events, latest = read_events(session["paths"])
            base = inherited(events, session, sessions)
        except (OSError, UnicodeError, ValueError, KeyError, TypeError, AttributeError):
            if any(p.stat().st_mtime >= since.timestamp() for p in session["paths"]):
                row["unmeasured"] += 1
            continue
        if latest is None or latest < since:
            continue
        if not events:
            # 使用量を子に記録するレビューの親は、記録がなくてよい。
            row["unmeasured"] += key not in reviewed
            continue
        delta = tuple(max(end, copied) - max(start, copied)
                      for start, end, copied in zip(at(events, since), at(events, until), base))
        if delta == ZERO:
            continue
        used, cached, output, total = delta
        row["sessions"] += 1
        row["input"] += used - cached
        row["cache_read"] += cached
        row["output"] += output
        row["total"] += total
    row["unmeasured"] += sum(1 for p in unreadable if p.stat().st_mtime >= since.timestamp())
    row["cache_write"] = None  # Codex のログに記録がない。
    return row
