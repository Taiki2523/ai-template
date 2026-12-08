# 変更履歴

## v0.1.0

最初の版。

- Spec Kit v1.4.3、Claude Code と Codex の分担規約、検証ハーネス、`grilling` と `project-orchestrator` を導入する
- 版の記録 `harness/ai-template-version` と [更新手順](UPDATE.md) を追加

### 導入先の作業（v0.1.0 より前に導入した場合）

- [更新手順](UPDATE.md) に従い、全ファイルを比較して取り込む
- `AGENTS.md` に旧版の Spec Kit の使い分け、引き継ぎ、承認1件以上の記述があれば、新しい「共通ルール」と `CLAUDE.md` に置き換える
- `harness/git-policy.py` と `harness/github-protection.md` を同梱の版に更新する（旧版は承認1件以上を要求するため、必須承認0の保護では検証に失敗する）
- `CLAUDE.md` の実装結果の確認に `git status --short` を加える（新規ファイルの見落とし対策）
