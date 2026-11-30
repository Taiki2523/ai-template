"""Plan, install, and verify the project foundation. Run from the target root."""
import argparse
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
REQUIRED = [Path(".specify/memory/constitution.md")] + [
    Path(f".agents/skills/speckit-{name}/SKILL.md")
    for name in SKILL_USAGE
]
RULE = "仕様・計画・タスクは Spec Kit で管理し、変更後はプロジェクトの検証を実行して結果を報告する。"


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


def run(mode, root, stage=None):
    initialize = needs_git_init(root)
    if initialize:
        if mode == "verify":
            raise ValueError("Git が未初期化です")
        print("対象ルートで git init")
    agents = safe_path(root, Path("AGENTS.md"))
    existing = agents.read_bytes() if agents.exists() else b""
    needs_rule = RULE.encode() not in existing.splitlines()
    readme = safe_path(root, Path("README.md"))
    readme_content = readme.read_bytes() if readme.exists() else b""
    entry = b"harness/verify.sh"
    instructions = "変更後は `./harness/verify.sh` を実行し、失敗したチェックと終了コードを報告する。"
    guide = "## 開発環境\n\nCodex で `$ai-template-setup` を呼ぶと再設定できます。検証は `./harness/verify.sh` で実行します。"
    additions = []
    if needs_rule:
        additions.append((agents, RULE))
    git_rule = "作業ブランチは type/topic、コミット件名は type(scope): summary（scope 省略可）とする。既定ブランチへの変更は直接 push せず、承認1件以上の PR を経由する。"
    if git_rule.encode() not in existing.splitlines():
        additions.append((agents, git_rule))
    requirements_rule = "プロジェクト開始時はルートの 要件定義書.md を所定の7節で記入し、`$grilling` で壁打ちする。利用者が内容に合意した後に決定事項と合意日を記録し、`python3 harness/requirements.py` が通ってから機能仕様の作成に進む。"
    if requirements_rule.encode() not in existing.splitlines():
        additions.append((agents, requirements_rule))
    usage = []
    for name, purpose in SKILL_USAGE.items():
        invocation = f"`$speckit-{name}`"
        if not any(line.startswith(f"- {invocation} ".encode()) for line in existing.splitlines()):
            usage.append(f"- {invocation} {purpose}")
    if usage:
        heading = "## Spec Kit スキルの使い分け"
        section = "\n".join(usage)
        if heading.encode() not in existing.splitlines():
            section = heading + "\n\n" + section
        additions.append((agents, section))
    handoff_rule = (
        "`$speckit-analyze` で実装を妨げる指摘が出たら、修正して再分析し、解消を確認する。"
        "分析完了後、対象機能の `spec.md`、`plan.md`、`tasks.md` と関連する変更を一つのコミットにまとめる。"
        "別件の変更はコミット対象から外す。コミット後は新しいチャットで `$speckit-implement` を始めることを推奨する。"
        "引き継ぎ文には、実行したスキル、ブランチ名、コミット SHA、仕様ディレクトリ、残った軽微な指摘、"
        "次に実行する `$speckit-implement` とその目的を記載し、そのまま貼れる形で提示する。"
        "利用者が希望する場合は同じチャットで続行できる。"
    )
    if handoff_rule.encode() not in existing.splitlines():
        additions.append((agents, handoff_rule))
    if entry not in existing:
        additions.append((agents, instructions))
    if entry not in readme_content:
        additions.append((readme, guide))
    assets = Path(__file__).resolve().parents[1] / "assets"
    git_checks = (assets / "git-checks").read_text().splitlines()
    checks = safe_path(root, Path("harness/checks"))
    if checks.is_file():
        configured = checks.read_text().splitlines()
    else:
        configured = []
    for command in git_checks:
        if command not in configured:
            additions.append((checks, command))
    missing = []
    requirements = safe_path(root, Path("要件定義書.md"))
    if not requirements.exists():
        missing.append((assets / requirements.name, requirements))
        print("不足: 要件定義書.md")
    for name in ("verify.sh", "checks", "git-policy.py", "github-protection.md", "requirements.py"):
        rel = Path("harness") / name
        dest = safe_path(root, rel)
        if dest.exists() and not dest.is_file():
            raise ValueError(f"配置先が競合: {rel}")
        if not dest.exists():
            missing.append((assets / rel, dest))
            print(f"不足: {rel}")
    if mode == "verify":
        if additions or missing:
            raise ValueError("README・規約・ハーネスの構成が不足")
        check(root)
        if needs_rule:
            raise ValueError("AGENTS.md の Spec Kit 手順が不足")
        print("PASS: Spec Kit と AGENTS.md の構成")
        return
    if stage:
        check(stage)
        paths = [Path(".specify")] + sorted(Path(".agents/skills", p.name)
            for p in (stage / ".agents/skills").glob("speckit-*"))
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
            with dest.open("xb") as output, source.open("rb") as data:
                shutil.copyfileobj(data, output)
            shutil.copymode(source, dest)
        for dest, content in additions:
            with dest.open("ab") as output:
                output.write((b"\n\n" if output.tell() else b"") + content.encode() + b"\n")
        check(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["plan", "apply", "verify"])
    parser.add_argument("--stage", type=Path)
    args = parser.parse_args()
    try:
        run(args.mode, Path.cwd(), args.stage)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
