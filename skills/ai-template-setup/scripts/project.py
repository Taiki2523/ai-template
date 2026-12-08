"""Plan, install, and verify the project foundation. Run from the target root."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import subprocess

PIN = "980b3d027f4bd7958c35f97f618d854b41320e3f"
SKILL_USAGE = {
    "constitution": "初回セットアップで憲章を制定する。原則・レビュー方針を改定するときも使う。",
    "specify": "機能要求を仕様と受け入れ条件にまとめる。",
    "clarify": "仕様に重要な曖昧さがあれば計画前に質問し、回答を仕様へ反映する。",
    "checklist": "要件の抜けや曖昧さを点検する必要があれば、観点別のチェックリストを作る。",
    "plan": "合意した仕様から技術設計と実装計画を作る。",
    "tasks": "設計を依存順に実行できるタスクへ分解する。",
    "analyze": "タスク作成後、実装前に仕様・計画・タスクの矛盾や漏れを調べる。",
    "implement": "tasks.md に沿って実装と検証を進める。",
    "converge": "実装後に仕様・計画・タスクと照合し、残作業を tasks.md に追加する。",
}
AGENTS = (".agents", ".claude")
BUNDLED = ("grilling", "project-orchestrator", "spec-archive", "vulnerability-response")
# 希望された場合だけ配るファイル: 配置先と assets 内の元
CI_FILES = {".github/workflows/harness-verify.yml": "workflows/harness-verify.yml"}
SECURITY_FILES = {"SECURITY.md": "security/SECURITY.md",
                  ".github/ISSUE_TEMPLATE/vulnerability.md": "security/vulnerability.md",
                  ".github/workflows/dependency-review.yml": "security/dependency-review.yml",
                  ".github/workflows/secret-scan.yml": "security/secret-scan.yml",
                  ".github/dependabot.yml": "security/dependabot.yml"}
# GitHub が同じ役割で読む別の場所。いずれかがあれば重ねて置かない。
ALTERNATIVES = {"SECURITY.md": (".github/SECURITY.md", "docs/SECURITY.md"),
                ".github/dependabot.yml": (".github/dependabot.yaml",)}
REQUIRED = [Path(".specify/memory/constitution.md")] + [
    Path(f"{agent}/skills/speckit-{name}/SKILL.md")
    for agent in AGENTS
    for name in ("constitution", "specify", "clarify", "checklist", "plan",
                 "tasks", "analyze", "implement", "converge")
]
# (ファイル, 既にあれば追記しない行, assets/rules の雛形を使うか)
RULES = (("AGENTS.md", "# 共通ルール"), ("CLAUDE.md", "# Claude の進め方"))

# 同じ内容を確認する旧版の行があれば、テンプレートの行を追記しない。
COVERED_BY = {
    'shared: for skill in constitution specify plan tasks implement; do test -s ".claude/skills/speckit-$skill/SKILL.md" || exit 1; done':
    'shared: for skill in constitution specify plan tasks implement; do test -s ".agents/skills/speckit-$skill/SKILL.md" && test -s ".claude/skills/speckit-$skill/SKILL.md" || exit 1; done',
}

def safe_path(root, rel):
    path = root
    for part in rel.parts:
        path /= part
        if path.is_symlink():
            raise ValueError(f"リンク先を確認してください: {rel}")
    return path


def check(root):
    for rel in REQUIRED:
        path = safe_path(root, rel)
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"不足: {rel}")


def needs_git_init(root):
    probe = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=root,
                           capture_output=True, text=True)
    if probe.returncode == 0:
        if Path(probe.stdout.rstrip("\n")).resolve() != root.resolve():
            raise ValueError("対象は親リポジトリ内です。作業ツリーのルートを指定してください")
        return False
    bare = subprocess.run(["git", "rev-parse", "--is-bare-repository"], cwd=root,
                          capture_output=True, text=True)
    if (root / ".git").exists() or (root / ".git").is_symlink() or bare.returncode == 0:
        raise ValueError("Git 作業ツリーを確認できません")
    return True


def run(mode, root, stage=None, record_version=False, ci=False, security=False):
    initialize = needs_git_init(root)
    if initialize:
        if mode == "verify":
            raise ValueError("Git が未初期化です")
        print("対象ルートで git init")
    assets = Path(__file__).resolve().parents[1] / "assets"
    additions = []
    for name, marker in RULES:
        dest = safe_path(root, Path(name))
        existing = dest.read_text().splitlines() if dest.exists() else []
        template = (assets / "rules" / name).read_text().rstrip("\n")
        if marker not in existing:
            # 読み込み行が既にある CLAUDE.md には重ねて書かない。
            if "@AGENTS.md" in existing:
                template = template.removeprefix("@AGENTS.md\n\n")
            additions.append((dest, template))
        elif name == "CLAUDE.md" and "@AGENTS.md" not in existing:
            additions.append((dest, "@AGENTS.md"))
    readme = safe_path(root, Path("README.md"))
    if not readme.exists() or "harness/verify.sh" not in readme.read_text():
        additions.append((readme, "## 開発環境\n\nClaude Code で `/ai-template-setup`（Codex では `$ai-template-setup`）を呼ぶと再設定できます。検証は `./harness/verify.sh` で実行します。"))
    checks = safe_path(root, Path("harness/checks"))
    configured = checks.read_text().splitlines() if checks.is_file() else []
    commands = [c for c in (assets / "required-checks").read_text().splitlines()
                if c not in configured and COVERED_BY.get(c) not in configured]
    if commands:
        additions.append((checks, "\n".join(commands)))
    missing = []
    links = []
    requirements = safe_path(root, Path("要件定義書.md"))
    if not requirements.exists():
        missing.append((assets / requirements.name, requirements))
        print("不足: 要件定義書.md")
    for name in ("verify.sh", "checks", "git-policy.py", "github-protection.md",
                 "requirements.py", "spec-lifecycle.py"):
        rel = Path("harness") / name
        dest = safe_path(root, rel)
        if dest.exists() and not dest.is_file():
            raise ValueError(f"配置先が競合: {rel}")
        if not dest.exists():
            missing.append((assets / rel, dest))
            print(f"不足: {rel}")
    # 版の記録は初回導入で明示した場合だけ置く。更新時は UPDATE.md の手順で書き換える。
    if record_version:
        rel = Path("harness/ai-template-version")
        dest = safe_path(root, rel)
        if dest.exists() and not dest.is_file():
            raise ValueError(f"配置先が競合: {rel}")
        if not dest.exists():
            missing.append((assets / rel, dest))
            print(f"不足: {rel}")
    # Feature がある対象は移行が必要なため、永続仕様の目次を置かない。
    index = Path("docs/specs/README.md")
    # リンクされた specs/ は辿らず、手動の移行が必要な既存構成として扱う。
    specs = root / "specs"
    if not specs.is_symlink() and not any(p.is_dir() for p in specs.glob("*")) and not safe_path(root, index).is_file():
        # 途中まで適用して失敗しないよう、書き込む前に競合を調べる。
        for rel in (index, *index.parents):
            path = safe_path(root, rel)
            if path.exists() and (rel == index or not path.is_dir()):
                raise ValueError(f"配置先が競合: {rel}")
        missing.append((assets / index, root / index))
        print(f"不足: {index}")
    # 任意の配布物は希望された場合だけ置く。既存のファイルは保持する。
    optional = {**(CI_FILES if ci else {}), **(SECURITY_FILES if security else {})}
    for name, origin in optional.items():
        rel = Path(name)
        if any((root / other).is_file() for other in ALTERNATIVES.get(name, ())):
            continue
        for part in (rel, *rel.parents):
            path = safe_path(root, part)
            if path.exists() and (not path.is_file() if part == rel else not path.is_dir()):
                raise ValueError(f"配置先が競合: {part}")
        if not (root / rel).exists():
            missing.append((assets / origin, root / rel))
            print(f"不足: {rel}")
    options = safe_path(root, Path(".specify/init-options.json"))
    if options.is_file():
        timestamp = json.loads(options.read_text()).get("feature_numbering") == "timestamp"
    else:
        # --stage から生成する設定は、apply で timestamp にする。
        timestamp = bool(stage) and (stage / ".specify/init-options.json").is_file()
    if record_version and not timestamp:
        print("要対応: .specify/init-options.json の feature_numbering を timestamp にする")
    for skill in BUNDLED:
        source_dir = assets / "skills" / skill
        base = Path(".agents/skills") / skill
        # 導入済みのスキルは利用者の版を保持し、ファイルを混ぜない。
        if not safe_path(root, base / "SKILL.md").is_file():
            for source in sorted(p for p in source_dir.rglob("*") if p.is_file()):
                inner = source.relative_to(source_dir)
                if inner.name == "SKILL.template.md":
                    inner = inner.with_name("SKILL.md")
                dest = safe_path(root, base / inner)
                if not dest.exists():
                    missing.append((source, dest))
                    print(f"追加: {base / inner}")
        link = safe_path(root, Path(".claude/skills")) / skill
        target = Path("../../.agents/skills") / skill
        if link.is_symlink():
            if Path(os.readlink(link)) != target:
                raise ValueError(f"配置先が競合: .claude/skills/{skill}")
        elif not link.exists():
            links.append((link, target))
            print(f"リンク: .claude/skills/{skill} -> {target}")
        elif not (link / "SKILL.md").is_file():
            raise ValueError(f"配置先が競合: .claude/skills/{skill}")
    if mode == "verify":
        if additions or missing or links:
            raise ValueError("README・規約・ハーネスの構成が不足")
        if safe_path(root, index).is_file():
            agents = safe_path(root, Path("AGENTS.md")).read_text().splitlines()
            if "## 仕様のライフサイクル" not in agents:
                raise ValueError("AGENTS.md に「仕様のライフサイクル」を追加してください (CHANGELOG の導入先の作業)")
        check(root)
        print("PASS: Spec Kit と Claude Code・Codex の構成")
        return
    if stage:
        check(stage)
        paths = [Path(".specify")] + [Path(agent, "skills", p.name)
            for agent in AGENTS
            for p in sorted((stage / agent / "skills").glob("speckit-*"))]
        for base in paths:
            for source in sorted((stage / base).rglob("*")):
                rel = source.relative_to(stage)
                safe_path(stage, rel)
                dest = safe_path(root, rel)
                if source.is_dir():
                    if dest.exists() and not dest.is_dir():
                        raise ValueError(f"配置先が競合: {rel}")
                elif dest.exists():
                    if not dest.is_file():
                        raise ValueError(f"配置先が競合: {rel}")
                    if dest.read_bytes() != source.read_bytes():
                        print(f"既存内容を保持: {rel}")
                else:
                    missing.append((source, dest))
                    print(f"追加: {rel}")
                    if rel == Path(".specify/init-options.json"):
                        if not isinstance(json.loads(source.read_text()), dict):
                            raise ValueError(f"設定の形式が不正: {rel}")
                        print("変更: 追加する init-options.json の feature_numbering は timestamp にする")
    else:
        check(root)
    for dest, content in additions:
        print(f"{dest.name} に追記:", content)
    if mode == "apply":
        if initialize:
            subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
            if needs_git_init(root):
                raise ValueError("git init 後に作業ツリーを確認できません")
        for source, dest in missing:
            dest.parent.mkdir(parents=True, exist_ok=True)
            data = source.read_bytes()
            # 新しく生成する設定だけ、採番を timestamp にする。
            if dest == root / ".specify/init-options.json":
                options = json.loads(data)
                options["feature_numbering"] = "timestamp"
                data = (json.dumps(options, indent=2) + "\n").encode()
            with dest.open("xb") as output:
                output.write(data)
            shutil.copymode(source, dest)
        for link, target in links:
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(target, target_is_directory=True)
        for dest, content in additions:
            with dest.open("ab") as output:
                output.write((b"\n\n" if output.tell() else b"") + content.encode() + b"\n")
        check(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["plan", "apply", "verify"])
    parser.add_argument("--stage", type=Path)
    parser.add_argument("--record-version", action="store_true", help="初回導入で版を記録する")
    parser.add_argument("--ci", action="store_true", help="GitHub Actions の workflow を追加する")
    parser.add_argument("--security", action="store_true", help="SECURITY.md、Issue テンプレート、依存と Secrets の検査を追加する")
    args = parser.parse_args()
    try:
        run(args.mode, Path.cwd(), args.stage, args.record_version, args.ci, args.security)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
