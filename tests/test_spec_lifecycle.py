import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = (Path(__file__).resolve().parents[1] /
          "skills/ai-template-setup/assets/harness/spec-lifecycle.py")


class SpecLifecycleTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def write(self, path, content):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
        return target

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def check(self, code):
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPT)], cwd=self.root,
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout

    def migrate(self):
        self.git("init", "-q")
        self.write(".specify/init-options.json", '{"feature_numbering": "timestamp"}')
        self.write("docs/specs/README.md", "## 領域の一覧\n\n| 文書 | 扱う範囲 |\n|---|---|\n")

    def test_unmigrated_succeeds_without_git_or_options(self):
        self.assertIn("未移行", self.check(0))

    def test_all_checks_succeed(self):
        self.migrate()
        self.write("docs/specs/README.md", "## 領域の一覧\n| [契約](./api.md) | API |\n")
        self.write("docs/specs/api.md", "由来: 001-old")
        self.write("specs/001-open/tasks.md", "- [x] 済\n  - [ ] 残り\n")
        self.write("specs/20261208-123456-empty/tasks.md", "# タスクなし\n")
        self.write("specs/1234-planned/spec.md", "# 作業中")
        self.write("specs-archive/001-old/tasks.md", "- [X] 済\n")
        self.write("README.md", "specs/001-open/tasks.md\n[作業中](/specs/1234-planned/)\n"
                   "`specs-archive/<Feature>` と `specs-archive/`\n"
                   "docs/specs/001-missing.md と ./docs/specs/010-missing/\n"
                   "specs/not-a-feature/\n")
        self.check(0)

    def test_archive_directory_links_are_reported(self):
        self.migrate()
        self.write("docs/guide.md", "保管先は `specs-archive/` です。\n"
                   "[保管先](../specs-archive/)\n"
                   "[保管先](/specs-archive)\n")
        self.assertEqual(self.check(1).splitlines(), [
            "docs/guide.md:2: アーカイブへの参照 (../specs-archive/)",
            "docs/guide.md:3: アーカイブへの参照 (/specs-archive)",
        ])

    def test_index_decodes_local_link_destinations(self):
        self.migrate()
        self.write("docs/specs/README.md", "## 領域の一覧\n"
                   "| [アカウント](./account%20settings.md) | 設定 |\n"
                   "| `literal%20name.md` | 補足 |\n")
        self.write("docs/specs/account settings.md", "# アカウント設定")
        self.write("docs/specs/literal%20name.md", "# 補足")
        self.check(0)

    def test_references_decode_markdown_link_destinations(self):
        self.migrate()
        self.write("specs-archive/001-認証/spec.md", "# 認証")
        self.write("docs/guide.md", "[記録](../specs-archive/001-%E8%AA%8D%E8%A8%BC/spec.md)\n"
                   "[記録](<../specs-archive/001-認証/account settings.md>)\n"
                   "[保管先](<../specs%2Darchive/>)\n")
        self.write("example.py", 'archive = Path("specs-archive")\n')
        self.assertEqual(self.check(1).splitlines(), [
            "docs/guide.md:1: アーカイブへの参照 (../specs-archive/001-認証)",
            "docs/guide.md:2: アーカイブへの参照 (../specs-archive/001-認証)",
            "docs/guide.md:3: アーカイブへの参照 (../specs-archive/)",
        ])

    def test_index_accepts_angle_bracket_link_destinations(self):
        self.migrate()
        self.write("docs/specs/README.md", "## 領域の一覧\n"
                   "| [設定](<./account settings.md>) | アカウント |\n"
                   "| [認証](<./%E8%AA%8D%E8%A8%BC.md>) | ログイン |\n")
        self.write("docs/specs/account settings.md", "# アカウント設定")
        self.write("docs/specs/認証.md", "# 認証")
        self.check(0)

    def test_all_failures_reported_in_one_run(self):
        self.migrate()
        self.write(".specify/init-options.json", '{"feature_numbering": "sequential"}')
        self.write("specs/001-done/tasks.md", "- [X] 済\n1. [x] 済\n")
        self.write("specs-archive/001-done/spec.md", "# 終了")
        self.write("docs/specs/README.md", "## 領域の一覧\n| `missing.md` | 欠落 |\n")
        self.write("docs/specs/unlisted.md", "# 未掲載")
        self.write("docs/guide.md", "[記録](../specs-archive/001-done/spec.md)\n"
                   "`specs/20261208-123456-missing`\n")
        output = self.check(1)
        for diagnostic in (
            ".specify/init-options.json: feature_numbering",
            "specs/001-done/tasks.md: 全タスク",
            "docs/guide.md:1: アーカイブ",
            "docs/guide.md:2: 存在しない",
            "docs/specs/unlisted.md: docs/specs/README.md の領域一覧に未掲載",
            "docs/specs/README.md: 領域一覧に対応する文書がありません (missing.md)",
            "specs/001-done と specs-archive/001-done: Feature が二重配置",
        ):
            self.assertIn(diagnostic, output)

    def test_scan_tracked_and_unignored_untracked_text(self):
        self.migrate()
        reference = "specs-archive/001-old/spec.md"
        self.write("tracked file.txt", reference)
        self.git("add", "tracked file.txt")
        self.write(".gitignore", "/tracked file.txt\n/ignored.txt\n")
        self.write("untracked.txt", reference)
        self.write("ignored.txt", reference)
        self.write("binary.dat", reference.encode() + b"\0")
        for folder in (".agents", ".claude", ".specify", "specs-archive"):
            self.write(f"{folder}/excluded.txt", reference)
            self.git("add", f"{folder}/excluded.txt")
        output = self.check(1)
        self.assertEqual(
            [line.split(":", 1)[0] for line in output.splitlines()],
            ["tracked file.txt", "untracked.txt"],
        )

    def test_missing_and_malformed_numbering_are_reported(self):
        self.migrate()
        path = self.root / ".specify/init-options.json"
        path.unlink()
        self.assertIn(".specify/init-options.json: 採番の設定", self.check(1))
        self.write(".specify/init-options.json", "{")
        self.assertIn(".specify/init-options.json: 採番の設定", self.check(1))
