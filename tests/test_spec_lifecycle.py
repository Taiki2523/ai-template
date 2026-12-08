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

    def test_directory_with_only_ignored_files_is_not_a_feature(self):
        self.migrate()
        self.write(".gitignore", "__pycache__/\n")
        self.write("specs-archive/001-old/spec.md", "old\n")
        self.write("specs/001-old/__pycache__/tool.pyc", "cache")
        self.check(0)
        # 残骸のディレクトリへの参照は、存在しない Feature として扱う。
        self.write("notes.md", "specs/001-old\n")
        self.assertIn("存在しない Feature", self.check(1))
        (self.root / "notes.md").unlink()
        self.write("specs/001-old/spec.md", "new\n")
        self.assertIn("二重配置", self.check(1))

    def test_unmigrated_succeeds_without_git_or_options(self):
        self.write(".specify/feature.json", "{")
        self.assertIn("未移行", self.check(0))

    def test_feature_pointer_accepts_missing_key_and_active_directory(self):
        self.migrate()
        self.write(".specify/feature.json", "{}")
        self.check(0)
        self.write("specs/001-current/spec.md", "# 作業中")
        self.write(".specify/feature.json", '{"feature_directory": "specs/001-current"}')
        self.check(0)

    def test_feature_pointer_rejects_missing_and_archived_directories(self):
        self.migrate()
        self.write("specs-archive/001-old/spec.md", "# 終了")
        for directory, reason in (
            ("specs/001-missing", "ディレクトリが存在しません"),
            ("specs-archive/001-old", "アーカイブを指しています"),
        ):
            with self.subTest(directory=directory):
                self.write(".specify/feature.json", f'{{"feature_directory": "{directory}"}}')
                output = self.check(1)
                self.assertIn(".specify/feature.json: feature_directory", output)
                self.assertIn(reason, output)

    def test_feature_pointer_reports_malformed_json(self):
        self.migrate()
        self.write(".specify/feature.json", "{")
        self.assertIn(".specify/feature.json: JSON を読み込めません (Expecting", self.check(1))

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
            "docs/guide.md:1: アーカイブへの参照 (../specs-archive/001-認証/spec.md)",
            "docs/guide.md:2: アーカイブへの参照 (../specs-archive/001-認証/account settings.md)",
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

    def test_local_links_are_resolved_relative_to_the_source(self):
        self.migrate()
        self.write("docs/guide.md",
                   '[ローカル](specs/001-local/spec.md "タイトル")\n'
                   '[ローカル]: specs-archive/001-local/spec.md\n'
                   '[保管先](../specs/../specs-archive#一覧 "タイトル")\n'
                   "[欠落]: <../specs/%30%30%31-missing/notes (draft).md#節> 'タイトル'\n"
                   '[保管先2]: /specs-archive/001-old/spec.md (タイトル)\n'
                   '[回避](../specs-archive/../docs/guide.md)\n'
                   '[節](#specs/001-missing)\n'
                   '`specs/002-missing/spec.md`\n')
        self.assertEqual(self.check(1).splitlines(), [
            "docs/guide.md:3: アーカイブへの参照 (../specs/../specs-archive)",
            "docs/guide.md:4: 存在しない Feature への参照 (../specs/001-missing/notes (draft).md)",
            "docs/guide.md:5: アーカイブへの参照 (/specs-archive/001-old/spec.md)",
            "docs/guide.md:8: 存在しない Feature への参照 (specs/002-missing)",
        ])

    def test_external_urls_are_ignored_in_links_and_prose(self):
        self.migrate()
        self.write("README.md",
                   '[外部](https://example.test/specs/001-remote "タイトル")\n'
                   '[外部]: <//example.test/specs-archive/001-old/spec.md>\n'
                   '参照先は https://example.test/specs/001-remote です。\n'
                   '<//example.test/specs-archive/001-old/spec.md>\n'
                   '[外部2](custom:specs/001-remote)\n'
                   '比較 https://example.test/specs/001-remote と `specs/002-local`\n')
        self.assertEqual(self.check(1).splitlines(), [
            "README.md:6: 存在しない Feature への参照 (specs/002-local)",
        ])

    def test_index_checks_each_data_row(self):
        self.migrate()
        self.write("docs/specs/README.md",
                   '## 領域の一覧\n'
                   '| 文書 | 扱う範囲 |\n'
                   '| :--- | ---: |\n'
                   '| [API][api] | 有効 |\n'
                   '| [設定](/docs/specs/config.md#概要 "設定") | 有効 |\n'
                   '| 説明だけ | 無効 |\n'
                   '| [外部](//example.test/api.md) | 無効 |\n'
                   '| [別ディレクトリ](../other.md) | 無効 |\n'
                   '| [拡張子違い](./existing.txt) | 無効 |\n'
                   '| [空]() | 無効 |\n'
                   '\n[api]: <../specs/./api.md#概要> "API"\n')
        self.write("docs/specs/api.md", "# API")
        self.write("docs/specs/config.md", "# 設定")
        self.write("docs/other.md", "# 別ディレクトリ")
        self.write("docs/specs/existing.txt", "text")
        self.assertEqual(self.check(1).splitlines(), [
            f"docs/specs/README.md: 領域一覧に対応する文書がありません ({target})"
            for target in ("説明だけ", "//example.test/api.md", "../other.md", "./existing.txt", "[空]()")
        ])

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
