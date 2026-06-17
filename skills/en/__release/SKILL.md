---
name: __release
description: An all-in-one release workflow — commit, create & merge PRs (squash merge), tag, push, and publish
user-invocable: true
options:
  - name: tag
    type: boolean
    default: false
    description: Create a version tag
  - name: publish
    type: boolean
    default: false
    description: Publish the tag (implicitly enables --tag)
---

# release

An all-in-one release workflow skill that orchestrates committing, PR creation/merge, version tagging, push, and publish in sequence.

Internally delegates to the `__commit` skill for the commit step, then handles PR creation with squash merge, optional second-tier PR (integration → main) with merge commit, version tag creation, push, and publish. Every destructive or externally-visible operation (PR merge, tag creation, push, publish) requires explicit user approval.

---

## Precedence over target-repository rules

Whenever any part of this skill (PR merge strategy, tag numbering, versioning format, push/publish behavior, branch workflow, etc.) conflicts with rules defined by the target repository's LLM files, skills, documentation, or conventions, **always defer to the target repository's rules**. The steps in this skill are generic defaults and must not override repository-specific policy.

Watch out for conflicts such as:

- The repository defines its own release skill, workflow, or CI/CD pipeline → follow that skill/workflow and skip the corresponding steps in this skill
- The repository defines a merge strategy (squash / merge commit / rebase) → take precedence over this skill's defaults (feature→integration: squash, integration→main: merge commit)
- The repository defines versioning conventions (semver, calver, custom format) or tag naming rules (`v` prefix, pre-release notation) → take precedence over this skill's default numbering logic
- The repository defines a branch workflow (Git Flow, GitHub Flow, trunk-based, etc.) → take precedence over this skill's two-tier branch assumption
- The repository defines release notes / CHANGELOG generation (automatic or manual) → follow those instructions
- The repository defines push/publish automation policy (no auto-push, no direct push to certain branches, signed commits required, npm publish forbidden, etc.) → follow it
- The repository defines PR templates, title conventions, or label workflows → follow them when creating PRs
- The repository controls `--tag` / `--publish` equivalent behavior through a different mechanism → follow that instead

When in doubt, do not act unilaterally — ask the user.

---

## Arguments and options

```
/__release [options]
```

### Options

- `--tag` — Create a version tag (Step 4)
- `--publish` — Publish the tag (implicitly enables `--tag`)

When invoked without options, only commit → PR creation/merge → push are performed; tagging and publish are skipped.

---

## Steps

### Step 0: Preparation and state assessment

Run the following commands **in parallel** to assess the current state:

```bash
git branch --show-current
```

```bash
git remote -v
```

```bash
git log --oneline -5
```

```bash
git tag --sort=-v:refname | head -20
```

Confirm the following:

- **Current branch** (feature branch) — record it
- **Integration branch** (the repository's default branch) — identify it from `git remote show origin` (`HEAD branch`) or the repository settings
- **Whether the integration branch is `main`** — determines whether a second-tier PR (integration → main) is needed
- **Existing tags** — used to determine the base version when tagging
- **Repository release conventions**: check `CLAUDE.md`, `.claude/`, `CONTRIBUTING.md`, etc. for release procedures, versioning conventions, or branch workflow documentation. If found, follow those instead

### Step 1: Commit

Follow the `__commit` skill's steps to commit the current changes.

- If there are no uncommitted changes, skip this step and proceed to Step 2
- Execute all steps of the `__commit` skill (state assessment, convention check, analysis, staging, commit, verification)
- Proceed to the next step once the commit is complete

### Step 2: PR creation and merge

#### Step 2a: Feature branch → integration branch PR

1. Push the current branch to the remote:

```bash
git push -u origin <feature-branch-name>
```

2. Check whether a PR for this branch already exists:

```bash
gh pr list --head <feature-branch-name> --base <integration-branch-name> --json number,title,url,state
```

3. If no PR exists, create one. Follow any PR templates or title conventions defined by the repository:

```bash
gh pr create --base <integration-branch-name> --head <feature-branch-name> --title "<title>" --body "<body>"
```

4. **Request user approval**: Present the PR URL and merge method (squash merge), then use the `AskUserQuestion` tool to offer:

- **Proceed with squash merge** — execute squash merge
- **Change merge method** — ask the user for their preferred merge strategy
- **Keep the PR without merging** — stop here; skip all remaining steps
- **Cancel** — close the PR and stop

5. After approval, merge the PR:

```bash
gh pr merge <PR-number> --squash --delete-branch
```

#### Step 2b: Integration branch → `main` PR (only when integration branch ≠ `main`)

Skip this step if the integration branch is `main`.

1. Create a PR from the integration branch to `main`:

```bash
gh pr create --base main --head <integration-branch-name> --title "<title>" --body "<body>"
```

2. **Request user approval**: Present the PR URL and merge method (merge commit), then use the `AskUserQuestion` tool to offer:

- **Proceed with merge commit** — execute merge commit
- **Change merge method** — ask the user for their preferred merge strategy
- **Keep the PR without merging** — stop here
- **Cancel** — close the PR and stop

3. After approval, merge the PR:

```bash
gh pr merge <PR-number> --merge
```

### Step 3: Sync local branches

After the merge is complete, sync the local repository:

```bash
git checkout <integration-branch-or-main>
git pull origin <integration-branch-or-main>
```

### Step 4: Version tagging (only when `--tag` is specified)

Skip if the `--tag` option (or implicit activation via `--publish`) is not set.

#### Step 4a: Parse existing tags and determine version

1. From the tag list obtained in Step 0, identify the latest version tag
2. Infer the tag naming convention from the repository's existing tags (e.g., `v1.2.3`, `1.2.3`, `v1.2.3-rc1`)
3. Infer the version number format (semver / rc format) from existing tags

#### Step 4b: Calculate the next version

Unless the user specifies a version explicitly, calculate using the following default logic:

- **Normal release**: increment patch (e.g., `v1.2.3` → `v1.2.4`)
- **RC (release candidate)**: if the latest tag is an rc, increment the rc number (e.g., `v1.2.4-rc1` → `v1.2.4-rc2`)
- **RC ceiling**: rc goes up to 9. After `rc9`, increment patch and reset to `rc0` (e.g., `v1.2.4-rc9` → `v1.2.5-rc0`)
- If the user explicitly provides a version number, use that instead

#### Step 4c: Create the tag

**Request user approval**: Present the calculated version and use the `AskUserQuestion` tool to offer:

- **Proceed with this version** — create the tag with the proposed version
- **Change version** — let the user specify a different version
- **Skip tagging** — do not create a tag

After approval:

```bash
git tag <version>
```

### Step 5: Push

Push the branch and tag (if any) to the remote.

**Request user approval**: Present what will be pushed (branch, tag if applicable) and use the `AskUserQuestion` tool to offer:

- **Push** — execute the push
- **Cancel** — stop without pushing

After approval:

```bash
git push origin <branch-name>
```

If a tag was created:

```bash
git push origin <version-tag>
```

### Step 6: Publish (only when `--publish` is specified)

Skip if the `--publish` option is not set.

**Request user approval**: Present the tag to be published and use the `AskUserQuestion` tool to offer:

- **Publish** — execute publish
- **Cancel** — stop without publishing

After approval, publish using the appropriate method for the repository:

- **GitHub**: Create a GitHub Release
  ```bash
  gh release create <version-tag> --title "<version-tag>" --generate-notes
  ```
- **npm**: Run `npm publish` (if a `package.json` exists)
- **Other**: Follow the publish procedure described in the repository's documentation / conventions

If the publish method is unclear, ask the user.

### Step 7: Report results

Once all steps are complete, report the following to the user:

- Summary of executed steps
- Commit hash
- PR URL(s) (if created)
- Tag created (if any)
- Publish result (if executed)

---

## Notes

- Every destructive or externally-visible operation (PR merge, tag creation, push, publish) requires explicit user approval. Do not execute automatically without confirmation
- Do not use `--amend` or `--no-verify` (consistent with the `__commit` skill's policy)
- Do not force push
- If an error occurs, stop at that point and report the error to the user. Do not attempt automatic recovery (rollback, etc.)
- Infer the tag version format (semver / rc) and naming convention (`v` prefix, etc.) from the target repository's existing tags
- Whenever this skill conflicts with rules defined by the target repository, always defer to the repository (see the "Precedence over target-repository rules" section)
