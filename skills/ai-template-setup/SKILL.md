---
name: ai-template-setup
description: 対象プロジェクトに Spec Kit と、Claude Code を主担当・Codex を分担先とする AI 駆動開発規約を初期導入、または再適用する。
---
1. ai-template-audit の手順で既存構成とプロジェクト固有の規約を確認する。以降、作業ディレクトリは対象のルートとし、SCRIPT はこの Skill 同梱の scripts/project.py の絶対パスとする。
2. 新規・部分導入では一時ディレクトリ内の未作成のパスを STAGE に選び、公式 CLI を実行する。
   `uvx --from 'git+https://github.com/github/spec-kit.git@980b3d027f4bd7958c35f97f618d854b41320e3f' specify init "$STAGE" --integration codex`
   続けて STAGE をカレントディレクトリにして Claude Code 用の統合を追加する。
   `uvx --from 'git+https://github.com/github/spec-kit.git@980b3d027f4bd7958c35f97f618d854b41320e3f' specify integration install claude`
   既存導入が完全なら次のコマンドで --stage 引数を省略する。版が異なる場合は既存版を記録し、部分的な版の混在を避ける。
3. `python3 "$SCRIPT" plan --stage "$STAGE"` で追加・保持・追記対象を示す。既存規約と追記内容が衝突する場合は解消してから進む。ai-template を初めて導入する対象では `--record-version` を付ける（導入済みの対象には付けない）。計画の合意後、同じ引数で plan を apply に替えて実行する。
4. 初回導入では対象の `/speckit-constitution`（Codex では `$speckit-constitution`）を実行し、その SKILL.md に従って憲章を制定する。既存憲章は原則と改定要否を確認し、変更が必要な場合に同じ Skill で改定する。完了報告に「制定・改定・既存確認」の区分、憲章のパス・版・判断理由を記録し、構成検証だけで実行済みとしない。対象 CLAUDE.md の分担表に沿って後続の Skill を選び、各作業の引き継ぎに実行した Skill と次に使う Skill、その目的を記録する。変更後の必須チェック、未実行時の扱い、レビュー方針を記録する。レビュー方針の既定値は次のとおり。変更は PR を経由し、利用者本人が確認してマージする。他者の承認は必須にしない。マージ前に検証の成功と、実装とは別のセッションでの AI レビューを確認する。AI レビューを実行できない場合は理由を PR に記録し、利用者がマージの可否を判断する。既存の検証コマンドを AGENTS.md に明記する。
5. ai-template-verify の手順で構成とプロジェクト固有のチェックを確認する。修復は最大2回。変更パス、終了コード、未実行・残件を報告する。push、deploy、権限変更は個別の明示承認を得る。

計画には README、AGENTS.md、CLAUDE.md、同梱スキル（grilling、project-orchestrator、spec-archive、vulnerability-response）、検証入口、チェック設定を含める。.gitignore には `.codex/` と `.claude/settings.local.json` を含める。Git 初期化や .gitignore の変更が必要なら適用前に計画に含める。既存の検証入口は再利用し、追加する harness/verify.sh から呼び出す。harness/checks の各行は信頼できる必須コマンドとする。新しいハーネスでは shared: をローカルと CI、ci: を CI のみ、接頭辞なしをローカルのみに使う。既存の同名ファイルは保持し、内容と実行権限を確認する。README に要件から採用技術・今後の機能を補い、既存の説明と重複させない。憲章を記入した後に対象で ./harness/verify.sh を実行する。対象の一時コピーで失敗・ツール欠損・空設定が非ゼロとなることと、再適用で利用者の変更が保持されることを確認する。アプリの起動・テストの結果は別に報告する。CI を希望された場合は `plan` と `apply` に `--ci` を付けると `.github/workflows/harness-verify.yml` が追加される。既定ブランチ名を確認し、`shared:` と `ci:` の行が使う言語やツールの準備を workflow に書き足す。既存の CI がある場合は、重複する実行を確認してから追加する。接頭辞なしの行は CI で実行されないため、CI で実行する行には `shared:` か `ci:` を付ける。必須ファイルが `.gitignore` の対象でないことを `git check-ignore` で確認する。非公開リポジトリでは Actions の利用時間を消費することを、追加前に利用者に伝える。脆弱性の受付の雛形と、依存・Secrets の検査を希望された場合は `--security` を付ける。`dependabot.yml` には使っている ecosystem を書き足し、同じ検査をする既存の workflow があれば重複する分を削除する。非公開では Gitleaks が Actions の利用時間を消費する。公開では secret scanning、push protection、Dependabot alerts、dependency graph の状態も確認し、承認後に有効化する。無効のままの項目は未対応として報告する。憲章が変更すべてに Spec Kit を求めている場合は、脆弱性対応の例外を加えるか、脆弱性の修正でも Spec Kit を使うかを利用者に確認する。`SECURITY.md` は公開リポジトリ向けなので、非公開では削除する。公開では Private vulnerability reporting の有効化を利用者に確認する（vulnerability-response の references/settings.md。設定変更は承認後に行う）。有効にしない場合は `SECURITY.md` を削除するか、別の非公開の連絡先に書き換える。ローカル結果と GitHub 上の実行結果は区別して報告する。

対象ルートの Git 作業ツリーは必須。未初期化なら適用時に `git init` を実行する。既存の作業ツリーは再利用し、親リポジトリ配下では作業先を確認する。検証ハーネスでルートの一致、追跡済みの未ステージ差分とステージ済み差分の `git diff --check` を確認する。

Git 運用の必須検査は harness/git-policy.py の changes と protection。既存のブランチ・コミット規約とテンプレート既定値の差は計画で解消する。保護の確認は公開リポジトリで必須とする。公開範囲を確認できない、公開リポジトリで PR 必須・直接 push 制限を確認できない、リモートが未設定の場合は Git 運用未完了として理由を示す。外部権限の変更は明示承認を得る。

公開リポジトリで GitHub の保護を確認できなければ harness/github-protection.md の手動設定手順と、確認済みの対象リポジトリの Settings → Rules → Rulesets の URL を完了報告に含める。設定後の再検証コマンドと現在の未完了理由を示す。

プロジェクト開始時はルートの 要件定義書.md を所定の7節で記入し、`/grilling`（Codex では `$grilling`）で壁打ちする。利用者が内容に合意した後に決定事項と合意日を記録し、`python3 harness/requirements.py` が通ってから機能仕様の作成に進む。 雛形は ai-template-setup の assets/要件定義書.md を使う。

新規導入では Feature の採番を timestamp にする。Spec Kit が導入済みの対象への初回導入では、plan が「要対応」と表示した設定を利用者の合意後に変更する。変更するまで初期化完了にしない。specs/ に Feature がない対象には永続仕様の目次 docs/specs/README.md を置き、AGENTS.md の「仕様のライフサイクル」を適用する。

導入済みの版は harness/ai-template-version に記録する。版を上げる場合は ai-template の UPDATE.md の手順に従う。

旧版の規約が導入済みの対象では、再適用の前に差分を示して合意を得る。AGENTS.md の Spec Kit の使い分け・引き継ぎ・承認1件以上の記述は新しい「共通ルール」と CLAUDE.md に置き換える。harness/git-policy.py と harness/github-protection.md は既存版が保持されるため、同梱の assets/harness の版との差分を確認して更新する。
