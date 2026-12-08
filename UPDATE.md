# 導入済みプロジェクトの更新手順

setup を再適用しても、導入済みのファイルは上書きされません。不足するファイルと行が追加されるだけなので、変更されたファイルは次の手順で取り込みます。

## 版の付け方

- タグは `vMAJOR.MINOR.PATCH` とする。
- 1.0.0 より前は、導入先で判断が必要な手作業がある変更を MINOR、不具合修正（同梱ファイルの差し替えや数行の追記で済むものを含む）を PATCH とする。
- 版ごとの変更と導入先の作業は [CHANGELOG](CHANGELOG.md) に書く。
- リリース時は `skills/ai-template-setup/assets/harness/ai-template-version` と CHANGELOG を更新し、マージ後の `main` にタグを付ける。

## 更新する

1. 導入先の `harness/ai-template-version` で現在の版を確認する。記録は `0.1.0` の形式で、対応するタグは先頭に `v` を付けた `v0.1.0`。ファイルがない場合は v0.1.0 より前として扱う。
2. ai-template で更新先のタグを取得してチェックアウトし、Skill を入れ直す。

   ```sh
   VERSION=0.2.0  # 更新先の版
   git fetch --tags && git switch --detach "v$VERSION"
   npx skills add . -a claude-code -a codex -g
   ```

3. CHANGELOG で、現在の版より後の「導入先の作業」を確認する。
4. 導入先で作業ブランチを作り、対象ルートで `python3 <ai-template>/skills/ai-template-setup/scripts/project.py plan` を実行する。追加される内容を確認してから `apply` に替える。更新では `--record-version` を付けない。CI の workflow を追加する場合は `--ci`、`SECURITY.md`、Issue テンプレート、依存と Secrets の検査を追加する場合は `--security` を、`plan` と `apply` に付ける。

   `不足: .claude/skills/speckit-…` などで失敗する場合（Claude Code の統合がない旧構成など）は、[setup の Skill](skills/ai-template-setup/SKILL.md) の手順2で一時ディレクトリに生成し、`plan` と `apply` の両方に `--stage "$STAGE"` を付ける。
5. 変更されたファイルを手で取り込む。ai-template で次の差分を確認する。

   ```sh
   git diff v<現在の版> v<更新先の版> -- skills/ai-template-setup/assets
   ```

   版の記録がない場合は、下の表の対応先と直接比較する。

   | `assets/` のファイル | 導入先 |
   |---|---|
   | `rules/AGENTS.md`、`rules/CLAUDE.md` | `AGENTS.md`、`CLAUDE.md` |
   | `required-checks` と `harness/checks` の両方 | `harness/checks`（導入先独自の行は残して統合する） |
   | `harness/` のその他のファイル | `harness/` の同名ファイル |
   | `workflows/` | `.github/workflows/` の同名ファイル（追加した場合のみ） |
   | `security/` | `SECURITY.md`、`.github/ISSUE_TEMPLATE/vulnerability.md`、`.github/dependabot.yml`、`.github/workflows/` の同名ファイル（追加した場合のみ） |
   | `skills/<名前>/`（`SKILL.template.md` は `SKILL.md`） | `.agents/skills/<名前>/` |

   導入先で独自に変えた内容は残す。
6. `harness/ai-template-version` を更新先の版（`v` なし）にする。
7. `./harness/verify.sh` と `project.py verify` を実行し、PR を作る。

## `harness/checks` の注意

追加する行は、文字列の完全一致で判定します。

- 必須コマンドが版の間で書き換わると、`apply` は新しい行を追記し、古い行も残ります。古い行を削除してください。
- 導入先に同じ内容を確認する別の書き方の行があっても、追記されます（旧版のテンプレートの行として登録されたものを除く）。`project.py verify` はテンプレートの行がないと失敗するため、追記した行は残してください。
