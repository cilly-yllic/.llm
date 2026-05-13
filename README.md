# .llm

Claude Code のグローバルスキルと開発ツール設定を管理するリポジトリ。
どのプロジェクトからでも利用できる汎用スキルを集約している。

## Skills

| スキル | 呼び出し | 説明 |
|---|---|---|
| `__commit` | `/__commit` | 変更内容を分析し、リポジトリの規約に従ったコミットメッセージを生成してコミットする。`push` オプションでコミット後のpushにも対応 |
| `__sync-pr` | `/__sync-pr` | 既存PRのタイトル・本文を最新の変更内容に同期する。リポジトリのPRテンプレートやスキルを尊重し、Mermaid図表も自動生成 |
| `__resume-branch-context` | `/__resume-branch-context` | 現在のブランチのPR・Issue・コミット履歴を収集し、作業コンテキストを復元する |

各スキルは `skills/ja/` (日本語) と `skills/en/` (English) の2言語で提供している。
詳細は `skills/<lang>/<スキル名>/SKILL.md` を参照。

## Pre-commit Hooks

[lefthook](https://github.com/evilmartians/lefthook) で pre-commit フックを管理している。

| ジョブ | 内容 |
|---|---|
| `prettier` | ステージ済みファイルを prettier でフォーマットし、修正を自動で再ステージ |
| `check-empty-staged` | prettier 適用後にステージが空になった場合、コミットを中止 |

`piped: true` により上記は直列実行される。

## Setup

```bash
npm install
npx lefthook install
```
