---
name: __pr-review-loop
description: 対象 PR の Devin レビュー対応ループを自動で回す。Devin セッションページを直接監視 → レビュー確認 → 要対応/対応不要の振り分け → 修正 push → スレッド個別返信 + Devin 上で resolve → 次ラウンド監視（初回 3 分 → 以降 30 秒間隔）→ CI 監視・エラー対応、を全レビュー・全 CI が解消するまで繰り返し、完了したら報告して指示を仰ぐ。
---

# pr-review-loop

対象 PR に対して「Devin レビューの確認 → 対応 → 返信/resolve → 再レビュー待ち → CI 確認」のループを、
すべてのレビューと CI エラーが解消するまで自動で回すスキル。

**Devin の進行状況・findings・resolve 操作は、PR にリンクされている Devin セッションページ
（`https://app.devin.ai/review/{owner}/{repo}/pull/{PR番号}`。PR 本文/コメントの
「Open in Devin Review」バッジのリンク先）をブラウザで直接開いて行う。**

---

## 実行先リポジトリのルールとの優先関係

本スキルの記述（返信フォーマット、コミット規約、push 方針、マージ戦略、監視間隔など）と、
実行先リポジトリの LLM ファイル・スキル・ドキュメント・規約が衝突した場合は、
**常に実行先リポジトリ側のルールを優先する**。

- リポジトリが独自のコミット/PR スキルを持つ → コミットは `__commit`、PR 本文更新は `__sync-pr` の規約に従う
- レビュー返信の方針（まとめコメント禁止・スレッド個別返信など）が定められている → そちらに従う
- 自動マージの可否・マージ戦略（squash 等）が定められている → そちらに従う

判断に迷う場合は、独断で進めずユーザーに確認する。

---

## 引数とオプション

```
/__pr-review-loop [PR番号] [--auto-merge] [--max-rounds N]
```

- `PR番号` — 省略時は現在のブランチに紐づく open PR を `gh pr view --json number` で特定する
- `--auto-merge` — 全レビュー・CI 解消後にユーザー確認なしで squash merge まで行う（省略時は報告して指示を仰ぐ）
- `--max-rounds N` — レビューラウンドの上限（既定 10）。上限到達時は状況を報告して停止する

---

## 前提: ブラウザアクセス

- Devin セッションページは認証付きのため、**claude-in-chrome（ユーザーの Chrome セッション）で開く**。
  スキル開始時に claude-in-chrome スキルを起動してから `mcp__claude-in-chrome__*` ツールを使うこと
- ページで確認・操作するもの:
  - **進行状況**: レビューが実行中（in progress）か完了か
  - **findings 一覧**: 各指摘の内容と状態（open / resolved）
  - **resolve 操作**: 対応不要と判断した指摘を Devin ページ上で resolve にする
- **フォールバック**: ブラウザが使えない場合は**スキル開始時にその制約を明示**し、
  ラウンド完了の判定は PR 上の `devin-ai-integration[bot]` の投稿で代替する。ただし
  **PR コメントだけでは Flags / Informational を見落とす**ため、各ラウンド完了時に
  ユーザーへ「セッションページの内容（スクリーンショット or 貼り付け）」を依頼して
  全量を確認すること。依頼せずにループを完了扱いにしない。
  resolve 操作は GraphQL の `resolveReviewThread`（Step 4 参照）で CLI から実行できる
  （GitHub スレッドの resolve 状態は Devin 側と同期する）
- **重要: PR コメントは findings の全量ではない**（実証済み）。Bug 級は PR に投稿されるが、
  Flags（Investigate）や Informational は**セッションページにしか存在しないことがある**。
  したがって findings の一次ソースは常にセッションページであり、PR コメントは返信先として使う

---

## 実行手順

### Step 0: 対象 PR の特定と状態把握

```bash
gh pr view [<PR番号>] --json number,title,headRefName,baseRefName,url,state
```

- PR が open でなければ報告して終了する
- 対象ブランチへ checkout していなければ切り替える（未コミット変更がある場合は扱いをユーザーに確認）
- Devin セッションページ（`https://app.devin.ai/review/{owner}/{repo}/pull/<PR番号>`）をブラウザで開く

### Step 1: Devin セッションページでレビュー状況を確認

- **実行中**なら Step 6 の監視（初回 3 分 → 以降 30 秒間隔）で完了を待つ
- **完了**なら findings 一覧から未解決（open）の指摘を洗い出す
- 併せて PR 側の未返信スレッドも抽出し、返信対象の対応付けに使う:

```bash
gh api repos/{owner}/{repo}/pulls/<PR番号>/comments --paginate \
  --jq '.[] | {id, root: (.in_reply_to_id // .id), user: .user.login, created: .created_at, resolved: (.body | startswith("✅"))}' |
  jq -s -r 'group_by(.root) | map({root: .[0].root, last: (sort_by(.created) | last)}) |
    map(select(.last.user != "<自分のGitHubアカウント>" and (.last.resolved | not))) | .[].root'
```

未解決 findings が 0 件なら Step 7（CI 確認）へ。
スレッド本文は `gh api repos/{owner}/{repo}/pulls/comments/<id>` で取得する
（`pulls/<PR番号>/comments/<id>` ではない点に注意。バッジ HTML 等は除去して読む）。

### Step 2: 指摘の振り分け

各指摘を以下に分類する（Devin の絵文字が目安: 🔴🟡 = バグ/規約違反、🔍 = 検証依頼、📝 = Info）:

- **要対応**: 実バグ・規約違反・提案が妥当なもの → Step 3
- **対応不要（見送り）**: 既存挙動との整合・意図的な設計・スコープ外 → Step 4
- **検証依頼（🔍）**: 実際に動かして確認し、結果を返信する（憶測で返信しない）
- **判断がユーザーに属するもの**（作者の意図確認が必要な変更など）: ユーザーに確認してから進める

suggestion ブロックがある場合も鵜呑みにせず妥当性を検証する（誤った suggestion の実例あり）。

### Step 3: 修正の実施

- 修正はレビュー対応の範囲に限定する（差分最小）
- 修正には対応するテストを追加・更新する（リポジトリのテスト配置規約に従う）
- typecheck / 対象プロジェクトの test / lint をローカルで通す

### Step 4: 対応不要の指摘の処理

- PR の該当スレッドに**見送り理由を返信**する（フォーマットは Step 5）
- 該当スレッドを **resolve にする**。GitHub のレビュースレッド resolve は GraphQL で CLI から実行でき、
  Devin 側の resolve 状態と同期する（無言 resolve はしない。必ず理由返信とセット）:

```bash
# 未 resolve スレッド ID の列挙
gh api graphql -f query='query($owner:String!,$repo:String!,$pr:Int!){repository(owner:$owner,name:$repo){pullRequest(number:$pr){reviewThreads(first:100){nodes{id isResolved comments(first:1){nodes{databaseId}}}}}}}' -f owner={owner} -f repo={repo} -F pr=<PR番号>
# 見送り確定スレッドの resolve
gh api graphql -f query='mutation($tid:ID!){resolveReviewThread(input:{threadId:$tid}){thread{isResolved}}}' -f tid=<thread id>
```

- **PR にスレッドが無い finding（ページ限定の Flags / Informational）**は返信先が無いため、
  対応内容を報告に明記し、ページ上の resolve はユーザーに依頼する（ブラウザがあれば自分で行う）

### Step 5: push とスレッドへの個別返信

- コミットは `__commit` スキルの規約に従う（対象ファイルのみステージ。並行作業の混入に注意）
- `git push`（force push はしない）。push により Devin の次ラウンドと CI が自動で走り始める
- **まとめコメントは作らない**。各スレッドに個別返信する:

```bash
gh api -X POST repos/{owner}/{repo}/pulls/<PR番号>/comments/<スレッドroot_id>/replies -F body=@<返信ファイル>
```

返信フォーマット（1〜3 文で簡潔に）:

- 対応済み: `対応済み（<commit hash>）: <何をどう修正したか。テスト追加の有無>`
- 見送り: `見送り: <理由。既存整合・設計意図・スコープ外など>`
- 検証結果: `実測済み: <確認手順と結果>`
- 確認中: `確認中: <ユーザーに確認する事項>`（確認が取れたら追記返信する）

コミット hash が push 後に変わる操作（rebase 等）をした場合は訂正の追記返信をする。

### Step 6: 次ラウンドの監視（初回 3 分 → 以降 30 秒間隔・合計最大 30 分）

push 後、**初回は 3 分待ってから** Devin セッションページを再読み込みしてレビュー状況を確認し、
まだ実行中なら**以降は 30 秒間隔**で完了まで再チェックする（解析完了直後の待ちぼうけを
最小化する。待機はバックグラウンド `sleep 180` / `sleep 30` で行い、ユーザー入力を
ブロックしない。1 回の監視は合計最大 30 分。超過したら状況を報告して指示を仰ぐ）。

- **各待機の開始時に「次回確認予定時刻」を表示する**（例: `次回確認: 14:23:45（3 分後）` /
  `次回確認: 14:24:15（30 秒後）`。監視ログとユーザーへの途中報告の両方に含める。
  macOS は `date -v+3M +%H:%M:%S` / `date -v+30S +%H:%M:%S`、
  Linux は `date -d '+3 min' +%H:%M:%S` / `date -d '+30 sec' +%H:%M:%S`）
- 30 秒間隔のフェーズでは、毎回のユーザー向け途中報告は省略してよい（状態が変わったときのみ報告）
- レビューが完了したら Step 1 に戻り、新しい指摘が付いていないか確認する
  （新規指摘があれば Step 2 → 3 の処理に戻る）
- 新規指摘が無ければレビュー完了とみなし Step 7 へ
- `--max-rounds` 到達、または同一指摘の堂々巡り（同じ指摘が 2 回見送り→再指摘される等）を検知したら、
  状況を整理してユーザーに判断を仰ぐ

### Step 7: CI の確認

```bash
gh pr checks <PR番号>
```

- 実行中の run は `gh run watch <run-id> --exit-status` をバックグラウンドで監視する
- **成功**: Step 8 へ（レビューの新着が無いことを Devin ページで最終確認する）
- **失敗**: `gh run view <run-id> --log-failed` で原因を究明する。ログが CI 外部にある場合
  （例: App Hosting の Cloud Build）はリンク先のログも取得する。修正 → ローカル検証 →
  コミット → push し、**Step 7 の CI 監視に戻る**（push で Devin も再度走るため、
  CI 成功後に Step 1 の確認も再度行う）

### Step 8: 完了判定と報告

以下がすべて満たされたら完了:

- Devin セッションページ上の findings がすべて resolved（レビューが完了状態で新規指摘なし）
- PR の未返信スレッド 0 件（全指摘が「対応済み返信」「見送り返信 + resolve」のいずれか）
- **「対応済み」返信したスレッドすべてに Devin の ✅ Resolved が付いている**（case 3 検知）
- CI が all green

#### case 3（対応したのに解消扱いされない）の検知

「修正したつもりだが Devin が resolve しない」ケースは 3 通りの現れ方をする:

- 同スレッドへの反論追記 / 新規指摘としての再提起 → 通常の未返信スレッド抽出で検知できる
- **沈黙（✅ も反論も付かない）** → 未返信抽出では検知できないため、以下で明示的に洗い出す:

```bash
gh api repos/{owner}/{repo}/pulls/<PR番号>/comments --paginate   --jq '.[] | {id, root: (.in_reply_to_id // .id), user: .user.login, body: .body[0:20], resolved: (.body | startswith("✅"))}' |
  jq -s 'group_by(.root) | map(select(
    (any(.[]; .user == "<自分のアカウント>" and (.body | startswith("対応済み")))) and
    ((any(.[]; .resolved)) | not))) | map(.[0].id)'
```

ヒットしたスレッドは「疑い」であり、以下のいずれかに振り分けて処理する:

1. **真の case 3**（次ラウンドが走ったのに ✅ が付かない）→ 修正内容を自分で再検証し、
   不足があれば追加修正、十分なら Devin ページの該当 finding を確認して手動 resolve
   （またはユーザーに報告して判断を仰ぐ）
2. **実質見送り**（「対応済み」返信後に方針転換・訂正したもの）→ 見送りとして扱い、
   手動 resolve 対象一覧へ
3. **検証ラウンド未実施**（最終ラウンドの修正直後にマージ等でレビューが打ち切られた）→
   修正をローカルで再検証済みなら完了扱いにし、報告に明記する

完了したらスキル実行者に以下を報告し、**次の指示を仰ぐ**:

- 対応サマリ（対応済み N 件 / 見送り N 件と主な内容、追加コミット一覧）
- CI の最終状態
- 見送り・説明のみで対応したスレッドがすべて resolve 済みであることを確認する
  （Devin はコード修正を検証できた指摘しか自動 resolve しない。返信のみの ANALYSIS は
  Step 4 の GraphQL で自分で resolve する。未 resolve の残数は
  `reviewThreads(...){nodes{isResolved}}` の集計で確認できる）
- `--auto-merge` 指定など事前のマージ指示がある場合のみ、報告後にリポジトリのマージ戦略
  （既定: squash merge）でマージまで行う

---

## 注意事項

- レビュー返信は必ずスレッド個別返信。PR へのまとめコメントは投稿しない
- 見送りには必ず理由を書く（「対応しません」だけの返信はしない）。resolve は理由返信とセットで行う
- 🔍（検証依頼）には実測で答える。実行が破壊的・外部影響を伴う場合はユーザーに確認する
- 監視の待機はバックグラウンド実行にし、ユーザーの入力をブロックしない
- Devin が ✅ Resolved を付けたスレッドには追加返信不要
- ループが 3 ラウンドを超えて続く場合は、途中経過をユーザーに報告しながら進める
- `--auto-merge` 等の事前指示が無い限りマージ・ブランチ削除は行わない
- 本スキルの記述と実行先リポジトリのルールが衝突した場合は、必ずリポジトリ側を優先する（「実行先リポジトリのルールとの優先関係」セクション参照）
