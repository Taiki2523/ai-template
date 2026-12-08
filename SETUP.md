# 対象プロジェクトの初期化

## 作業先とヒアリング

対象ディレクトリ、既存ファイル、Git状態、利用するエージェントを確認する。利用者には、作りたいもの、実行環境、利用技術、初日から必要な検証を聞く。既に回答された項目は引き継ぐ。アプリの構想はREADMEの「今後の機能」に記録する。

次に、以下の基盤を対象ディレクトリに導入する計画を提示する。合意はこの初期化計画に対して求める。たとえばGoogle MapsとDocker Composeを使う予定なら、Docker・Composeの利用可否を確認する。駅検索、画面、外部API呼び出しの実装は後続の機能タスクに記録する。既にアプリがある場合は保持し、既存のテストを活用する。

## 1. Spec Kitを導入する

Claude Code を主担当、Codex を分担先とする。検証済み基準版はSpec Kit v1.4.3。Git・uv・Claude Code・Codexの有無を確認し、対象外の空の一時ディレクトリを選んで以下を実行する。PROJECT_STAGEは未作成の一時生成先の絶対パスとする。

~~~sh
uvx --from 'git+https://github.com/github/spec-kit.git@980b3d027f4bd7958c35f97f618d854b41320e3f' specify init "$PROJECT_STAGE" --integration codex
cd "$PROJECT_STAGE"
uvx --from 'git+https://github.com/github/spec-kit.git@980b3d027f4bd7958c35f97f618d854b41320e3f' specify integration install claude
~~~

生成された .specify/、.agents/skills/speckit-*、.claude/skills/speckit-* を対象へ取り込む。同一内容はそのままにし、既存ファイルと異なる場合は差分を示して解決する。対象で利用するエージェントの統合を選び、固定版が対応していない場合は確認する。公式生成物の取得に失敗したら理由を記録し、利用可能な権限申請や同版キャッシュを使う。生成物を取得できるまでこの工程は未完了とする。

公式のconstitution手順を使い、未実行を合格にしないこと、変更時に検証すること、レビュー方針（利用者本人が PR をマージし、実装とは別のセッションで AI レビューする）を対象のConstitutionに記入する。仕様・計画・タスク・実装・収束確認の各Skillの実ファイルと、記入済みConstitutionのパスを確認する。

`.specify/init-options.json` の `feature_numbering` を `timestamp` にし、対象に Feature がなければ skills/ai-template-setup/assets/docs/specs/README.md を `docs/specs/` に置く（導入済みの設定と既存の Feature がある対象は [更新手順](UPDATE.md) に従う）。

## 2. 検証ハーネスを作る

対象に harness/verify.sh とチェック設定を作成する。既存の同等の入口があれば再利用し、READMEにコマンドを明記する。Linux・WSL2では実行可能なShellを入口とし、設定に記載した必須コマンドをプロジェクトルートで実行する。アプリが空でも、Spec Kit生成物・記入済みConstitution・規約の整合を確認する基盤チェックを実行できるようにする。アプリの起動・テストの設定状態は基盤チェックの結果と分けて記録する。

成功時は終了0、必須チェック失敗・コマンド不足・未設定・未実行は非ゼロとする。チェック名、結果、終了コードを記録する。生の環境変数や秘密値を出力しない。Dockerが必要ならComposeの設定検査、デーモンへの接続、コンテナの実起動を区別する。機能未実装時はアプリ起動を未検証として記録する。

## 3. 規約と手順を残す

対象のAGENTS.mdには両エージェント共通の規約（変更後の検証入口、失敗時の報告方法、Git運用）を、CLAUDE.mdにはSpec Kitの手順とClaude・Codexの分担を記載する。雛形は skills/ai-template-setup/assets/rules/ を使う。同梱の grilling、project-orchestrator、spec-archive、vulnerability-response は .agents/skills/ に置き、.claude/skills/ から相対リンクする（雛形の SKILL.template.md は SKILL.md として配置する）。READMEには採用技術、セットアップの再実行方法、検証コマンド、後続の機能候補を記載する。憲章が変更すべてに Spec Kit を求めている場合は、脆弱性対応の例外を加えるか、脆弱性の修正でも Spec Kit を使うかを利用者に確認する。CIを希望された場合は `project.py` の `plan` と `apply` に `--ci` を付け、同じハーネスを呼ぶ `.github/workflows/harness-verify.yml` を追加する。既定ブランチ名を確認し、必須コマンドが使う言語やツールの準備を書き足す。既存のCIがある場合は、重複する実行を確認してから追加する。接頭辞なしの行は CI で実行されないため、CI で実行する行には `shared:` か `ci:` を付ける。ローカル結果とGitHub上の実行結果は区別する。脆弱性の受付の雛形と、依存・Secretsの検査を希望された場合は `--security` を付ける。`dependabot.yml` には使っているecosystemを書き足し、同じ検査をする既存のworkflowがあれば重複する分を削除する。非公開ではGitleaksがActionsの利用時間を消費する。公開では secret scanning、push protection、Dependabot alerts、dependency graph の状態も確認し、承認後に有効化する。無効のままの項目は未対応として報告する。`SECURITY.md` は公開リポジトリ向けのため非公開では削除し、公開ではPrivate vulnerability reportingの有効化を利用者の承認後に行う。有効にしない場合は `SECURITY.md` を削除するか、別の非公開の連絡先に書き換える。

初回導入では、取得した版の skills/ai-template-setup/assets/harness/ai-template-version を対象の harness/ に置く。導入済みの対象の版は [更新手順](UPDATE.md) で書き換える。

## 4. 受け入れ試験と引き渡し

1. 対象の実ファイルを調べ、Spec Kitの固定版・生成したSkills・Constitution・AGENTS.md・CLAUDE.md・ハーネス・設定のパスを記録する。
2. 正常な設定でハーネスを実行し、各必須チェックと終了0を確認する。
3. 一時コピーで必須チェックを意図的に失敗させ、非ゼロ終了を確認する。ツール欠損や空設定も成功扱いにならないことを確認する。
4. 同じ初期化手順を再適用した場合の差分を確認し、既存規約や利用者の変更が保存されることを確認する。
5. 作成物、実行したコマンドと結果、未検証の項目と理由を報告する。必須工程に残件があれば状態は「初期化未完了」とする。完了時は次に仕様化できる機能を一つ示し、ここで初期化を終了する。

対象ルートの Git 作業ツリーは必須。未初期化なら適用時に `git init` を実行する。既存の作業ツリーは再利用し、親リポジトリ配下では作業先を確認する。検証ハーネスでルートの一致、追跡済みの未ステージ差分とステージ済み差分の `git diff --check` を確認する。
