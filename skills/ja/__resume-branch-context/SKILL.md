---
name: __resume-branch-context
description: 現在のブランチのPR・Issue・コミット履歴を収集し作業コンテキストを復元する
user-invocable: true
---

# resume-branch-context

現在のブランチのコンテキスト（PR・Issue・コミット履歴）を収集し、作業の現状を把握するためのスキル。

---

## 実行手順

### Step 1: 現在のブランチ名を取得

```bash
git rev-parse --abbrev-ref HEAD
```

### Step 2: PRの存在確認と詳細取得

現在のブランチに紐づくPRを確認する。

```bash
gh pr view --json number,title,body,url,state,reviews,comments
```

- PRが存在する場合: タイトル、本文、レビューコメントを取得・表示する
- PRが存在しない場合: その旨を伝え、Step 3に進む

### Step 3: Issue番号の特定

以下のソースからIssue番号の特定を試みる。**両方を並行して実行**し、結果を照合する。

#### 3a. PRの内容からの推察

PRが存在する場合、以下からIssue番号を抽出する:

- PR本文中の `#123`, `fixes #123`, `closes #123`, `resolves #123` などのパターン
- PR本文中のIssue URL (`github.com/.../issues/123`)

#### 3b. ブランチ名からの推察

1. まず、作業リポジトリ内のLLMファイルやClaude Skillファイル（`CLAUDE.md`, `SKILL.md`, `.claude/` 配下など）にブランチ名からIssue番号を解析するロジックが記載されていないか確認する
2. ロジックが見つかった場合はそれに従って解析する
3. ロジックが見つからない場合は、ブランチ名から独自に推察する（例: `feature/123-add-login` → `#123`, `issue-456/fix-bug` → `#456`）

#### 3c. 結果の照合と判定

以下のルールに従って処理する:

| PRからの結果         | ブランチ名からの結果   | アクション                                           |
| -------------------- | ---------------------- | ---------------------------------------------------- |
| 推察できた (a)       | 同じ番号 (e)           | **確認なし** — そのままIssue内容を取得               |
| 推察できた (a)       | 異なる番号 (e/g)       | **ユーザーに確認** — どちらの番号を使うか選択を促す  |
| 推察できなかった (b) | 推察できた (e/g)       | **確認なし** — ブランチ名由来の番号でIssue内容を取得 |
| 推察できた (a)       | 推察できなかった (f/h) | **確認なし** — PR由来の番号でIssue内容を取得         |
| 推察できなかった (b) | 推察できなかった (f/h) | **Issue取得はスキップ** — Issue内容の確認は行わない  |

### Step 4: Issue内容の取得

Step 3でIssue番号が確定した場合、以下の順序でIssue内容を取得する:

1. リポジトリ内のLLMファイルやSkillファイルにIssue確認先の指定があればそれに従う
2. 指定がなければ GitHub Issue から取得する:
   ```bash
   gh issue view <番号> --json number,title,body,state,comments
   ```
3. GitHub Issueでも見つからない場合はIssue内容の確認はスキップする

### Step 5: コミット履歴から作業進捗の確認

現在のブランチのコミット履歴を取得し、作業の進捗を把握する。
比較対象のベースブランチは以下の優先順位で決定する:

#### 5a. PRが存在する場合

PRのマージ先（baseブランチ）を比較対象とする。

```bash
# PRのbaseブランチを取得
gh pr view --json baseRefName --jq '.baseRefName'
# そのブランチとの差分コミットを取得
git log --oneline <baseブランチ>..HEAD
git diff --stat <baseブランチ>..HEAD
```

#### 5b. PRが存在しない場合

以下の優先順位でベースブランチを決定する:

1. **リポジトリのデフォルトブランチ** を最優先で使用する
   ```bash
   gh repo view --json defaultBranchRef --jq '.defaultBranchRef.name'
   ```
2. デフォルトブランチが取得できない場合は **`main`** を試す
3. `main` が存在しない場合は **`master`** を試す

```bash
git log --oneline <決定したベースブランチ>..HEAD
git diff --stat <決定したベースブランチ>..HEAD
```

### Step 6: コンテキストの要約と提示

収集した情報を以下の形式で整理して提示する:

```
## ブランチコンテキスト: <ブランチ名>

### PR
- PR: #<番号> <タイトル> (<状態>)
- URL: <URL>
- レビュー: <レビューの要約>

### Issue
- Issue: #<番号> <タイトル> (<状態>)
- 内容の要約

### 作業進捗
- コミット数: N件
- 主な変更内容の要約
- 変更ファイル数とその概要
```

---

## 注意事項

- `gh` コマンドが使用可能であることを前提とする
- PRやIssueが存在しない場合でも、コミット履歴からの進捗確認は必ず実行する
- ユーザーへの確認が必要な場面では、選択肢を明確に提示する
