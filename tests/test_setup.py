import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

script = Path(__file__).resolve().parents[1] / "skills/ai-template-setup/scripts/project.py"
spec = importlib.util.spec_from_file_location("project", script)
project = importlib.util.module_from_spec(spec)
spec.loader.exec_module(project)


WORKFLOW = Path(".github/workflows/harness-verify.yml")


def make_stage(stage):
    for rel in project.REQUIRED:
        (stage / rel).parent.mkdir(parents=True, exist_ok=True)
        (stage / rel).write_text("fixture")
    (stage / ".specify/init-options.json").write_text("{}")


class InstallTest(unittest.TestCase):
    def test_ci_is_opt_in_and_keeps_existing_workflow(self):
        with tempfile.TemporaryDirectory() as temp:
            root, stage = Path(temp, "root"), Path(temp, "stage")
            root.mkdir()
            make_stage(stage)
            project.run("apply", root, stage)
            self.assertFalse((root / ".github").exists())
            project.run("plan", root, ci=True)
            self.assertFalse((root / ".github").exists())
            project.run("apply", root, ci=True)
            self.assertTrue((root / WORKFLOW).is_file())
            (root / WORKFLOW).write_text("edited")
            project.run("apply", root, ci=True)
            self.assertEqual((root / WORKFLOW).read_text(), "edited")
            project.run("verify", root)

    def test_ci_conflict_stops_before_writing(self):
        for blocked in (".github", ".github/workflows", str(WORKFLOW), "link"):
            with self.subTest(blocked=blocked), tempfile.TemporaryDirectory() as temp:
                root, stage = Path(temp, "root"), Path(temp, "stage")
                root.mkdir()
                make_stage(stage)
                if blocked == "link":
                    (root / ".github").symlink_to("elsewhere")
                elif blocked == str(WORKFLOW):
                    (root / WORKFLOW).mkdir(parents=True)
                else:
                    (root / blocked).parent.mkdir(parents=True, exist_ok=True)
                    (root / blocked).write_text("file")
                before = sorted(root.rglob("*"))
                with self.assertRaisesRegex(ValueError, "配置先が競合|リンク先"):
                    project.run("apply", root, stage, ci=True)
                self.assertEqual(sorted(root.rglob("*")), before)

    def test_security_files_are_opt_in_and_respect_existing_policy(self):
        for policy in (None, ".github/SECURITY.md", "docs/SECURITY.md", "SECURITY.md"):
            with self.subTest(policy=policy), tempfile.TemporaryDirectory() as temp:
                root, stage = Path(temp, "root"), Path(temp, "stage")
                root.mkdir()
                make_stage(stage)
                if policy:
                    (root / policy).parent.mkdir(parents=True, exist_ok=True)
                    (root / policy).write_text("own")
                project.run("apply", root, stage)
                template = root / ".github/ISSUE_TEMPLATE/vulnerability.md"
                self.assertFalse(template.exists())
                self.assertEqual((root / "SECURITY.md").exists(), policy == "SECURITY.md")
                skill = root / ".agents/skills/vulnerability-response"
                self.assertTrue((skill / "references/settings.md").is_file())
                project.run("apply", root, security=True)
                self.assertTrue(template.is_file())
                template.write_text("edited")
                project.run("apply", root, security=True)
                self.assertEqual(template.read_text(), "edited")
                self.assertEqual((root / "SECURITY.md").exists(), policy in (None, "SECURITY.md"))
                if policy:
                    self.assertEqual((root / policy).read_text(), "own")
                project.run("verify", root)

    def test_security_checks_are_added_without_duplicating_dependabot(self):
        for own in (False, True):
            with self.subTest(own=own), tempfile.TemporaryDirectory() as temp:
                root, stage = Path(temp, "root"), Path(temp, "stage")
                root.mkdir()
                make_stage(stage)
                if own:
                    (root / ".github").mkdir()
                    (root / ".github/dependabot.yaml").write_text("own")
                project.run("apply", root, stage, security=True)
                for name in ("dependency-review", "secret-scan"):
                    self.assertTrue((root / f".github/workflows/{name}.yml").is_file())
                self.assertEqual((root / ".github/dependabot.yml").exists(), not own)

    def test_installed_harness_runs_in_ci_mode(self):
        with tempfile.TemporaryDirectory() as temp:
            root, stage = Path(temp, "root"), Path(temp, "stage")
            root.mkdir()
            make_stage(stage)
            project.run("apply", root, stage, ci=True)
            requirements = root / "要件定義書.md"
            sections = [f"## {name}\n\n記入\n" for name in (
                "背景・目的", "利用者・利用場面", "対象範囲・対象外", "機能要件",
                "制約・非機能要件", "成功条件")]
            sections.append("## 未決事項・合意記録\n\n"
                            "Grillingでの決定：なし\n利用者合意日：2026-01-01\n")
            requirements.write_text("\n".join(sections))

            def verify():
                return subprocess.run(["./harness/verify.sh", "ci"], cwd=root,
                                      capture_output=True, text=True)

            passed = verify()
            self.assertEqual(passed.returncode, 0, passed.stderr)
            # 目次がある導入先では、仕様の検査が実際に走る。
            (root / "docs/specs/unlisted.md").write_text("# 未掲載\n")
            failed = verify()
            self.assertEqual(failed.returncode, 1)
            self.assertIn("spec-lifecycle.py", failed.stderr)
            self.assertIn("未掲載", failed.stderr)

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
