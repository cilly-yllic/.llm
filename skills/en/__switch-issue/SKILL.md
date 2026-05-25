---
name: __switch-issue
description: Identify an Issue from a number or URL and switch to the corresponding branch (creating a new one if needed); optionally chain --resume to restore context
user-invocable: true
---

# switch-issue

A skill that identifies the target Issue from an Issue number or URL given as argument, and switches to the working branch for that Issue (creating a new branch if none exists).

Issue trackers vary by repository (GitHub Issues, Linear, Jira, Notion, etc.). This skill does not assume any specific service — it either infers the service from the URL or identifies it from the repository's LLM files, skills, and documentation.

When `--resume` / `-r` is supplied, after switching the branch this skill continues by running `__resume-branch-context` to restore the working context from PR, Issue, and commit history.

---

## Precedence over target-repository rules

Whenever any part of this skill (identifying the Issue tracker, URL parsing, branch naming rules, branch search method, handling of uncommitted changes, main branch determination, interpretation of `-b` / `-r` options, etc.) conflicts with rules defined by the target repository's LLM files, skills, documentation, or conventions, **always defer to the target repository's rules**. The steps here are generic defaults and must not override repository-specific policy.

Watch out for conflicts such as:

- The repository defines its own issue-switching / branch-creation skill or workflow → follow that skill/workflow and skip the corresponding steps in this skill
- The repository specifies a non-GitHub issue tracker (Linear, Jira, Notion, etc.) → replace `gh issue view` with the corresponding MCP tool / CLI / API
- The repository defines a branch naming convention (prefix, position of the Issue number, slug rules, allowed characters, max length, etc.) → it takes precedence over this skill's generic default (`issue-<number>-<slug>` style)
- The repository defines logic for parsing Issue numbers from branch names or vice versa → it takes precedence over this skill's inference
- The repository defines a main-branch policy (default branch, develop branch, etc.) → it takes precedence over this skill's priority (`default → main → master`)
- The repository defines how uncommitted changes should be handled (auto-stash, force commit, switch forbidden, etc.) → it takes precedence over this skill's "ask the user" flow
- The repository defines custom semantics for options like `--branch` / `--resume` → follow those

When in doubt, do not act unilaterally — ask the user.

---

## Arguments and options

Expected invocation:

```
/__switch-issue <issue-number-or-url> [options]
```

### Required argument

- `<issue-number-or-url>` — the Issue to switch to. **Required**. If missing, abort and prompt the user.
  - Number examples: `64`, `#64`, `PROJ-123` (Jira/Linear-style key)
  - URL examples: `https://github.com/owner/repo/issues/64`, `https://linear.app/team/issue/TEAM-123/...`, `https://company.atlassian.net/browse/PROJ-123`

### Options

- `-b <branch>` / `--branch <branch>` — When creating a new branch, use `<branch>` as the **source branch**. If `-b` is given with no value, use the repository's main branch.
- `-r` / `--resume` — After the branch switch completes, chain `__resume-branch-context` to restore context.

Also detect equivalent natural-language instructions ("also resume", "branch off develop", etc.) and treat them like the corresponding flag.

---

## Steps

### Step 1: Parse arguments

Extract the Issue identifier and options:

1. **Issue identifier**: first positional argument, or any explicitly passed value
   - Full URL → go to Step 2 for URL parsing
   - Bare number (`64`, `#64`) or key form (`PROJ-123`) → go to Step 3
2. **`-b` / `--branch`**: record whether a value is present (value / no value / not specified — three states)
3. **`-r` / `--resume`**: record presence

If no Issue identifier is found, error out and ask the user to supply a number or URL.

### Step 2: Identify the tracker from the URL

If the argument is a URL, infer the service and Issue identifier from the host and path:

| Host / pattern                         | Service       | Identifier                      |
| -------------------------------------- | ------------- | ------------------------------- |
| `github.com/<owner>/<repo>/issues/<n>` | GitHub Issues | `#<n>` (repo: `<owner>/<repo>`) |
| `linear.app/<team>/issue/<KEY>/...`    | Linear        | `<KEY>`                         |
| `*.atlassian.net/browse/<KEY>`         | Jira          | `<KEY>`                         |
| `notion.so/...`                        | Notion        | page ID / title                 |
| Other                                  | Unknown       | URL as-is                       |

Once the service is determined, retrieve the Issue (Step 4) and proceed to Step 5. If the service cannot be determined, ask the user which tracker the URL belongs to.

### Step 3: Identify the tracker from a bare number / key

When given only a number or key, identify the repository's Issue tracker in this priority order:

1. **Skill files in the repository**: any skill under `.claude/skills/` or `skills/` related to Issue management — follow its instructions
2. **LLM files**: `CLAUDE.md`, files under `.claude/`, `AGENTS.md`, or other LLM instruction files specifying the tracker (Linear, Jira, GitHub, Notion, etc.)
3. **Repository docs**: `CONTRIBUTING.md`, `README.md`, files under `docs/` mentioning the issue tracker
4. **MCP tools / CLIs**: available MCP tools (Linear, Jira, etc.) or repository-specific CLI wrappers
5. **Search the identified tracker**: query the tracker by number/key and adopt the Issue if found
6. **Fallback**: if the repo is on GitHub (`git remote -v` contains `github.com`), try GitHub Issues
7. **Otherwise**: ask the user which tracker the Issue belongs to

If the key has a project prefix (e.g., `PROJ-123`), prefer Linear / Jira–style trackers.

### Step 4: Retrieve the Issue

Fetch the Issue from the identified service with the identifier. Common commands:

#### GitHub Issues

```bash
gh issue view <number> --json number,title,body,state,labels,url
```

#### Linear

Use available MCP tools (`mcp__linear__*`) or the appropriate CLI.

#### Jira

Use the MCP tool / CLI / API specified by the repository.

#### Other

Follow whatever the LLM files or skills specify.

At minimum, capture the title and state (open / closed / in progress, etc.) for the user confirmation in Step 7.

If the Issue is closed, surface that fact explicitly (whether to proceed is the user's call).

### Step 5: Search for existing branches

Look for branches already dedicated to this Issue — **both locally and on remotes**.

#### 5a. Build the search pattern

Combine the following keywords:

- Issue number (`64`, `123`)
- Issue key (`PROJ-123`, `TEAM-456`)
- Common prefixed forms: `feature-<number>`, `feature/<number>`, `<number>-`, `<number>/`, `<key>-`, `<key>/`

If the repository's LLM files / skills / existing branches reveal a naming convention, prefer that pattern.

#### 5b. Local branches

```bash
git branch --list | grep -iE '(^|/|-|_)(<number>|<key>)(-|_|/|$)'
```

Or filter the output of `git for-each-ref --format='%(refname:short)' refs/heads/` by identifier.

#### 5c. Remote branches

```bash
# Refresh remote tracking refs (non-destructive)
git fetch --prune

# Search remote branches
git branch -r --list | grep -iE '(^|/|-|_)(<number>|<key>)(-|_|/|$)'
```

`git ls-remote` is also acceptable.

#### 5d. Merge results

Combine local and remote results, deduplicating. Treat `origin/foo` and `foo` as the same when they have a tracking relationship.

### Step 6: Decide between switching and creating

Combine Step 5 results with the `-b` state to decide:

| `-b` state           | Existing branches | Action                                                                                         |
| -------------------- | ----------------- | ---------------------------------------------------------------------------------------------- |
| Not given            | 0                 | Error: instruct the user to either supply `-b` to create one or prepare an existing branch     |
| Not given            | 1                 | **Auto-switch** (no extra confirmation here; final confirmation in Step 7)                     |
| Not given            | Multiple          | `AskUserQuestion` — **pick from the list** (no "create new" option)                            |
| `-b <name>`          | 0                 | **Create** from `<name>`                                                                       |
| `-b <name>`          | 1 or more         | `AskUserQuestion` — switch to one of the existing branches, or create new from `<name>`        |
| `-b` only (no value) | 0                 | Create from the **main branch**                                                                |
| `-b` only (no value) | 1 or more         | `AskUserQuestion` — switch to one of the existing branches, or create new from the main branch |

#### 6a. Determine the main branch (when creating with bare `-b`)

1. **Repository's default branch** takes top priority
   ```bash
   gh repo view --json defaultBranchRef --jq '.defaultBranchRef.name'
   ```
2. If unavailable, try **`main`**
3. If `main` does not exist, try **`master`**
4. Otherwise, ask the user which branch to use

#### 6b. Build the new branch name

Apply naming conventions in this priority:

1. Conventions documented in LLM files / skills / docs
2. Conventions inferred from recent existing branches (e.g., from `feature/123-add-login`, `fix/PROJ-456-bug` infer prefix and slug style)
3. If nothing is found, propose the generic default `feature-<number>-<slug>`
   - The slug is the Issue title kebab-cased, normalized to alphanumeric + hyphen, truncated to ~50 chars
   - If a slug cannot be built (e.g., non-ASCII title), fall back to `feature-<number>` only

Always show the proposed branch name in Step 7 and allow the user to edit it.

### Step 7: User confirmation and handling uncommitted changes

Before switching / creating, show the user:

- Target Issue (number / key, title, state, URL)
- Planned action (switch to existing `<name>`, or create `<new-name>` from `<source>`)
- Whether `--resume` was requested

Use `AskUserQuestion` to offer "Execute / Edit branch name / Cancel".

#### Detect uncommitted changes

Before executing the switch:

```bash
git status --porcelain
```

If there are any uncommitted changes (staged, unstaged, or untracked), use `AskUserQuestion` to offer:

- **Stash and switch** — run `git stash push -u -m "switch-issue <identifier>"`, then switch. Surface the stash name afterward
- **Commit first, then switch** — hand off to the user and abort this skill (ask them to re-invoke)
- **Try switching as-is** — let Git decide (will fail on conflict; prompt to re-decide)
- **Cancel** — abort the switch

If the repository's LLM files / skills define a policy for uncommitted changes, defer to that instead.

### Step 8: Execute the switch

Carry out the action decided in Steps 6–7.

#### Switch to an existing branch

Local candidate:

```bash
git checkout <branch>
```

Remote-only candidate:

```bash
git checkout -b <branch> origin/<branch>
# or, with newer Git that auto-creates tracking branches:
git switch <branch>
```

#### Create a new branch

Make sure the source branch is up to date (`git fetch` first if needed), then:

```bash
git checkout <source-branch>   # explicit move for safety
git pull --ff-only             # update; report failure to the user
git checkout -b <new-branch>
```

If updating the source branch fails (diverged, conflict, etc.), report to the user and ask how to proceed. Never run `--force` operations on your own initiative.

#### Verify after switching

```bash
git rev-parse --abbrev-ref HEAD
git status --short --branch
```

Confirm that the switch landed where intended.

### Step 9: Restore context on `--resume`

Only if `--resume` / `-r` was supplied at Step 1 (or the user gave an equivalent natural-language instruction), after Step 8 completes, **run the `__resume-branch-context` skill**.

Pass its output (PR / Issue / commit-history summary) to the user verbatim.

If not requested, skip this step.

### Step 10: Report results

Finally, report concisely:

- Target Issue: number / key, title, URL, state
- Action taken (existing branch switch / new branch creation, source branch)
- Current branch name
- If changes were stashed: the stash name (visible via `git stash list`)
- If `--resume` ran: pointer to the restored context
- Any failures or skips, with reasons

---

## Notes

- The Issue identifier (number or URL) is **required**. Do not proceed without it
- Respect the repository's chosen Issue tracker; do not assume GitHub Issues
- Branch naming conventions in the repository take priority over the skill's defaults
- Always search both local and remote branches (avoid missing remote-only candidates)
- `git fetch --prune` is non-destructive but can be slow. It is acceptable to skip when clearly offline or remote-less
- Do not stash or discard uncommitted changes without explicit user consent
- Destructive operations (`git checkout -- `, `git reset --hard`, etc.) require explicit user authorization
- Closed Issues are still valid switch targets; report the state as info but do not block
- Never auto-run `__resume-branch-context` when `--resume` was not requested
- Whenever this skill conflicts with rules defined by the target repository, always defer to the repository (see "Precedence over target-repository rules")
