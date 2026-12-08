---
name: ai-template-verify
description: Spec Kit と Claude Code・Codex 規約の導入結果を検証し、既存プロジェクトの品質チェックと未解決事項を報告する。
---
対象ルートで、インストール済み ai-template-setup に同梱された scripts/project.py を絶対パスで指定して python3 で実行し、引数に verify を渡す。setup がなければ構成検証は未実行と記録する。憲章のプレースホルダーや必須方針を確認し、既存 README・CI・AGENTS.md・CLAUDE.md で指定されたローカルのテストと lint を実行する。各コマンド、終了コード、失敗したチェック、未実行理由を記録する。出力は要約し秘密値を転記しない。必須チェックの失敗・未実行があれば未完了と報告する。

対象の ./harness/verify.sh を実行し、harness/checks のローカル対象行（接頭辞なし、または shared:）の順に結果と終了コードを対応付ける。既存プロジェクト専用の必須チェックが設定に含まれているかも確認する。

公開リポジトリで GitHub の保護を確認できなければ harness/github-protection.md の手動設定手順と、確認済みの対象リポジトリの Settings → Rules → Rulesets の URL を完了報告に含める。設定後の再検証コマンドと現在の未完了理由を示す。
