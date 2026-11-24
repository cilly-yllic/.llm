---
name: __resolve-issue
description: Break an Issue into tasks and work through them PR by PR — fix → initial verification → adversarial review → batched fixes → final verification → squash merge — until every task is done. Infers the Issue from the current branch when no number is given
user-invocable: true
options:
  - name: auto-merge
    type: boolean
    default: false
    description: Squash-merge PRs that meet the merge criteria without asking the user for approval
---

# resolve-issue

A skill that takes a specified Issue (or one inferred from the current branch), organizes and splits the tasks it contains, and works through them PR by PR: fix, verify, review, and merge.

The goal is to stay safe while reducing unnecessary repetition of investigation, re-review, and verification. Investigation, review, and verification results are reused rather than redone.

Issue trackers vary by repository (GitHub Issues, Linear, Jira, Notion, etc.). This skill does not assume any specific service — it identifies the tracker from the repository's LLM files, skills, and documentation.

---

## Precedence over target-repository rules

Whenever any part of this skill (identifying the Issue tracker, parsing Issue numbers from branch names, branch naming rules, base branch determination, commit / PR creation steps, merge strategy, how reviewers are assigned, lint / format / test commands, the definition of required CI, how task status is tracked, etc.) conflicts with rules defined by the target repository's LLM files, skills, documentation, or conventions, **always defer to the target repository's rules**. The steps here are generic defaults and must not override repository-specific policy.

Watch out for conflicts such as:

- The repository defines its own issue-handling / development workflow or skill → follow that workflow and skip the corresponding steps in this skill
- The repository specifies a non-GitHub issue tracker (Linear, Jira, Notion, etc.) → replace `gh issue view` with the corresponding MCP tool / CLI / API
- The repository defines a branch naming convention or logic for parsing Issue numbers from branch names → it takes precedence over this skill's generic inference
- The repository defines a base-branch policy (default branch, develop branch, etc.) → it takes precedence over this skill's priority (`default → main → master`)
- The repository explicitly defines a merge strategy (squash / merge commit / rebase) → it takes precedence over this skill's default (squash merge)
- The repository defines who or what performs code review (an external review bot, a dedicated review skill, mandatory human review, etc.) → it takes precedence over this skill's "separate reviewer (subagent)". If a skill exists for handling an external review tool's feedback loop, follow it
- The repository defines lint / format / test / type-check / build commands or required checks (required CI jobs, coverage thresholds, etc.) → they take precedence over this skill's "related scope" judgment, and required checks must never be skipped
- The repository defines a PR template, title convention, label usage, or commit message convention → follow those when creating PRs and commits
- The repository forbids auto-merge, direct pushes to certain branches, or requires signed commits → follow that even when `--auto-merge` is given
- The repository defines how task progress is tracked (Issue checkboxes, labels, project boards, an external tool) → update that instead of, or in addition to, this skill's progress table

When in doubt, do not act unilaterally — ask the user.

---

## Arguments and options

```
/__resolve-issue [issue-number-or-url] [options]
```

### Argument

- `[issue-number-or-url]` — The Issue to work on, as a number or URL. **Optional**.
  - Number examples: `64`, `#64`, `PROJ-123` (Jira / Linear key style)
  - URL example: `https://github.com/owner/repo/issues/64`

### Options

- `--auto-merge` — Squash-merge PRs that meet the merge criteria (Step 3-7) without asking the user. Without it, approval is requested before each merge. Ineffective when the repository forbids auto-merge.

Equivalent natural-language instructions (e.g. "merge without asking me") are detected and treated the same as the flag.

---

## Steps

### Step 0: Identify the target Issue

Determine the target Issue in this order of priority:

1. **A skill argument** gives an Issue number or URL → use it
2. No argument, but **an Issue number was explicitly stated earlier in the conversation** → use it
3. Neither → **infer from the current branch**, following the same procedure as the `__resume-branch-context` skill:
   - Get the current branch name (`git rev-parse --abbrev-ref HEAD`)
   - If a PR is linked to the current branch, extract the Issue number from its body using patterns such as `#123`, `fixes #123`, `closes #123`, or an Issue URL
   - Infer the Issue number from the branch name (follow the repository's branch naming / parsing rules if any; otherwise infer e.g. `feature/123-add-login` → `#123`, `issue-456/fix-bug` → `#456`)
   - If the PR-derived and branch-derived numbers differ, ask the user which to use
   - If neither yields a number, ask the user for the Issue number and stop
   - Also collect the commits ahead of the base branch (`git log --oneline <base>..HEAD`) to understand work already in progress. Do not discard existing work; reflect it in the task breakdown (Step 1) and the progress table (Step 4)

When a URL is given, identify the tracker from its host. When only a number is given, identify the tracker from the repository's LLM files, skills, and documentation; default to GitHub Issues if nothing is specified.

### Step 1: Retrieve the Issue and break it into tasks

1. Retrieve the Issue body, comments, labels, and linked PRs:
   ```bash
   gh issue view <number> --json number,title,body,state,labels,comments
   ```
2. Enumerate the individual **tasks** the Issue contains. If one Issue holds several bugs or requests, treat each as a separate task. Follow checkboxes or headings when the Issue is structured that way
3. For each task, confirm the **evidence** (reproduction steps, error logs, location of the relevant code). Do not treat the Issue text or prior investigation results as unconditionally correct; record any task that cannot be corroborated in the code
4. If comments already mark a task as "done" or "won't fix", verify the reasoning and reflect it in the task status

The findings from this step are **reused** in later steps. Do not re-investigate the same files or code paths.

### Step 2: Split the work (PR-level plan)

Organize task overlap and dependencies, then group tasks into PRs.

**Grouping criteria**:

- Group by **shared root cause, purpose of the fix, and scope of impact**. Never bundle unrelated fixes just because they touch the same file
- Each PR must be **understandable, verifiable, and revertible on its own**
- When tasks depend on each other, put the prerequisite fix in an earlier PR

**Priority**:

1. Data loss or corruption
2. Security
3. Bugs in core functionality
4. Other bugs and improvements
5. Regardless of the above, prerequisites in a dependency chain go first

**Deliverable**: Create the "tasks and PRs list" in the format below and **keep updating it** through the remaining steps. Do not rebuild it from scratch.

```
## Issue #<number>: <title>

| ID | Task | Status | PR | Notes (reasoning, hold reason, etc.) |
| -- | ---- | ------ | -- | ------------------------------------ |
| T1 | ... | Not started | PR-A | |
| T2 | ... | Not started | PR-A | Same root cause as T1 |
| T3 | ... | Not started | PR-B | Depends on PR-A |
| T4 | ... | Not needed | - | Already fixed on main (commit abc123) |

### PR plan
- PR-A: <purpose> — tasks: T1, T2 — priority: high (data loss)
- PR-B: <purpose> — tasks: T3 — depends on: PR-A
```

Status is one of five values: **Not started / In progress / Done / On hold / Not needed**.

Present the plan to the user once it is settled. If task interpretation or grouping involves a judgment call, confirm at this point. If it is clear, proceed to Step 3 without asking.

### Step 3: Per-PR loop

Follow the PR plan order and run the following **one PR at a time**. Do not start the next PR until the previous one is merged (or put on hold).

#### Step 3-1: Prepare the branch

1. Identify the base branch: repository convention → default branch → `main` → `master`
2. Update the base branch:
   ```bash
   git fetch origin
   git checkout <base>
   git pull origin <base>
   ```
3. Create the working branch. Follow the repository's naming convention; otherwise use `issue-<number>-<slug>`. When splitting into several PRs, distinguish them by slug (e.g. `issue-64-fix-data-loss`, `issue-64-add-validation`)
4. If Step 0 found an existing working branch with commits ahead of base, adopt it as the branch for the first PR. If those commits span several planned PRs, ask the user how to split them

#### Step 3-2: Fix and initial verification

1. Re-check the evidence for the target tasks (from Step 1) and change **only what is needed**
2. Do not include unrelated refactoring, whole-file formatting, or renames. Record out-of-scope problems found along the way under "Out-of-scope items" (Step 4) and keep them out of the current PR unless urgent or a dependency
3. For bug fixes, **add a test that detects regression**. If adding one is impractical, record why
4. Run the lint, format checks, and tests related to the change, and resolve basic failures:
   - Restrict lint / format to **changed files** as a rule
   - Target tests at the **changed code and its callers**
   - Determine the commands from the repository's conventions, `package.json`, `Makefile`, CI config, etc.
5. Record which verifications ran and their results (reused in Step 3-6)

#### Step 3-3: Commit and create the PR

1. Commit following the `__commit` skill (the repository's commit conventions take precedence)
2. Push the branch and create the PR. Follow the PR template / title convention if any:
   ```bash
   git push -u origin <branch>
   gh pr create --base <base> --head <branch> --title "<title>" --body "<body>"
   ```
3. Keep the PR body **concise** and include:
   - **Tasks addressed**: Issue number and task IDs (e.g. `Refs #64 (T1, T2)`; use `Closes #64` only on the last PR that completes the Issue)
   - **Intent of the change**: root cause and approach
   - **Verification results**: lint / tests run and their outcomes
   - **Remaining constraints**: unaddressed items, known limitations, why a test could not be added, etc.

#### Step 3-4: Adversarial review (first round)

After the PR is created, have a **separate reviewer** review it. By default, launch a subagent with the `Agent` tool. If the repository designates an external review tool or a dedicated skill, follow that instead.

**What to hand the reviewer** (never make it re-read the whole conversation):

- The target tasks and their evidence (excerpt from Step 1)
- Relevant specs and conventions (only the applicable parts)
- The diff (`git diff <base>...HEAD` or the PR diff)
- The locations of surrounding code needed to understand the diff (callers, callees, related code paths)
- The verifications run in Step 3-2 and their results

**Review instructions**:

- Rigorously review the diff and the code paths it affects
- Scope: spec violations, bugs, security, data inconsistency, regressions in existing functionality, critical verification gaps
- Every finding must include **location, evidence, triggering condition, and impact**. Findings without evidence must be labeled as "speculative"
- Classify each finding as **required** (blocks merge) or **optional** (preference / suggestion)
- Attach a **fix outlook** to every finding (frequency and harm, whether a single fix closes it, whether it opens other holes, how far the change spreads)
- Return all findings **as one complete batch**. Do not return them one at a time

**Receiving the review**: Take the findings as a batch only after the full review pass is complete. Never fix and re-review finding by finding.

#### Step 3-5: Evaluate findings and fix in one batch

1. Evaluate each finding and classify it:
   - **Accepted**: location, evidence, triggering condition, and impact are sound, and it falls within the Step 3-4 scope
   - **Leave**: the finding holds, but it is extremely rare and fixing it is expected to open other holes or spread into unnecessary parts
   - **Needs a decision**: extremely rare but with irreversible harm (data loss, leakage, unintended approval, etc.) and not closable with a small fix
   - **Rejected**: no evidence, the triggering condition cannot actually occur, out of scope (preference / optional suggestion), or outside the task's scope
   Decide between accepting and leaving by **establishing the fix outlook before fixing** (how to fix it, what remains to close it, whether it opens other holes, how far it spreads). **Accept even an extremely rare case if a single fix (just a little more work) is expected to close it.** Do not cut mechanically by frequency or review-round count alone, and do not keep chasing branches that almost never occur while widening holes or scope with each fix
2. For rejected findings, **leave a brief reason** (PR comment or progress record). For "Leave" findings, record the triggering condition, the harm, and the reason for not fixing in a code comment and an Issue ("Out-of-scope items", Step 4), and never make them a condition for merge. For "Needs a decision", present the outlook and options and ask the user
3. Never make preferences or optional suggestions a condition for merge. Record worthwhile ones under "Out-of-scope items" (Step 4)
4. Fix all accepted findings **together**, run the related verifications (same scope as Step 3-2, widened if the impact grew), then commit and push

#### Step 3-6: Re-review (at most 2 cycles as a rule)

Re-review only if any findings were accepted. If none were, proceed to Step 3-7.

- Focus the re-review on **whether the previous findings are resolved** and **whether the fixes introduced new problems**. Hand the reviewer the previous findings list, the accept / reject decisions, and the diff since the previous review
- Widen the review scope only if the fixes expanded the impact area
- Limit "fix → re-review" cycles to **2 after the first review** as a rule
- Treat 2 cycles as a **checkpoint for redoing the outlook**, not a cutoff. If **required** findings remain after 2 cycles, redo the Step 3-5 outlook as a whole. Continue if one more fix is expected to close them. If findings keep hitting the same place, or each fix widens the scope, consider removing the widened part, splitting the scope, or redesigning, and move extremely rare cases to "Leave"
- If convergence is still not in sight, put the PR **On hold**, record the unresolved items and reasons in the progress table, and report to the user. Do not merge a held PR; ask the user whether to continue with the next PR

#### Step 3-7: Final verification

Against the final change, run:

- The affected lint, format checks, and tests. Restrict lint / format to changed files; target tests at the related scope including callers of the changed code
- Widen to type checks, builds, integration tests, etc. as needed when the change touches:
  - Shared logic / shared utilities
  - Authentication / authorization
  - DB schema / migrations
  - Dependencies (added or updated packages)
  - Build or CI configuration
- **Do not repeat verifications that have already passed against the final change** unless there is a new reason. If the verifications run after the Step 3-5 fixes were against the final commit, do not rerun them
- **Never skip the repository's required checks** (required CI jobs, etc.). Confirm CI completion:
  ```bash
  gh pr checks <PR-number> --watch
  ```

#### Step 3-8: Merge

Confirm that all of the following **merge criteria** are met:

- Every accepted required finding is resolved
- Step 3-7 verification passed
- Required CI passed
- The PR body's "Verification results" and "Remaining constraints" reflect the final state

Once met:

- Without `--auto-merge` (default): present the PR URL, tasks addressed, and a summary of verification results, then ask via `AskUserQuestion`:
  - **Squash merge** — perform the merge
  - **Leave the PR unmerged** — skip merging and confirm whether to continue to the next PR
  - **Put on hold** — set the progress table to On hold and record the reason
- With `--auto-merge`: merge without asking (unless the repository forbids auto-merge)

```bash
gh pr merge <PR-number> --squash --delete-branch
```

If the criteria are not met, do not merge; record the unmet criteria in the progress table.

#### Step 3-9: Post-merge sync and progress update

1. Update the base branch to serve as the starting point for the next PR:
   ```bash
   git checkout <base>
   git pull origin <base>
   ```
2. Update the progress table (set the addressed tasks to Done and link the PR number)
3. If the repository tracks progress via Issue checkboxes, labels, etc., update those too
4. If another PR remains, return to Step 3-1. If the next PR depends on a held PR, ask the user how to proceed

### Step 4: Progress tracking and completion

#### Maintaining the progress table

Update the "tasks and PRs list" from Step 2 at the end of each step. Each task carries one of the following statuses plus the linked PR or reasoning:

| Status      | Meaning                                                              | Required link                  |
| ----------- | -------------------------------------------------------------------- | ------------------------------ |
| Not started | Work has not begun                                                   | Planned PR                     |
| In progress | Fixing, reviewing, or verifying                                      | Active PR                      |
| Done        | The PR has been merged                                               | Merged PR                      |
| On hold     | Stopped due to unresolved required findings, external factors, or pending user decision | PR (if any) and hold reason |
| Not needed  | Already resolved, not reproducible, works as designed, etc.          | Reasoning and evidence         |

#### Recording out-of-scope items

Record problems found outside the PR's scope (worthwhile rejected suggestions, other bugs discovered while fixing, etc.) in the format below. Keep them out of the current PR unless urgent or a dependency.

```
### Out-of-scope items
- [ ] <description> — found in: <file / PR> — suggested action: <new Issue / next PR / record only>
```

Present them to the user at completion and ask whether to file Issues.

#### Completion criteria

- Continue until every task is **Done** or **Not needed** with a stated reason
- **On hold** never counts as done. If holds remain, report the unresolved items and reasons explicitly and ask for instructions
- When all tasks are done, confirm whether to close the Issue (including cases where `Closes #<number>` on the last PR closes it automatically) and close it if needed

#### Completion report

Report **concisely**:

```
## Issue #<number> resolved

| ID | Task | Status | PR | Notes |
| -- | ---- | ------ | -- | ----- |
| ... |

### Merged PRs
- #<PR-number> <title> — tasks: T1, T2

### On hold / Not needed
- T4: Not needed — <reason>

### Out-of-scope items
- ...
```

---

## Token-saving policy

- **Reuse investigation results**: Reuse Step 1 findings and each PR's history; never re-investigate the whole repository. Investigate further only when new evidence appears
- **Limit reviewer input**: Hand the reviewer only the target tasks, relevant specs, diff, necessary surrounding code, and verification results. Never make it re-read the full conversation
- **Narrow re-reviews**: Limit them to confirming previous findings are resolved and detecting new problems from the fixes; widen only if the impact area grew
- **Do not repeat verification**: Verifications that already passed against the final change are not rerun without a new reason
- **Keep progress reports brief**: Routine reports should be little more than the progress table delta. Show detailed logs only on failure or when needed for a decision
- **Never cut**: Investigation and verification needed for safety judgments (data loss, security, auth / permissions, DB schema, required CI) must not be skipped to save tokens

---

## Notes

- Destructive or externally visible operations (merging PRs, closing Issues) always require user approval unless `--auto-merge` is given
- Never use force push, `--no-verify`, or `--amend` (except on a commit you just created yourself)
- For branches that almost never occur, establish the outlook before deciding: fix if a single fix closes it; leave it in a comment and an Issue if holes or scope would grow
- Do not accept reviewer findings unconditionally; likewise, do not treat the Issue text or prior investigation results as unconditionally correct
- On error, stop immediately and report to the user along with the progress table. Do not attempt automatic recovery (rollback, etc.)
- Assumes the `gh` command is available (defer to the repository if it specifies another tool)
- Whenever this skill conflicts with rules defined by the target repository, always defer to the repository (see the "Precedence over target-repository rules" section)
