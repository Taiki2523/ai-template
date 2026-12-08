# 変更履歴

## 未リリース

- dependency graph が無効だと dependency review が失敗することを、設定手順に追記

### 導入先の作業

- `.agents/skills/vulnerability-response/references/settings.md` を同梱の最新版に差し替える

## v0.3.0

- `project-orchestrator`: 作業前の事前条件の確認と、小さなコマンドをまとめて実行する指針を追加
- Claude Code と Codex のトークン使用量を集計する任意のスクリプトを追加（[使い方](README.md#トークン使用量を調べる任意)）
- GitHub Actions で Git 運用の検査と `./harness/verify.sh ci` を実行する workflow の雛形を追加。`project.py` の `--ci` を指定した場合だけ配る
- 脆弱性対応の `vulnerability-response` Skill と、`AGENTS.md` の「脆弱性対応」の節を追加
- `SECURITY.md` と脆弱性の Issue テンプレートを追加。`project.py` の `--security` を指定した場合だけ配る
- `--security` で、dependency review（公開）と Gitleaks（非公開）の workflow、`dependabot.yml` も配る

### 導入先の作業

- `.agents/skills/project-orchestrator/SKILL.md` に追記の2文を取り込む
- 計測スクリプトは `ai-template-setup` Skill の同梱物で、導入先の変更は不要（Skill を入れ直す）
- `project.py apply` で `vulnerability-response` Skill を追加し、`AGENTS.md` に「脆弱性対応」の節を追記し、Spec Kit の行に脆弱性の修正の扱いを書き足す
- 憲章（`.specify/memory/constitution.md`）が変更すべてに Spec Kit を求めている場合は、脆弱性対応の例外を加えるか、脆弱性の修正でも Spec Kit を使うかを利用者に確認する。
- 任意: `project.py apply --security` で `SECURITY.md`、Issue テンプレート、検査の workflow、`dependabot.yml` を追加する。`dependabot.yml` に使っている ecosystem を書き足し、同じ検査をする既存の workflow があれば重複する分を削除する。非公開では Gitleaks が Actions の利用時間を消費する。非公開リポジトリでは `SECURITY.md` を削除する。公開リポジトリで置く場合は、Private vulnerability reporting の有効化が必要（有効にしない場合は `SECURITY.md` を削除するか、別の非公開の連絡先に書き換える）
- 任意: 検出機能の有効化とラベルの作成（Skill の `references/settings.md`）

次は CI を使う場合だけ行う。

- `project.py apply --ci` で `.github/workflows/harness-verify.yml` を追加する
- 既定ブランチが `main` でなければ直し、`harness/checks` の `shared:` と `ci:` の行が使う言語やツールの準備を書き足す
- `harness/checks` の接頭辞なしの行は CI で実行されない。CI でも実行する行に `shared:` か `ci:` を付け、`AGENTS.md` の `harness/checks` の説明にもこの区別を追記する
- `.claude/`、`.agents/`、`.specify/` の必須ファイルが `.gitignore` の対象でないことを確認する
- 同じ検査を実行する既存の workflow があれば、重複を確認する
- 非公開リポジトリでは Actions の利用時間を消費する

最後に `harness/ai-template-version` を `0.3.0` にする。

## v0.2.2

- アーカイブ後に無視ファイル（`__pycache__` など）だけが残った `specs/` のディレクトリで、検査が失敗しないようにする
- [既存 Feature の一括移行手順](MIGRATION.md) を追加

### 導入先の作業

- `harness/spec-lifecycle.py` を差し替え、`harness/ai-template-version` を `0.2.2` にする

## v0.2.1

- 移行済みプロジェクトで、`.specify/feature.json` の壊れた JSON や、存在しないディレクトリまたはアーカイブを指す `feature_directory` を検出する
- 追跡ファイルがない Feature のアーカイブ手順を追加する

### 導入先の作業

- `harness/spec-lifecycle.py` と `.agents/skills/spec-archive/SKILL.md` を同梱の最新版に差し替える
- `AGENTS.md` のアーカイブ手順に、追跡ファイルがない場合は `mv` で移して `git add` する手順を追記する
- `harness/ai-template-version` を `0.2.1` に更新する

## v0.2.0

- 仕様のライフサイクルの規約と、永続仕様の目次 `docs/specs/README.md` を追加（[設計仕様](docs/design/feature-lifecycle.md) の段階1と2）
- アーカイブ用の `spec-archive` Skill と、検査 `harness/spec-lifecycle.py` を追加
- 新規導入では Feature の採番を `timestamp` にする
- 旧版の Skill 確認の行がある `harness/checks` に、重複する行を追記しない

### 導入先の作業

- `AGENTS.md` に「仕様のライフサイクル」の節を、`CLAUDE.md` に Feature の完了の手順を追加する
- `apply` で `spec-archive` Skill、`harness/spec-lifecycle.py`、`harness/checks` の登録行が追加される。目次がない間、検査は「未移行」で成功する
- `.specify/init-options.json` の `feature_numbering` を `timestamp` にする
- Feature がない場合は `apply` で `docs/specs/README.md` が追加される。Feature がある場合は追加されない（移行手順は未提供。目次ができるまで、ライフサイクルの規約は適用されない）
- v0.1.0 の更新で追記した Skill 確認の行が旧版の行と重複していれば、削除してよい

## v0.1.0

最初の版。

- Spec Kit v1.4.3、Claude Code と Codex の分担規約、検証ハーネス、`grilling` と `project-orchestrator` を導入する
- 版の記録 `harness/ai-template-version` と [更新手順](UPDATE.md) を追加

### 導入先の作業（v0.1.0 より前に導入した場合）

- [更新手順](UPDATE.md) に従い、全ファイルを比較して取り込む
- `AGENTS.md` に旧版の Spec Kit の使い分け、引き継ぎ、承認1件以上の記述があれば、新しい「共通ルール」と `CLAUDE.md` に置き換える
- `harness/git-policy.py` と `harness/github-protection.md` を同梱の版に更新する（旧版は承認1件以上を要求するため、必須承認0の保護では検証に失敗する）
- `CLAUDE.md` の実装結果の確認に `git status --short` を加える（新規ファイルの見落とし対策）
