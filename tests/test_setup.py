import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

script = Path(__file__).resolve().parents[1] / "skills/ai-template-setup/scripts/project.py"
spec = importlib.util.spec_from_file_location("project", script)
project = importlib.util.module_from_spec(spec)
spec.loader.exec_module(project)


class InstallTest(unittest.TestCase):
    def test_blocked_index_stops_before_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "docs").write_text("file")
            with self.assertRaisesRegex(ValueError, "配置先が競合: docs"):
                project.run("apply", root)
            self.assertEqual([p.name for p in root.iterdir()], ["docs"])

    def test_invalid_options_and_linked_specs(self):
        with tempfile.TemporaryDirectory() as temp:
            root, stage = Path(temp, "root"), Path(temp, "stage")
            root.mkdir()
            for rel in project.REQUIRED:
                (stage / rel).parent.mkdir(parents=True, exist_ok=True)
                (stage / rel).write_text("fixture")
            options = stage / ".specify/init-options.json"
            for invalid in ("{", "[]"):
                options.write_text(invalid)
                with self.assertRaises(ValueError):
                    project.run("apply", root, stage)
                self.assertEqual(list(root.iterdir()), [])
            options.write_text("{}")
            Path(temp, "elsewhere").mkdir()
            (root / "specs").symlink_to(Path(temp, "elsewhere"))
            project.run("apply", root, stage)
            self.assertFalse((root / "docs/specs").exists())
            project.run("verify", root)

    def test_install_and_repeat(self):
        for existing in (False, True):
            with self.subTest(existing=existing), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                stage = root / "stage"
                for rel in project.REQUIRED:
                    (stage / rel).parent.mkdir(parents=True, exist_ok=True)
                    (stage / rel).write_text("fixture")
                options = Path(".specify/init-options.json")
                (stage / options).write_text('{"feature_numbering": "sequential"}')
                if existing:
                    (root / "specs/001-old").mkdir(parents=True)
                    (root / options).parent.mkdir(parents=True)
                    (root / options).write_text('{"feature_numbering": "sequential"}')
                    (root / "harness").mkdir()
                    (root / "harness/checks").write_text("\n".join(project.COVERED_BY.values()) + "\n")
                    (root / "AGENTS.md").write_text("existing")
                project.run("plan", root, stage)
                self.assertFalse((root / ".specify/memory").exists())
                project.run("apply", root, stage, record_version=True)
                numbering = json.loads((root / options).read_text())["feature_numbering"]
                self.assertEqual(numbering, "sequential" if existing else "timestamp")
                self.assertEqual((root / "docs/specs/README.md").is_file(), not existing)
                added = (root / "harness/checks").read_text()
                self.assertTrue((root / "harness/spec-lifecycle.py").is_file())
                self.assertIn("shared: python3 harness/spec-lifecycle.py", added.splitlines())
                for line in project.COVERED_BY:
                    self.assertEqual(line in added.splitlines(), not existing)
                rules = (root / "AGENTS.md").read_bytes()
                version = root / "harness/ai-template-version"
                self.assertTrue(version.is_file())
                if existing:
                    self.assertTrue(rules.startswith(b"existing\n"))
                claude = (root / "CLAUDE.md").read_text()
                self.assertTrue(claude.startswith("@AGENTS.md\n"))
                for skill in project.BUNDLED:
                    self.assertTrue((root / ".claude/skills" / skill).is_symlink())
                    self.assertTrue((root / ".claude/skills" / skill / "SKILL.md").is_file())
                checks = (root / "harness/checks").read_bytes()
                (root / "CLAUDE.md").write_text(claude + "利用者の追記\n")
                project.run("apply", root, stage)
                self.assertEqual((root / "AGENTS.md").read_bytes(), rules)
                self.assertEqual((root / "harness/checks").read_bytes(), checks)
                self.assertEqual((root / "CLAUDE.md").read_text(), claude + "利用者の追記\n")
                project.run("verify", root)
                if not existing:
                    full = (root / "AGENTS.md").read_text()
                    (root / "AGENTS.md").write_text(full.replace("## 仕様のライフサイクル", ""))
                    with self.assertRaisesRegex(ValueError, "仕様のライフサイクル"):
                        project.run("verify", root)
                    (root / "AGENTS.md").write_text(full)
                # 指定がなければ、再適用で版を書き込まない。
                version.unlink()
                project.run("apply", root, stage)
                self.assertFalse(version.exists())
                project.run("verify", root)
                (root / project.REQUIRED[0]).unlink()
                with self.assertRaises(ValueError):
                    project.run("verify", root)
