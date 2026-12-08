import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/ai-template-setup/scripts"))
import token_usage  # noqa: E402
from usage_common import parse_time  # noqa: E402

SINCE, UNTIL = parse_time("2026-01-01T10:00:00Z"), parse_time("2026-01-01T11:00:00Z")


def stamp(minute):
    return f"2026-01-01T10:{minute:02d}:00.000Z"


class TokenUsageTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.project = self.root / "app"

    def write(self, path, rows, tail=""):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("".join(json.dumps(row) + "\n" for row in rows) + tail)

    def claude(self, ident, output, cwd=None, minute=5):
        return {"type": "assistant", "cwd": str(cwd or self.project), "timestamp": stamp(minute),
                "requestId": "r" + ident, "message": {"id": ident, "content": "秘密の会話", "usage": {
                    "input_tokens": 1, "cache_read_input_tokens": 10,
                    "cache_creation_input_tokens": 100, "output_tokens": output}}}

    def meta(self, ident, cwd=None, parent=None):
        return {"type": "session_meta", "timestamp": stamp(0), "payload": {
            "id": ident, "cwd": str(cwd or self.project), "parent_thread_id": parent}}

    def count(self, minute, total, last=None):
        def usage(n):
            return {"input_tokens": 10 * n, "cached_input_tokens": 4 * n,
                    "output_tokens": n, "total_tokens": 11 * n}
        return {"type": "event_msg", "timestamp": stamp(minute), "payload": {
            "type": "token_count", "info": {"total_token_usage": usage(total),
                                            "last_token_usage": usage(total if last is None else last)}}}

    def report(self, *extra):
        return token_usage.report([self.project, *extra], SINCE, UNTIL,
                                  self.root / "claude", self.root / "codex")

    def test_parent_child_duplicates_and_unrelated_sessions(self):
        rows = [self.claude("a", 2), self.claude("a", 2), self.claude("b", 3)]
        self.write("claude/p/s1.jsonl", rows)
        self.write("claude/p/copy.jsonl", rows)  # ログの複製
        self.write("claude/p/s1/subagents/agent-1.jsonl", [self.claude("c", 7)])
        self.write("claude/q/other.jsonl", [self.claude("d", 99, cwd=self.root / "app2")])
        self.write("claude/p/old.jsonl", [self.claude("e", 99) | {"timestamp": "2025-12-31T00:00:00Z"}])
        events = [self.meta("root"), self.count(1, 1), self.count(2, 1), self.count(3, 3, 2)]
        self.write("codex/rollout-root.jsonl", events)
        self.write("codex/copy/rollout-root.jsonl", events)
        self.write("codex/rollout-child.jsonl",
                   [self.meta("child", self.root / "elsewhere", "root"), self.count(4, 2)])
        self.write("codex/rollout-other.jsonl",
                   [self.meta("other", self.root / "app2"), self.count(4, 50)])
        rows = self.report()
        self.assertEqual((rows["claude_main"]["output"], rows["claude_main"]["total"]), (5, 227))
        self.assertEqual((rows["claude_subagent"]["sessions"], rows["claude_subagent"]["output"]), (1, 7))
        self.assertEqual(rows["codex"]["sessions"], 2)
        self.assertEqual((rows["codex"]["input"], rows["codex"]["cache_read"],
                          rows["codex"]["output"], rows["codex"]["total"]), (30, 20, 5, 55))
        self.assertIsNone(rows["codex"]["cache_write"])
        both = self.report(self.root / "app2")
        self.assertEqual((both["claude_main"]["output"], both["codex"]["sessions"]), (104, 3))
        self.assertNotIn("秘密", token_usage.text(rows) + json.dumps(rows, ensure_ascii=False))

    def test_claude_selects_sessions_by_start_directory(self):
        outside = self.root / "elsewhere"
        self.write("claude/p/s1.jsonl", [self.claude("a", 2), self.claude("b", 3, cwd=outside)])
        self.write("claude/p/s1/subagents/workflows/w/agent-1.jsonl", [self.claude("c", 7, cwd=outside)])
        self.write("claude/q/s2.jsonl", [self.claude("d", 50, cwd=outside), self.claude("e", 50)])
        rows = self.report()
        self.assertEqual((rows["claude_main"]["output"], rows["claude_main"]["sessions"]), (5, 1))
        self.assertEqual(rows["claude_subagent"]["output"], 7)

    def test_claude_unknown_shape_is_unmeasured(self):
        renamed = self.claude("a", 1) | {"type": "reply"}
        self.write("claude/p/s1.jsonl", [{"type": "user", "cwd": str(self.project)}, renamed])
        no_cwd = self.claude("b", 1)
        del no_cwd["cwd"]
        name = "".join(c if c.isascii() and c.isalnum() else "-" for c in str(self.project))
        self.write(f"claude/{name}/s2.jsonl", [no_cwd])
        self.assertEqual(self.report()["claude_main"]["unmeasured"], 2)

    def test_forked_history_is_not_counted_twice(self):
        self.write("codex/rollout-root.jsonl", [self.meta("root"), self.count(1, 2), self.count(2, 5, 3)])
        child = self.meta("child", parent="root")
        child["payload"]["forked_from_id"] = "root"
        self.write("codex/rollout-child.jsonl",
                   [child, self.count(3, 2), self.count(3, 5, 3), self.count(4, 9, 4)])
        self.assertEqual(self.report()["codex"]["output"], 9)
        orphan = self.meta("orphan")
        orphan["payload"]["forked_from_id"] = "gone"
        self.write("codex/rollout-orphan.jsonl", [orphan, self.count(3, 2)])
        self.assertEqual(self.report()["codex"]["unmeasured"], 1)

    def test_only_review_parents_may_lack_usage(self):
        for ident, source in (("review", {"subagent": "review"}), ("other", {"subagent": "x"})):
            self.write(f"codex/rollout-{ident}.jsonl",
                       [self.meta(ident), {"type": "x", "timestamp": stamp(1)}])
            child = self.meta(ident + "-child", parent=ident)
            child["payload"]["source"] = source
            self.write(f"codex/rollout-{ident}-child.jsonl", [child, self.count(2, 1)])
        self.assertEqual(self.report()["codex"]["unmeasured"], 1)

    def test_window_difference_and_partial_last_line(self):
        before = self.count(0, 5) | {"timestamp": "2026-01-01T09:00:00Z"}
        self.write("codex/rollout-a.jsonl", [self.meta("a"), before, self.count(3, 8, 3)], tail='{"type"')
        self.assertEqual(self.report()["codex"]["output"], 3)

    def test_reset_inherited_unknown_and_missing_are_unmeasured(self):
        self.write("codex/rollout-reset.jsonl", [self.meta("reset"), self.count(1, 5), self.count(2, 2)])
        self.write("codex/rollout-inherit.jsonl", [self.meta("inherit"), self.count(1, 5, 1)])
        self.write("codex/rollout-unknown.jsonl", [{"kind": "new-format"}])
        self.write("codex/rollout-empty.jsonl", [self.meta("empty"), {"type": "x", "timestamp": stamp(1)}])
        broken = self.claude("a", 1)
        del broken["message"]["usage"]["output_tokens"]
        self.write("claude/p/s1.jsonl", [broken])
        rows = self.report()
        self.assertEqual(rows["codex"]["unmeasured"], 4)
        self.assertIsNone(rows["codex"]["total"])
        self.assertEqual(rows["claude_main"]["unmeasured"], 1)
        self.assertIsNone(rows["claude_main"]["total"])
        self.assertIn("未計測", token_usage.text(rows))

    def test_missing_log_directories(self):
        rows = self.report()
        self.assertTrue(all(row["total"] is None for row in rows.values()))


if __name__ == "__main__":
    unittest.main()
