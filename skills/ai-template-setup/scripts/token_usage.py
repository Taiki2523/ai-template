"""Report Claude Code and Codex token usage for projects in a time window.

Optional tool: it reads local logs, writes nothing and prints counts only.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

import usage_claude
import usage_codex
from usage_common import FIELDS, parse_time

LABELS = {"claude_main": "Claude 本体", "claude_subagent": "Claude サブエージェント", "codex": "Codex"}


def report(projects, since, until, claude_logs, codex_logs):
    rows = {}
    if claude_logs.is_dir():
        claude = usage_claude.collect(claude_logs, projects, since, until)
        rows.update(claude_main=claude["main"], claude_subagent=claude["subagent"])
    else:
        rows.update(claude_main=None, claude_subagent=None)
    rows["codex"] = usage_codex.collect(codex_logs, projects, since, until) if codex_logs.is_dir() else None
    for name, row in rows.items():
        # 計測できたセッションがなければ、0 ではなく未計測とする。
        if row is None or not row["sessions"]:
            rows[name] = {"sessions": 0, "unmeasured": row["unmeasured"] if row else None,
                          **{field: None for field in FIELDS}}
    return rows


def text(rows):
    lines = ["| 区分 | セッション | 入力 | キャッシュ読取 | キャッシュ書込 | 出力 | 合計 | 未計測のセッション |",
             "|---|--:|--:|--:|--:|--:|--:|--:|"]
    for name, row in rows.items():
        cells = [row["sessions"], *(row[field] for field in FIELDS), row["unmeasured"]]
        lines.append(f"| {LABELS[name]} | " + " | ".join(
            "未計測" if value is None else f"{value:,}" for value in cells) + " |")
    lines.append("")
    lines.append("「入力」はキャッシュを除く。未計測のセッションがある行は、計測できた分だけの合計。")
    lines.append("同じプロジェクトで同じ時間に動いた別の作業も含む。課金額や利用枠の消費率ではない。")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, action="append",
                        help="対象プロジェクトのルート（複数指定可。省略時は現在のディレクトリ）")
    parser.add_argument("--since", required=True, type=parse_time, help="例 2026-12-08T18:00")
    parser.add_argument("--until", type=parse_time, default=datetime.now(timezone.utc))
    parser.add_argument("--claude-logs", type=Path, default=Path(
        os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")) / "projects")
    parser.add_argument("--codex-logs", type=Path, default=Path(
        os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "sessions")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.since >= args.until:
        parser.error("--since は --until より前にしてください")
    try:
        rows = report([p.resolve() for p in args.project or [Path.cwd()]], args.since, args.until, args.claude_logs, args.codex_logs)
    except OSError as error:
        sys.exit(f"未計測: ログを読み込めません ({type(error).__name__})")
    print(json.dumps(rows, ensure_ascii=False) if args.json else text(rows))


if __name__ == "__main__":
    main()
