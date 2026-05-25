---
name: __commit
description: Analyze changes and generate an appropriate commit message following repository conventions
user-invocable: true
options:
  - name: push
    type: boolean
    default: false
    description: Push to remote after committing
---

# commit

A skill that analyzes changes and generates an appropriate commit message following the repository's commit conventions.

---

## Precedence over target-repository rules

Whenever any part of this skill (commit message conventions, the `Co-Authored-By` trailer, `--amend`/`--no-verify` handling, staging policy, push behavior, etc.) conflicts with rules defined by the target repository's LLM files, skills, documentation, or conventions, **always defer to the target repository's rules**. The steps in this skill are generic defaults and must not override repository-specific policy.

Watch out for conflicts such as:

- The repository defines its own commit skill or workflow → follow that skill/workflow and skip the corresponding steps in this skill
- The repository specifies policy on `Co-Authored-By` lines, AI co-author attribution, or sign-offs → take precedence over this skill's `Co-Authored-By` trailer (forbid it, require a different format, require a sign-off, etc.)
- The repository specifies commit message conventions (Conventional Commits, prefixes, language, required body sections, etc.) → follow them
- The repository specifies policy on `--amend`, `--no-verify`, or force push → override this skill's "do not use" defaults (whether to explicitly allow or forbid them)
- The repository defines sensitive-file lists or staging methods (require `git add -p`, exclude specific paths, etc.) → follow them
- The repository defines push automation policy (no auto-push, no direct push to certain branches, etc.) → follow it

When in doubt, do not act unilaterally — ask the user.

---

## Steps

### Step 1: Assess the current state

Run the following commands **in parallel**:

```bash
git status
```

```bash
git diff --staged
```

```bash
git diff
```

```bash
git log --oneline -10
```

- If there are no staged changes, review the changed files and stage the appropriate ones
- If there are no untracked or modified files, inform the user "Nothing to commit" and exit

### Step 2: Check commit conventions

Check commit message conventions in the following priority order:

1. If `CLAUDE.md` or files under `.claude/` in the repository contain commit conventions, follow them
2. If no conventions are found, infer the style from the recent commit history obtained in Step 1 (Conventional Commits, prefix-based, language, etc.)

### Step 3: Analyze changes

Based on the diff information obtained in Step 1, analyze the following:

- Type of change (new feature, bug fix, refactoring, documentation, tests, etc.)
- Scope of impact
- Purpose of the change (focus on "why" rather than "what")

### Step 4: Staging files

Based on the results of Step 1, follow this branching logic:

#### 4a. Only staged changes exist

Proceed directly to Step 5.

#### 4b. Only unstaged changes exist

Stage the relevant files individually using `git add`.

#### 4c. Both staged and unstaged changes exist

Use the `AskUserQuestion` tool to present the following options:

- **Commit all** — Stage the unstaged changes as well and commit everything together
- **Commit staged only** — Commit only the currently staged changes

If the user selects "Commit all", stage the unstaged files individually with `git add`. If "Commit staged only" is selected, proceed to Step 5 without additional staging.

#### Common rules

- **Exclude** sensitive files such as `.env`, credentials, and secrets from staging
- Warn the user if sensitive files are present
- Do not use `git add -A` or `git add .`

### Step 5: Generate commit message and commit

Generate a commit message based on the conventions confirmed in Step 2 and the analysis from Step 3.

Commit message requirements:

- First line is a concise summary (formatted according to conventions)
- Add a detailed description after a blank line if needed
- Focus on "why" the change was made
- Append `Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>` at the end

```bash
git commit -m "$(cat <<'EOF'
<commit message>

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>
EOF
)"
```

### Step 6: Verify the result

```bash
git status
```

Confirm the commit succeeded and report the result briefly.

### Step 7: Push to remote (only when `push` option is enabled)

If the `push` option is specified, push to remote after committing.

```bash
git push
```

- If no remote branch is set, add `-u origin <branch name>`
- If the push fails, report the error and let the user handle it (do not force push)

---

## Notes

- Do not use `git commit --amend` (unless explicitly instructed by the user)
- If a pre-commit hook fails, fix the issue and create a **new commit** (do not `--amend`)
- Do not use `--no-verify`
- Do not push to remote unless the `push` option is specified
- Whenever this skill conflicts with rules defined by the target repository, always defer to the repository (see the "Precedence over target-repository rules" section)
