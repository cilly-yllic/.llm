---
name: __resume-branch-context
description: Collect PR, Issue, and commit history for the current branch to restore working context
user-invocable: true
---

# resume-branch-context

A skill that collects the current branch's context (PR, Issue, commit history) to understand the current state of work.

---

## Precedence over target-repository rules

Whenever any part of this skill (where PRs/Issues are fetched from, how to parse Issue numbers from branch names, how the base branch is determined, which tools are used, etc.) conflicts with rules defined by the target repository's LLM files, skills, documentation, or conventions, **always defer to the target repository's rules**. The steps in this skill are generic defaults and must not override repository-specific policy.

Watch out for conflicts such as:

- The repository defines its own context-restoration skill or workflow → follow that skill/workflow and skip the corresponding steps in this skill
- The repository specifies a non-GitHub issue tracker (Linear, Jira, Notion, etc.) → replace `gh issue view` with the corresponding MCP tool / CLI / API
- The repository specifies a non-`gh` PR tool → follow that
- The repository defines branch-name-to-Issue-number parsing logic → take precedence over this skill's generic inference
- The repository defines base-branch policy (default branch, release branch, etc.) → take precedence over this skill's priority (default → main → master)
- The repository defines limits on what information may be displayed or stored → restrict this skill's output accordingly

When in doubt, do not act unilaterally — ask the user.

---

## Steps

### Step 1: Get the current branch name

```bash
git rev-parse --abbrev-ref HEAD
```

### Step 2: Check for PR and retrieve details

Check for a PR associated with the current branch.

```bash
gh pr view --json number,title,body,url,state,reviews,comments
```

- If a PR exists: retrieve and display the title, body, and review comments
- If no PR exists: inform the user and proceed to Step 3

### Step 3: Identify Issue number

Attempt to identify the Issue number from the following sources. **Execute both in parallel** and cross-reference the results.

#### 3a. Infer from PR content

If a PR exists, extract the Issue number from:

- Patterns in the PR body such as `#123`, `fixes #123`, `closes #123`, `resolves #123`
- Issue URLs in the PR body (`github.com/.../issues/123`)

#### 3b. Infer from branch name

1. First, check LLM files and Claude Skill files in the working repository (`CLAUDE.md`, `SKILL.md`, files under `.claude/`, etc.) for any logic that parses Issue numbers from branch names
2. If such logic is found, follow it
3. If not found, infer independently from the branch name (e.g., `feature/123-add-login` -> `#123`, `issue-456/fix-bug` -> `#456`)

#### 3c. Cross-reference and determine

Follow these rules:

| PR result        | Branch name result     | Action                                                              |
| ---------------- | ---------------------- | ------------------------------------------------------------------- |
| Inferred (a)     | Same number (e)        | **No confirmation** — proceed to retrieve Issue content             |
| Inferred (a)     | Different number (e/g) | **Ask user** — prompt to choose which number to use                 |
| Not inferred (b) | Inferred (e/g)         | **No confirmation** — retrieve Issue using branch-derived number    |
| Inferred (a)     | Not inferred (f/h)     | **No confirmation** — retrieve Issue using PR-derived number        |
| Not inferred (b) | Not inferred (f/h)     | **Skip Issue retrieval** — do not attempt to retrieve Issue content |

### Step 4: Retrieve Issue content

If an Issue number was determined in Step 3, retrieve the Issue content in the following order:

1. If LLM files or Skill files in the repository specify where to check Issues, follow that
2. Otherwise, retrieve from GitHub Issues:
   ```bash
   gh issue view <number> --json number,title,body,state,comments
   ```
3. If not found on GitHub Issues either, skip Issue content retrieval

### Step 5: Check work progress from commit history

Retrieve the current branch's commit history to understand work progress.
Determine the base branch for comparison using the following priority:

#### 5a. If a PR exists

Use the PR's merge target (base branch) as the comparison target.

```bash
# Get the PR's base branch
gh pr view --json baseRefName --jq '.baseRefName'
# Get diff commits against that branch
git log --oneline <base branch>..HEAD
git diff --stat <base branch>..HEAD
```

#### 5b. If no PR exists

Determine the base branch using the following priority:

1. **Repository's default branch** takes highest priority
   ```bash
   gh repo view --json defaultBranchRef --jq '.defaultBranchRef.name'
   ```
2. If the default branch cannot be determined, try **`main`**
3. If `main` does not exist, try **`master`**

```bash
git log --oneline <determined base branch>..HEAD
git diff --stat <determined base branch>..HEAD
```

### Step 6: Summarize and present context

Organize and present the collected information in the following format:

```
## Branch Context: <branch name>

### PR
- PR: #<number> <title> (<state>)
- URL: <URL>
- Reviews: <summary of reviews>

### Issue
- Issue: #<number> <title> (<state>)
- Summary of content

### Work Progress
- Commits: N
- Summary of main changes
- Number of changed files and overview
```

---

## Notes

- Assumes the `gh` command is available (defer to the repository if it specifies another tool)
- Even if no PR or Issue exists, always check work progress from commit history
- When user confirmation is needed, present clear options
- Whenever this skill conflicts with rules defined by the target repository, always defer to the repository (see the "Precedence over target-repository rules" section)
