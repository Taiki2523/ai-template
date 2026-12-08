import importlib.util
from pathlib import Path
import tempfile
import unittest

script = Path(__file__).resolve().parents[1] / "skills/ai-template-setup/scripts/project.py"
spec = importlib.util.spec_from_file_location("project", script)
project = importlib.util.module_from_spec(spec)
spec.loader.exec_module(project)


class InstallTest(unittest.TestCase):
    def test_install_and_repeat(self):
        for existing in (False, True):
            with self.subTest(existing=existing), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                stage = root / "stage"
                for rel in project.REQUIRED:
                    (stage / rel).parent.mkdir(parents=True, exist_ok=True)
                    (stage / rel).write_text("fixture")
                if existing:
                    (root / "AGENTS.md").write_text("existing")
                    # 独自の checks があっても、初回導入なら版を記録する。
                    (root / "harness").mkdir()
                    (root / "harness/checks").write_text("true\n")
                    (root / "harness/git-policy.py").write_text("custom")
                project.run("plan", root, stage)
                self.assertFalse((root / ".specify").exists())
                project.run("apply", root, stage)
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
                # 版の記録がない導入済みの対象には、再適用で版を書き込まない。
                version.unlink()
                project.run("apply", root, stage)
                self.assertFalse(version.exists())
                project.run("verify", root)
                (root / project.REQUIRED[0]).unlink()
                with self.assertRaises(ValueError):
                    project.run("verify", root)
