#!/usr/bin/env python3
"""Check the Feature lifecycle from the project root."""

import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote


FEATURE_NAME = r"(?:[0-9]{8}-[0-9]{6}|[0-9]{3,})-[\w-]+"
FEATURE = re.compile(FEATURE_NAME)
REFERENCE = re.compile(
    rf"(?<![\w./-])(?:\.{{1,2}}/|/)*(specs(?:-archive)?)/({FEATURE_NAME})"
    r'''(?=$|[\s/`'"<>|)\]}]|[.,:;!?](?![\w-]))'''
)
MARKDOWN_LINK = re.compile(
    r"(?<!!)\[[^\]\n]*\]\(\s*(<[^>\n]*>|[^)\n]+?)\s*\)"
)
ARCHIVE_DIRECTORY = re.compile(r"(?:\.{1,2}/|/)*specs-archive/?")
TASK = re.compile(r"^\s*(?:[-+*]|\d+[.)])\s+\[([ xX])\](?=\s|$)", re.MULTILINE)
EXCLUDED = {".agents", ".claude", ".specify", "specs-archive"}


def link_destination(link):
    destination = link[1]
    if destination.startswith("<") and destination.endswith(">"):
        destination = destination[1:-1]
    if not re.match(r"(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)", destination):
        destination = unquote(destination)
    return destination


def feature_dirs(folder):
    return {
        path.name: path for path in sorted(folder.glob("*"))
        if path.is_dir() and FEATURE.fullmatch(path.name)
    }


def check_numbering():
    options = Path(".specify/init-options.json")
    try:
        settings = json.loads(options.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        yield f"{options}: 採番の設定を読み込めません ({error})"
        return
    if not isinstance(settings, dict) or settings.get("feature_numbering") != "timestamp":
        yield f"{options}: feature_numbering を timestamp にしてください"


def check_completed(active):
    for folder in active.values():
        tasks = folder / "tasks.md"
        if tasks.is_file():
            try:
                states = TASK.findall(tasks.read_text(encoding="utf-8"))
            except (OSError, UnicodeError) as error:
                yield f"{tasks}: タスクを読み込めません ({error})"
                continue
            if states and " " not in states:
                yield f"{tasks}: 全タスクが完了した Feature が specs/ に残っています"


def check_references(active):
    try:
        result = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            capture_output=True,
        )
    except OSError as error:
        yield f".: 参照の検査に Git を実行できません ({error})"
        return
    if result.returncode:
        error = result.stderr.decode(errors="replace").strip()
        yield f".: 参照の検査対象を Git から取得できません ({error})"
        return
    for entry in sorted(set(result.stdout.split(b"\0")) - {b""}):
        path = Path(os.fsdecode(entry))
        if path.parts[0] in EXCLUDED or path.is_symlink() or not path.is_file():
            continue
        try:
            data = path.read_bytes()
        except OSError as error:
            yield f"{path}: 参照の検査で読み込めません ({error})"
            continue
        if b"\0" in data:
            continue
        try:
            content = data.decode("utf-8")
        except UnicodeError:
            continue
        for number, line in enumerate(content.splitlines(), 1):
            parts = []
            start = 0
            for link in MARKDOWN_LINK.finditer(line):
                destination = link_destination(link)
                if ARCHIVE_DIRECTORY.fullmatch(destination):
                    yield f"{path}:{number}: アーカイブへの参照 ({destination})"
                parts.extend((line[start:link.start(1)], destination))
                start = link.end(1)
            parts.append(line[start:])
            for match in REFERENCE.finditer("".join(parts)):
                directory, feature = match.groups()
                if directory == "specs-archive":
                    yield f"{path}:{number}: アーカイブへの参照 ({match[0]})"
                elif feature not in active:
                    yield f"{path}:{number}: 存在しない Feature への参照 ({match[0]})"


def check_index(index):
    documents = {
        path.name for path in index.parent.glob("*.md")
        if path != index and path.is_file()
    }
    listed = set()
    in_list = False
    try:
        lines = index.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as error:
        yield f"{index}: 領域の一覧を読み込めません ({error})"
        return
    for line in lines:
        line = line.strip()
        if line.startswith("#"):
            in_list = line == "## 領域の一覧"
        if in_list and line.startswith("|"):
            cell = line.split("|", 2)[1].strip()
            link = MARKDOWN_LINK.fullmatch(cell)
            filename = (link_destination(link) if link else cell).strip("`")
            filename = filename.removeprefix("./")
            if filename.endswith(".md"):
                listed.add(filename)
    for name in sorted(documents - listed):
        yield f"{index.parent / name}: {index} の領域一覧に未掲載"
    for name in sorted(listed - documents):
        yield f"{index}: 領域一覧に対応する文書がありません ({name})"


def main():
    index = Path("docs/specs/README.md")
    if not index.is_file():
        print(f"未移行: {index} がありません")
        return 0

    active = feature_dirs(Path("specs"))
    archived = feature_dirs(Path("specs-archive"))
    failures = [
        *check_numbering(),
        *check_completed(active),
        *check_references(active),
        *check_index(index),
    ]
    for name in sorted(active.keys() & archived.keys()):
        failures.append(f"{active[name]} と {archived[name]}: Feature が二重配置されています")
    for failure in failures:
        print(failure)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
