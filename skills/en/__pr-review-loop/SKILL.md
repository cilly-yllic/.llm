---
name: __pr-review-loop
description: Automatically run the Devin review-response loop for a target PR. Monitor the Devin session page directly → check reviews → triage into needs-action/no-action → push fixes → reply to each thread individually + resolve on Devin → monitor the next round (first check after 3 min → then every 30 sec) → monitor CI and handle errors — repeating until all reviews and CI are resolved, then report and await instructions.
---

# pr-review-loop

A skill that automatically runs the loop of "check Devin reviews → respond → reply/resolve → wait for re-review → check CI"
for a target PR until all reviews and CI errors are resolved.

**Devin's progress, findings, and resolve operations are handled by opening the Devin session page linked from the PR
(`https://app.devin.ai/review/{owner}/{repo}/pull/{PR number}` — the link behind the
"Open in Devin Review" badge in the PR body/comments) directly in the browser.**

---

## Precedence over target-repository rules

Whenever any part of this skill (reply format, commit conventions, push policy, merge strategy, monitoring intervals, etc.)
conflicts with rules defined by the target repository's LLM files, skills, documentation, or conventions,
**always defer to the target repository's rules**.

- The repository has its own commit/PR skills → follow the `__commit` conventions for commits and the `__sync-pr` conventions for PR body updates
- The repository defines a review-reply policy (no summary comments, individual thread replies, etc.) → follow it
- The repository defines whether auto-merge is allowed and the merge strategy (squash, etc.) → follow it

When in doubt, do not act unilaterally — ask the user.

---

## Arguments and options

```
/__pr-review-loop [PR number] [--auto-merge] [--max-rounds N]
```

- `PR number` — if omitted, identify the open PR tied to the current branch via `gh pr view --json number`
- `--auto-merge` — after all reviews and CI are resolved, proceed to squash merge without asking the user (if omitted, report and await instructions)
- `--max-rounds N` — upper limit on review rounds (default 10). On reaching the limit, report the situation and stop

---

## Prerequisite: browser access

- The Devin session page requires authentication, so **open it with claude-in-chrome (the user's Chrome session)**.
  Invoke the claude-in-chrome skill at the start of this skill before using any `mcp__claude-in-chrome__*` tools
- Things to check/operate on the page:
  - **Progress**: whether the review is in progress or complete
  - **Findings list**: the content and state (open / resolved) of each finding
  - **Resolve operation**: mark findings judged as no-action-needed as resolved on the Devin page
- **Fallback**: if the browser is unavailable, **state that constraint explicitly at the start of the skill**,
  and substitute round-completion detection with `devin-ai-integration[bot]` posts on the PR. However,
  **PR comments alone will miss Flags / Informational findings**, so at the end of each round
  ask the user for "the session page contents (screenshot or paste)"
  to verify the full set. Do not mark the loop complete without asking.
  Resolve operations can be performed from the CLI via GraphQL `resolveReviewThread` (see Step 4)
  (GitHub thread resolve state syncs with Devin)
- **Important: PR comments are NOT the full set of findings** (empirically confirmed). Bug-level findings are posted to the PR, but
  Flags (Investigate) and Informational findings **may exist only on the session page**.
  Therefore the primary source of findings is always the session page; PR comments are used as reply targets

---

## Steps

### Step 0: Identify the target PR and its state

```bash
gh pr view [<PR number>] --json number,title,headRefName,baseRefName,url,state
```

- If the PR is not open, report and exit
- If not checked out on the target branch, switch to it (if there are uncommitted changes, ask the user how to handle them)
- Open the Devin session page (`https://app.devin.ai/review/{owner}/{repo}/pull/<PR number>`) in the browser

### Step 1: Check review status on the Devin session page

- If **in progress**, wait for completion using the Step 6 monitoring (first check after 3 min → then every 30 sec)
- If **complete**, extract the unresolved (open) findings from the findings list
- Also extract the PR's unanswered threads to map them to reply targets:

```bash
gh api repos/{owner}/{repo}/pulls/<PR number>/comments --paginate \
  --jq '.[] | {id, root: (.in_reply_to_id // .id), user: .user.login, created: .created_at, resolved: (.body | startswith("✅"))}' |
  jq -s -r 'group_by(.root) | map({root: .[0].root, last: (sort_by(.created) | last)}) |
    map(select(.last.user != "<your GitHub account>" and (.last.resolved | not))) | .[].root'
```

If there are 0 unresolved findings, go to Step 7 (CI check).
Fetch thread bodies with `gh api repos/{owner}/{repo}/pulls/comments/<id>`
(note: NOT `pulls/<PR number>/comments/<id>`; strip badge HTML etc. before reading).

### Step 2: Triage the findings

Classify each finding as follows (Devin's emoji are a guide: 🔴🟡 = bug/convention violation, 🔍 = verification request, 📝 = Info):

- **Needs action**: real bugs, convention violations, or valid suggestions → Step 3
- **No action (declined)**: consistent with existing behavior, intentional design, out of scope → Step 4
- **Verification request (🔍)**: actually run and verify, then reply with the result (never reply from speculation)
- **Decisions that belong to the user** (changes requiring the author's intent, etc.): confirm with the user before proceeding

Do not blindly accept suggestion blocks either — validate them (there are real examples of incorrect suggestions).

### Step 3: Implement fixes

- Limit fixes to the scope of review responses (minimal diff)
- Add/update tests corresponding to each fix (follow the repository's test placement conventions)
- Pass typecheck / the target project's tests / lint locally

### Step 4: Handle no-action findings

- **Reply with the reason for declining** on the corresponding PR thread (format in Step 5)
- **Resolve the thread**. GitHub review-thread resolve can be done from the CLI via GraphQL,
  and syncs with Devin's resolve state (never resolve silently — always pair it with a reason reply):

```bash
# List unresolved thread IDs
gh api graphql -f query='query($owner:String!,$repo:String!,$pr:Int!){repository(owner:$owner,name:$repo){pullRequest(number:$pr){reviewThreads(first:100){nodes{id isResolved comments(first:1){nodes{databaseId}}}}}}}' -f owner={owner} -f repo={repo} -F pr=<PR number>
# Resolve a thread confirmed as declined
gh api graphql -f query='mutation($tid:ID!){resolveReviewThread(input:{threadId:$tid}){thread{isResolved}}}' -f tid=<thread id>
```

- **Findings without a PR thread (page-only Flags / Informational)** have no reply target, so
  document how they were handled in the report and ask the user to resolve them on the page (do it yourself if the browser is available)

### Step 5: Push and reply to each thread individually

- Follow the `__commit` skill's conventions for commits (stage only the target files; beware of concurrent-work contamination)
- `git push` (no force push). The push automatically triggers Devin's next round and CI
- **Do not create a summary comment**. Reply to each thread individually:

```bash
gh api -X POST repos/{owner}/{repo}/pulls/<PR number>/comments/<thread root_id>/replies -F body=@<reply file>
```

Reply format (concise, 1–3 sentences):

- Fixed: `Fixed (<commit hash>): <what was fixed and how; whether tests were added>`
- Declined: `Declined: <reason — consistency with existing behavior, design intent, out of scope, etc.>`
- Verification result: `Verified: <verification steps and result>`
- Checking: `Checking: <what is being confirmed with the user>` (post a follow-up reply once confirmed)

If an operation changes commit hashes after push (rebase, etc.), post a correcting follow-up reply.

### Step 6: Monitor the next round (first check after 3 min → then every 30 sec, max 30 min total)

After pushing, **wait 3 minutes first**, then reload the Devin session page and check the review status;
if still in progress, **re-check every 30 seconds** until completion (minimizing the idle wait right after
analysis completes. Do the waiting with background `sleep 180` / `sleep 30` so user input is not
blocked. One monitoring session is at most 30 minutes total; if exceeded, report the situation and await instructions).

- **At the start of each wait, display the "next check time"** (e.g. `Next check: 14:23:45 (in 3 min)` /
  `Next check: 14:24:15 (in 30 sec)`; include it in both the monitoring log and interim reports to the user.
  macOS: `date -v+3M +%H:%M:%S` / `date -v+30S +%H:%M:%S`;
  Linux: `date -d '+3 min' +%H:%M:%S` / `date -d '+30 sec' +%H:%M:%S`)
- During the 30-second phase, per-check interim reports to the user may be omitted (report only when the state changes)
- When the review completes, return to Step 1 and check whether new findings were posted
  (if there are new findings, go back to Step 2 → 3)
- If there are no new findings, consider the review complete and go to Step 7
- If `--max-rounds` is reached, or the same finding goes in circles (e.g. the same finding is declined twice and re-raised),
  summarize the situation and ask the user to decide

### Step 7: Check CI

```bash
gh pr checks <PR number>
```

- Monitor running runs with `gh run watch <run-id> --exit-status` in the background
- **Success**: go to Step 8 (do a final check on the Devin page that there are no new reviews)
- **Failure**: investigate the cause with `gh run view <run-id> --log-failed`. If logs live outside CI
  (e.g. App Hosting's Cloud Build), fetch the linked logs too. Fix → verify locally →
  commit → push, and **return to the Step 7 CI monitoring** (the push re-triggers Devin as well, so
  re-do the Step 1 check after CI succeeds)

### Step 8: Completion criteria and report

The loop is complete when ALL of the following hold:

- All findings on the Devin session page are resolved (review is in a completed state with no new findings)
- 0 unanswered threads on the PR (every finding has either a "Fixed" reply or a "Declined reply + resolve")
- **Every thread that received a "Fixed" reply has Devin's ✅ Resolved mark** (case 3 detection)
- CI is all green

#### Detecting case 3 (fixed but not marked as resolved)

The "I fixed it but Devin won't resolve it" case manifests in 3 ways:

- A rebuttal follow-up on the same thread / re-raised as a new finding → detectable via the normal unanswered-thread extraction
- **Silence (neither ✅ nor a rebuttal)** → not detectable via unanswered-thread extraction, so explicitly surface it with:

```bash
gh api repos/{owner}/{repo}/pulls/<PR number>/comments --paginate   --jq '.[] | {id, root: (.in_reply_to_id // .id), user: .user.login, body: .body[0:20], resolved: (.body | startswith("✅"))}' |
  jq -s 'group_by(.root) | map(select(
    (any(.[]; .user == "<your account>" and (.body | startswith("Fixed")))) and
    ((any(.[]; .resolved)) | not))) | map(.[0].id)'
```

Threads that match are "suspects"; sort each into one of the following and handle accordingly:

1. **True case 3** (the next round ran but no ✅ appeared) → re-verify the fix yourself;
   add fixes if insufficient, or if sufficient, check the corresponding finding on the Devin page and resolve manually
   (or report to the user and ask them to decide)
2. **Effectively declined** (direction changed or corrected after the "Fixed" reply) → treat as declined and
   add to the manual-resolve list
3. **Verification round never ran** (the review was cut off by a merge etc. right after the final round's fix) →
   if the fix was re-verified locally, treat as complete and state so explicitly in the report

When complete, report the following to the skill invoker and **await further instructions**:

- Response summary (N fixed / N declined with the main items, list of added commits)
- Final CI state
- Confirm that every thread handled by decline/explanation-only is resolved
  (Devin only auto-resolves findings whose code fix it could verify. Reply-only ANALYSIS threads
  must be resolved yourself via the Step 4 GraphQL. The remaining unresolved count can be checked by
  aggregating `reviewThreads(...){nodes{isResolved}}`)
- Only if there is a prior merge instruction such as `--auto-merge`, proceed after the report to merge
  using the repository's merge strategy (default: squash merge)

---

## Notes

- Review replies must always be individual thread replies. Do not post summary comments to the PR
- Always include a reason when declining (never reply with just "won't fix"). Resolving must be paired with a reason reply
- Answer 🔍 (verification requests) with actual measurements. If execution is destructive or has external side effects, confirm with the user
- Run monitoring waits in the background so user input is not blocked
- No follow-up reply is needed on threads Devin marked ✅ Resolved
- If the loop continues beyond 3 rounds, keep reporting interim progress to the user
- Do not merge or delete branches without a prior instruction such as `--auto-merge`
- Whenever this skill conflicts with rules defined by the target repository, always defer to the repository (see the "Precedence over target-repository rules" section)
