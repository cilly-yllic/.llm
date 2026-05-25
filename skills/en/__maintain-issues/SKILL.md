---
name: __maintain-issues
description: Fetch all open issues and run close-candidate detection, label validity checks, checkbox auto-checking, and duplicate detection in sequence
user-invocable: true
---

# maintain-issues

A skill that fetches all open issues and performs the following maintenance checks in order:

1. **Close-candidate detection** — identify issues that appear resolved or no longer relevant, and close them after user approval
2. **Label validity check** — detect missing, excessive, or incorrect labels and update them after user approval
3. **Checkbox auto-checking** — identify unchecked items in issue bodies that are confirmed complete, and update them after user approval
4. **Duplicate issue detection** — find highly similar issue pairs/groups and merge or close them after user approval

The issue tracker varies by repository (GitHub Issues, Linear, Jira, Notion, others). This skill does not assume a specific service — it identifies which service to use from the repository's LLM files, skills, and documentation.

All destructive operations (close, label removal, body overwrite, issue deletion) are executed **only after user approval**.

---

## Precedence over target-repository rules

Whenever any part of this skill (identifying the issue tracker, check execution order and logic, label recommendation policy, body editing method, close judgment criteria, duplicate detection logic, option behaviors, etc.) conflicts with rules defined by the target repository's LLM files, skills, documentation, or conventions, **always defer to the target repository's rules**. The steps in this skill are generic defaults and must not override repository-specific policy.

Watch out for conflicts such as:

- The repository defines its own issue-maintenance / triage skill or workflow → follow that skill/workflow and skip the corresponding steps in this skill
- The repository specifies a non-GitHub issue tracker (Linear, Jira, Notion, etc.) → replace `gh` commands with the corresponding MCP tool / CLI / API
- The repository forbids editing existing issue bodies (e.g. "comment-only updates allowed") → drop the body-overwrite behaviors from Step 5 (checkbox updates) and Step 6 (duplicate merge) and limit operations to those permitted
- The repository defines label conventions (required labels, naming rules, auto-assign rules, etc.) → align the label recommendations in Step 4 with those conventions
- The repository defines close conditions or workflows (e.g. specific status transitions required) → the close process in Step 3 must follow those conditions
- The repository defines a policy for duplicate detection or merging → the judgment and operations in Step 6 must follow that policy

When in doubt, do not act unilaterally — ask the user.

---

## Arguments and options

Expected invocation:

```
/__maintain-issues [options]
```

### Options

- `--label <label-name>` — only target issues with the specified label. Can be repeated
- `--skip-close` — skip close-candidate detection (Step 3)
- `--skip-labels` — skip label validity check (Step 4)
- `--skip-checkbox` — skip checkbox auto-checking (Step 5)
- `--skip-duplicates` — skip duplicate issue detection (Step 6)
- Natural-language equivalents are also accepted (e.g. "just check labels", "skip duplicate detection", "only bug-labeled issues") and should be detected and treated the same as the corresponding flag

### Without arguments

All open issues are targeted, and all check items are executed in order.

---

## Steps

### Step 1: Identify the issue-tracking service

Identify the issue-tracking service used by the repository, in the following priority order:

1. **Skill files in the repository**: If there is an issue-management skill under `.claude/skills/` or `skills/`, follow that skill's instructions
2. **LLM files**: Check `CLAUDE.md`, files under `.claude/`, `AGENTS.md`, and other LLM instruction files for any specification of the issue tracker (Linear, Jira, GitHub, Notion, etc.)
3. **Repository documentation**: Check `CONTRIBUTING.md`, `README.md`, and files under `docs/` for any mention of the issue tracker
4. **MCP tools / CLIs**: Check whether any MCP tools (Linear, Jira, etc.) or repository-specific CLI wrappers are defined
5. **If none of the above**: After confirming this is a GitHub repository (`git remote -v` contains `github.com`), default to GitHub Issues. If it isn't a GitHub repository, ask the user which service to use

The tools/commands used in subsequent steps depend on the identified service. This skill describes the GitHub Issues flow; substitute the corresponding MCP tools / CLIs / APIs for other services.

### Step 2: Fetch the list of open issues

Fetch the list of open issues from the identified service.

#### For GitHub Issues

```bash
gh issue list --state open --limit 200 --json number,title,body,labels,assignees,url,createdAt,updatedAt
```

If `--label` is specified, add `--label <label-name>` to filter (for multiple labels, filter by each label).

#### For other services

Use the corresponding MCP tool / CLI / API to fetch the open issue list. Apply label/tag filtering if supported.

#### Review the results

Report the count to the user and confirm whether to proceed with the checks. If the count is high (guideline: over 50), mention this and ask whether to narrow down with labels or other filters.

### Step 3: Close-candidate detection

Skip this step if `--skip-close` is specified.

For each open issue, collect and analyze the following to determine if it can be judged "resolved" or "no longer needed":

#### 3a. Gather information

Investigate per issue:

- **Comment history**: look for language indicating resolution ("fixed", "done", "no longer needed", etc.)
  ```bash
  gh issue view <number> --json comments --jq '.comments[].body'
  ```
- **Related PRs**: check for PRs (merged/closed) that reference the issue
  ```bash
  gh pr list --state all --search "<issue-number>" --limit 10 --json number,title,state,url
  ```
- **Checkboxes in the body**: whether all checkboxes are checked
- **Last updated date**: whether there has been no activity for an extended period (guideline: 6+ months)
- **Labels**: whether close-related labels (`wontfix`, `duplicate`, `invalid`, etc.) are applied

#### 3b. Judgment

Extract issues matching any of the following as close candidates:

- A merged PR exists that can be judged to resolve the issue's content
- Comments contain clear language indicating resolution or that the issue is no longer needed
- All checkboxes in the body are checked
- A close-related label (`wontfix`, `duplicate`, `invalid`, etc.) is applied
- No recent activity and the content has diverged from the current codebase

#### 3c. User confirmation

Present the list of close candidates in this format:

- Issue number, title, URL
- Reason for the close-candidate judgment (citing specific PR numbers, comments, labels, etc.)
- Recommended action (close / close with comment / skip)

Use `AskUserQuestion` to offer for each candidate:

- **Close** — execute `gh issue close <number>`
- **Close with comment** — add a comment explaining the reason, then close
- **Skip** — do nothing for this issue

When there are many candidates, present them as a batch and also offer "close all", "skip all", "choose individually".

#### 3d. Execute

Close the approved candidates in sequence.

```bash
# Close with comment
gh issue comment <number> --body "<reason>"
gh issue close <number>

# Close without comment
gh issue close <number>
```

For other services, use the corresponding MCP tool / CLI / API.

### Step 4: Label validity check

Skip this step if `--skip-labels` is specified.

#### 4a. Fetch the list of available labels

```bash
gh label list --json name,description,color
```

For other services, fetch the equivalent list with the corresponding tool.

#### 4b. Analyze each issue

For the remaining open issues (those not closed in Step 3), evaluate:

- **Missing**: labels that should be applied based on the issue's content (title, body, type) but are not
- **Excessive**: labels that do not match the issue's content
- **Incorrect**: clearly wrong labels (e.g. `enhancement` on a bug report)

#### 4c. User confirmation

Present the label-change proposals in this format:

- Issue number, title
- Current labels
- Recommended changes (labels to add / labels to remove) with rationale

Use `AskUserQuestion` to offer:

- **Apply all as proposed** — batch-apply all proposals
- **Choose individually** — approve/reject per issue
- **Skip all** — make no label changes

#### 4d. Execute

Apply approved label changes in sequence.

```bash
# Add a label
gh issue edit <number> --add-label "<label-name>"

# Remove a label
gh issue edit <number> --remove-label "<label-name>"
```

If asked to add a label that does not exist, skip that operation and report it to the user (do not create new labels).

### Step 5: Checkbox auto-checking

Skip this step if `--skip-checkbox` is specified.

#### 5a. Identify target issues

From the remaining open issues, extract those whose body contains unchecked checkboxes (`- [ ]`).

#### 5b. Determine completion

For each unchecked item, evaluate whether completion can be confirmed from the following:

- **Related commits**: whether commits corresponding to the checkbox content exist
  ```bash
  git log --oneline --grep="<keyword>" --since="<issue-created-date>"
  ```
- **Related PRs**: whether a merged PR implementing the checkbox content exists
- **Comment history**: whether a completion report for the item appears in comments
- **Other issues**: if the checkbox references another issue, whether that issue is closed

#### 5c. User confirmation

Present the items to check in this format:

- Issue number, title, URL
- Target checkbox items
- Evidence for the completion judgment (commit hashes, PR numbers, comments, etc.)

Use `AskUserQuestion` to offer:

- **Apply all as proposed** — check all proposed checkboxes at once
- **Choose individually** — approve/reject per item
- **Skip all** — make no checkbox updates

#### 5d. Execute

For approved items, update the issue body.

```bash
gh issue view <number> --json body --jq '.body'
# Fetch the body and replace only the approved `- [ ]` with `- [x]`
gh issue edit <number> --body "<updated-body>"
```

When updating the body, change **only** the approved items. Do not modify anything else.

For other services, use the corresponding MCP tool / CLI / API.

### Step 6: Duplicate issue detection

Skip this step if `--skip-duplicates` is specified.

#### 6a. Evaluate similarity

Compare the remaining open issues against each other on:

- **Title similarity**: shared keywords or phrases
- **Body similarity**: references to the same problem, proposal, or component
- **Label overlap**: identical labels applied
- **Reference overlap**: references to the same files, functions, or components

#### 6b. Grouping

Group issues with high similarity into pairs or clusters.

#### 6c. User confirmation

Present the duplicate-candidate groups in this format:

- Each issue in the group (number, title, URL, creation date)
- Evidence for the similarity judgment
- Recommended action

Use `AskUserQuestion` to offer for each group:

- **Merge (combine bodies + close one)** — designate the main issue, merge content from the other(s), close the duplicate(s)
- **Close one** — designate the duplicate to close (leave a cross-reference comment)
- **Keep as separate issues** — judge them as not duplicates, do nothing
- **Skip** — defer judgment for this group

#### 6d. Execute

Execute approved operations in sequence.

**Merge**:

```bash
# Update the main issue body (append merged content)
gh issue edit <main-number> --body "<merged-body>"
# Comment and close the duplicate
gh issue comment <dup-number> --body "Merged into #<main-number> as duplicate"
gh issue close <dup-number>
```

**Close one**:

```bash
gh issue comment <dup-number> --body "Closing as duplicate of #<keep-number>"
gh issue close <dup-number>
```

For other services, use the corresponding MCP tool / CLI / API.

### Step 7: Report results

After all checks complete, briefly report:

- **Total issues targeted**: the number of open issues fetched
- **Close candidates**: detected count, closed count, skipped count
- **Label updates**: proposals count, applied count, skipped count
- **Checkbox updates**: target issue count, items updated count, skipped count
- **Duplicate detection**: group count, merge/close count, skipped count
- **Errors**: any failed operations with details and causes
- Any check items that were skipped

---

## Notes

- Respect the repository's chosen Issue tracker; do not assume GitHub Issues
- All destructive operations (close, label removal, body overwrite, issue deletion) are executed only after user approval. Never close or edit without consent
- Be conservative when judging close candidates. If uncertain, err on the side of not including the issue as a candidate
- Do not create new labels. Only propose adding or removing existing labels
- When updating checkboxes, do not modify any part of the body other than the approved items
- When merging duplicate issues, do not destructively overwrite the target issue's existing body. Preserve existing content and append/integrate
- If sensitive information (API keys, credentials, internal-only info) is detected, warn the user
- For large numbers of issues, process in batches and provide progress updates
- If an error occurs during a check, continue with the remaining checks where possible. Consolidate errors in the final report
- Whenever this skill conflicts with rules defined by the target repository, always defer to the repository (see "Precedence over target-repository rules")
