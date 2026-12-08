# ai-template

対象プロジェクトで開発エージェントに「このディレクトリを ai-template の手順で初期化して」と依頼し、このREADMEと同じ版の [環境構築手順](SETUP.md) を読ませてください。エージェントはリンク先も取得してから作業を開始します。GitHub経由で読めない場合は同じコミットのローカルコピーの両ファイルを使用し、取得元と版を報告してください。

初期化の成果物は、対象プロジェクトのSpec Kit、開発規約、検証ハーネス、検証結果、引き継ぎです。利用者が説明するアプリは、必要な環境と検証方法を選ぶための入力です。機能の実装は、初期化結果を渡し、利用者が次の開発タスクを依頼してから開始します。

導入済みのプロジェクトを新しい版にする場合は [更新手順](UPDATE.md) を、版ごとの変更は [CHANGELOG](CHANGELOG.md) を参照してください。Feature がある導入済みのプロジェクトで永続仕様を使い始める場合は、[一括移行手順](MIGRATION.md) に従ってください。

## 開発の分担

Claude Code を主担当とし、対話・仕様・設計・Git操作を担う。タスク分解、実装、レビューは Codex に任せて Claude のトークンを節約する。分担の詳細は [CLAUDE.md の雛形](skills/ai-template-setup/assets/rules/CLAUDE.md)、両者の共通規約は [AGENTS.md の雛形](skills/ai-template-setup/assets/rules/AGENTS.md) を参照。

## Skills で導入する

Node.js と npx を用意し、このリポジトリのチェックアウトで次を実行する。

```sh
npx skills add . -a claude-code -a codex -g
```

GitHub の既定ブランチにこの版が公開された後は `npx skills add Taiki2523/ai-template -a claude-code -a codex -g` で導入できる。対象プロジェクトで Claude Code を開き、`/ai-template-setup このプロジェクトにAI駆動開発環境を構築して` と依頼する。調査だけなら `/ai-template-audit`、導入後の確認は `/ai-template-verify` を使う（Codex では `/` を `$` に読み替える）。セットアップには Python 3、Git、uvx と初回の公式配布元へのアクセスが必要。Linux / WSL2 と、Claude Code・Codex 用の Spec Kit v1.4.3 を対象とする。既存構成との衝突時は報告されたパスを確認し、調整後に再実行する。CI を希望する場合は `harness/verify.sh ci` を実行する GitHub Actions の workflow を追加できる。脆弱性対応の手順は同梱の `vulnerability-response` Skill にまとめ、希望すれば `SECURITY.md`、Issue テンプレート、Dependabot の設定、依存と Secrets の検査（公開は dependency review、非公開は Gitleaks）も追加できる。CD は未対応。

配布仕様は [Codex Skills](https://developers.openai.com/codex/skills) と [Skills CLI](https://github.com/vercel-labs/skills) を参照。

セットアップは対象プロジェクトの README、AGENTS.md、CLAUDE.md に検証入口と規約を記載します。`./harness/verify.sh` は `harness/checks` に列挙した必須コマンドをルートで順番に実行します。失敗時はコマンド、終了コード、出力を表示します。`./harness/verify.sh ci` では `shared: ` と `ci: ` の行を実行します。通常実行では `shared: ` と接頭辞なしの行を実行します。対象チェックがない場合も非ゼロで終了します。

対象ルートの Git 作業ツリーは必須。未初期化なら適用時に `git init` を実行する。既存の作業ツリーは再利用し、親リポジトリ配下では作業先を確認する。検証ハーネスでルートの一致、追跡済みの未ステージ差分とステージ済み差分の `git diff --check` を確認する。

Git 運用の必須検証には Python 3.9 以上、GitHub.com の origin、認証済み gh、既定ブランチの最新コミットを含むローカル履歴が必要です。作業ブランチは `feat/station-search` などの type/topic 形式、コミット件名は `feat(search): 駅検索を追加` などの形式です。type は feat、fix、docs、style、refactor、perf、test、build、ci、chore、revert に対応します。既定ブランチ上では変更のない最新のチェックアウトのみ合格します。作業ブランチでは既定ブランチに含まれていない全コミットを検査します。

公開 GitHub リポジトリでは、既定ブランチに対して、バイパス対象のない有効な PR ruleset、または管理者にも適用する従来の PR 保護を設定します。一人開発では自分の PR を承認できないため、必須承認数は0で構いません。非公開リポジトリでは保護設定なしで第10チェックに合格します。公開範囲を確認できない場合や、公開リポジトリで保護を確認できない場合は検証失敗です。原因の調査には `python3 harness/git-policy.py changes` と `python3 harness/git-policy.py protection` を個別に実行します。

プロジェクト開始時はルートの 要件定義書.md を所定の7節で記入し、`/grilling` で壁打ちする。利用者が内容に合意した後に決定事項と合意日を記録し、`python3 harness/requirements.py` が通ってから機能仕様の作成に進む。 雛形は ai-template-setup の assets/要件定義書.md を使う。

`docs/specs/README.md` がある導入先では、完了・中止した Feature の整理に同梱の `spec-archive` Skill を使います。`python3 harness/spec-lifecycle.py` は永続仕様と Feature の整合性を検査します。

同梱の grilling は Matt Pocock 氏の MIT ライセンスのスキルです（[LICENSE](skills/ai-template-setup/assets/skills/grilling/LICENSE)）。

## トークン使用量を調べる（任意）

Claude と Codex の分担が Claude のトークン節約になっているかを確かめるためのスクリプトです。ローカルのログを読むだけで、書き込みや送信はせず、会話の内容は出力しません。通常の開発や検証には組み込まれません。

```sh
python3 ~/.claude/skills/ai-template-setup/scripts/token_usage.py --project . --since 2026-12-08T09:00
```

`--until` で終了時刻、`--json` で JSON 出力を指定します。対象は、指定したディレクトリ（配下の worktree を含む）で開始したセッションと、その子セッションです。ログに記録された応答の分だけを数えます。時刻帯を省くとローカル時刻になり、`--until` に日付だけを指定するとその日の 0 時までです。別のプロジェクトのセッションから作業した場合は、`--project` を複数指定してください。取得できない値は「未計測」と表示します。ログの形式は各ツールの内部仕様で、版が変わると未計測になることがあります。
