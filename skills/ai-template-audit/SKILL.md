---
name: ai-template-audit
description: AI 駆動開発環境の導入に先立ち、対象リポジトリの技術構成、規約、CI、Spec Kit の導入状態を調査する。
---
対象ルートで git status --short とファイル名一覧を確認する。AGENTS.md、CLAUDE.md、言語マニフェスト、ロックファイル、.github/workflows、.specify、.agents/skills、.claude/skills を調べる。README や CI の定義から既存のテスト・lint の実行方法を特定する。.gitignore の秘密ファイル除外を確認する。秘密ファイルと環境変数の値を読み出さない。構成ごとに根拠パス、保持すべき規約、不足項目を報告する。調査でファイルを変更しない。
