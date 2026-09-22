# .llm

Claude Code のグローバルスキルを管理するリポジトリ。
ホームディレクトリにクローンし、`~/.claude/` からシンボリックリンクを張ることで、どのプロジェクトでも共通のスキルを利用できるようにする。

A repository for managing global Claude Code skills.
Clone it to your home directory and symlink from `~/.claude/` so that shared skills are available across all projects.

## セットアップ / Setup

```bash
# 1. ホームディレクトリにクローン / Clone to home directory
cd ~
git clone <this-repo-url> .llm

# 2. ~/.claude/ にシンボリックリンクを作成（使用する言語を選択）
# Create symlink in ~/.claude/ (choose your language)
cd ~/.claude
ln -s ~/.llm/skills/ja skills   # 日本語
# ln -s ~/.llm/skills/en skills # English
```

これにより `skills/` 配下のスキルが Claude Code のグローバルスキルとして登録され、
任意のプロジェクトから `/__commit` などのスラッシュコマンドで呼び出せるようになる。

This registers the skills under `skills/` as global Claude Code skills,
making slash commands like `/__commit` available from any project.

## Skills

| スキル                    | 呼び出し                   | 説明                                                                                                                                                                                |
| ------------------------- | -------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `__commit`                | `/__commit`                | 変更内容を分析し、リポジトリの規約に従ったコミットメッセージを生成してコミットする。`push` オプションでコミット後のpushにも対応                                                     |
| `__sync-pr`               | `/__sync-pr`               | 既存PRのタイトル・本文を最新の変更内容に同期する。リポジトリのPRテンプレートやスキルを尊重し、Mermaid図表も自動生成                                                                 |
| `__resume-branch-context` | `/__resume-branch-context` | 現在のブランチのPR・Issue・コミット履歴を収集し、作業コンテキストを復元する                                                                                                         |
| `__maintain-issues`       | `/__maintain-issues`       | openなIssueを一括メンテナンス。Close候補検出・ラベル妥当性チェック・チェックボックス自動チェック・重複Issue検出を順に実行する                                                       |
| `__create-issue`          | `/__create-issue`          | ユーザーの要求を分析し、リポジトリの規約に従ってIssueを作成する。複数事項の分割提案・既存Issueとの重複チェックに対応                                                                |
| `__switch-issue`          | `/__switch-issue`          | 指定されたIssueに対応するブランチへ切り替え、作業コンテキストを準備する                                                                                                             |
| `__release`               | `/__release`               | コミット→PR作成（squash merge）→タグ採番→push/publishを一括実行するリリースワークフロー。`--tag`・`--publish` オプション対応                                                        |
| `__pr-review-loop`        | `/__pr-review-loop`        | 対象PRのDevinレビュー対応ループを自動実行。レビュー確認→修正push→スレッド返信/resolve→再レビュー・CI監視を全解消まで繰り返す                                                        |
| `__debug-compare`         | `/__debug-compare`         | 「環境Aでは動くのに環境Bでは失敗する」型の問題の比較デバッグ手順。エラーの主語の所在確認と両側での同一チェック表を強制する                                                          |
| `__work-summary`          | `/__work-summary`          | gitのコミット・PR履歴・Notionの更新から、指定期間の稼働内容を日別の表に集計する。1日の境界を6:00など任意の時刻に設定できる                                                          |
| `__resolve-issue`         | `/__resolve-issue`         | Issueの課題を分割し、PR単位で修正→初回検証→敵対的レビュー→一括修正→最終検証→squashマージを全課題完了まで順次実行。Issue番号未指定時はブランチから推察。`--auto-merge` 対応          |
| `__inspect-repo`          | `/__inspect-repo`          | リポジトリを仕様整合性・設計・可読性・根本原因・セキュリティ・動作・テスト運用の7観点で検品し、重要度順に報告する。コードは変更しない。`--scope`・`--focus`・`--create-issues` 対応 |

各スキルは `skills/ja/` (日本語) と `skills/en/` (English) の2言語で提供している。
詳細は `skills/<lang>/<スキル名>/SKILL.md` を参照。

Each skill is available in two languages: `skills/ja/` (Japanese) and `skills/en/` (English).
See `skills/<lang>/<skill-name>/SKILL.md` for details.
