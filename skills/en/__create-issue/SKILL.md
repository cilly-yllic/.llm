---
name: __create-issue
description: Create an appropriate issue based on the user's request and the repository's conventions (supports categorizing/splitting multi-topic input and de-duplication against existing issues)
user-invocable: true
---

# create-issue

A skill that analyzes the user's request and creates an issue following the issue-tracking service and conventions specified by the repository.

When the input contains multiple topics, the skill categorizes them, proposes a split, and asks the user whether to file them as separate issues or merge them into one. By default it also searches existing issues for duplicates and, if any are found, asks whether to append, merge, or still create a new issue.

The issue tracker varies by repository (GitHub Issues, Linear, Jira, Notion, others). This skill does not assume a specific service — it identifies which service to use from the repository's LLM files, skills, and documentation.

---

## Precedence over target-repository rules

Whenever any part of this skill (service selection, templates, split policy, duplicate check, append/merge, handling of closed issues, option behaviors, etc.) conflicts with rules defined by the target repository's LLM files, skills, documentation, or conventions, **always defer to the target repository's rules**. The steps in this skill are generic defaults and must not override repository-specific policy.

Watch out for conflicts such as:

- The repository defines its own issue-creation skill or workflow → follow that skill/workflow and skip the corresponding steps in this skill
- The repository mandates a split policy (e.g. "one issue per change", "group related items under an Epic") → align the Step 3.5 proposal with that policy
- The repository forbids editing existing issue bodies (e.g. "comment-only updates allowed") → drop the merge/reopen behaviors from Step 3.6 and Step 8 and limit operations to those permitted (comments, new issues, etc.)
- The repository mandates a mandatory duplicate check → even when `--skip-exists` is specified, notify the user of the conflict with policy and confirm before proceeding
- The repository defines label / assignee / title conventions → take precedence over the generic examples in this skill

When in doubt, do not act unilaterally — ask the user.

---

## Arguments and options

The skill expects input in the following form:

```
/__create-issue [options] <content to file as issue(s)>
```

### Options

- `--skip-exists` — completely skip the existing-issue duplicate check (Step 3.6) and proceed to create a new issue without searching. Use when speed matters or you want to guarantee a fresh issue.
- Natural-language equivalents are also accepted (e.g. "skip duplicate check", "no dedup", "don't search existing issues") and should be detected and treated the same as the flag.

### Input content

- Accepts a single topic (one bug, one feature request, etc.) or a longer free-form text mixing multiple bullet points / paragraphs covering different topics.
- If the AI determines the input contains multiple distinct topics, Step 3.5 will present a categorization and split proposal.

---

## Steps

### Step 1: Identify the issue-tracking service

Identify the issue-tracking service used by the repository, in the following priority order:

1. **Skill files in the repository**: If there is an issue-creation/management skill under `.claude/skills/` or `skills/`, follow that skill's instructions (do not apply the subsequent steps of this skill)
2. **LLM files**: Check `CLAUDE.md`, files under `.claude/`, `AGENTS.md`, and other LLM instruction files for any specification of the issue tracker (Linear, Jira, GitHub, Notion, etc.) or instructions on how to create issues
3. **Repository documentation**: Check `CONTRIBUTING.md`, `README.md`, and files under `docs/` for any mention of where to report issues or the issue workflow
4. **MCP tools / CLIs**: Check whether any MCP tools (Linear, Jira, etc.) or repository-specific CLI wrappers are defined
5. **If none of the above**: After confirming this is a GitHub repository (`git remote -v` contains `github.com`), default to GitHub Issues. If it isn't a GitHub repository, ask the user which service to use

The tools/commands used in subsequent steps depend on the identified service. This skill describes the GitHub Issues flow; substitute the corresponding MCP tools / CLIs / APIs for other services.

### Step 2: Collect repository conventions and templates

Collect conventions and templates according to the service identified in Step 1.

#### For GitHub Issues

Investigate the following **in parallel**:

1. Check for **issue templates**:
   - Template files under `.github/ISSUE_TEMPLATE/` (e.g. `bug_report.md`, `feature_request.md`)
   - `.github/ISSUE_TEMPLATE/config.yml` (template settings)
   - `.github/ISSUE_TEMPLATE.md` (single template)
   - `docs/issue_template.md`
2. **Reference existing issues**: If no template exists, fetch a few recent issues to infer the writing style and title conventions:
   ```bash
   gh issue list --limit 10 --state all --json number,title,labels,body
   ```
3. Retrieve the **list of available labels**:
   ```bash
   gh label list --json name,description,color
   ```

#### For other services

- Follow the conventions documented in LLM files / documentation (required fields, label/tag conventions, how to assign priority, how to assign owners, etc.)
- Fetch existing issues using the service's tooling to infer the writing style

### Step 3: Analyze the user's request

First, parse the arguments and detect whether the `--skip-exists` flag or an equivalent natural-language instruction is present. The result is referenced by later steps.

Then, from the user's input, determine:

- **Type of issue**: bug report / feature request / task / question / documentation improvement / other
- **Scope**: which component or feature it pertains to
- **Urgency / priority**: only if the user explicitly stated it
- **Number of topics contained**: single or multiple (if multiple, proceed to Step 3.5)

If information is insufficient, use the `AskUserQuestion` tool to gather what's needed. Examples of what to clarify:

- Bug reports: reproduction steps, expected behavior, actual behavior, environment
- Feature requests: the problem to solve, proposed solution, alternatives considered
- Tasks: the goal to achieve, acceptance criteria

Do not ask unnecessary questions when the user has already provided sufficient information.

### Step 3.5: Categorize and propose a split

Decide whether the input plausibly contains multiple distinct topics. Signals to look for:

- The input uses bullet points or numbered lists enumerating multiple items
- Topic shifts via connectors such as "also", "additionally", "and", "by the way"
- A mix of issue types (bug / feature request / task)
- The topics span multiple components or features

#### If judged to be a single topic

Proceed to Step 3.6 (no split proposal).

#### If judged to contain multiple topics

The AI assembles a "categorization and split proposal" and presents it. Show:

- The list of detected topics and the category for each (bug / feature request / task, etc.)
- The recommended split (e.g. "split into 3 issues", "consolidate by category into 2 issues", "file as a single combined issue") and the rationale

Use the `AskUserQuestion` tool to offer:

- **Proceed as proposed** — adopt the suggested split
- **File as a single issue** — combine everything into one issue instead of splitting
- **Revise** — incorporate feedback and regenerate the split proposal
- **Cancel** — abort

Once the split is finalized, the subsequent steps run **per issue candidate**.

### Step 3.6: Duplicate check against existing issues (skipped by `--skip-exists`)

If `--skip-exists` (or an equivalent natural-language instruction) was detected in Step 3, skip this step entirely and proceed to Step 4.

Otherwise, for each issue candidate finalized in Step 3.5, search existing issues for duplicates or related ones.

#### How to search

Use the tooling for the identified service. Build the query from the candidate's title, key terms, and target component names.

For GitHub Issues:

```bash
gh issue list --state all --search "<keywords>" --limit 20 --json number,title,state,labels,url
```

For other services, run an equivalent search via the corresponding MCP tool / CLI / API.

#### Evaluation and confirmation

Drop clearly unrelated results and have the AI evaluate the remaining candidates for similarity.

- **If no similar issue is found**: confirm the candidate for creation as a new issue, and move on to the next candidate (or Step 4)
- **If similar issues are found**: present the issue number, title, state, and URL, then use `AskUserQuestion` to offer:
  - **Append to the existing issue** — add the content as a comment
  - **Merge into the existing issue** — update the existing issue body to incorporate the new content (for closed issues, also confirm whether to reopen)
  - **Create as a new issue** — keep only a cross-reference to the related issue and create new
  - **Skip this candidate** — do not create anything for this topic

If append/merge is selected, prepare the update content for the target issue and proceed to Step 7 for user confirmation (Steps 4–6 are run as needed for the merge target).

### Step 4: Investigate related code (when needed)

If the issue relates to the codebase, perform the following **as needed**:

- Bug reports: read the relevant code to gather material for hypothesizing the cause
- Feature requests: identify existing related features/components and assess the impact area
- Refactoring / improvement proposals: read the current state of the target code to make improvement points concrete

If the scope of investigation is broad, delegate it to the `Agent` tool (`subagent_type: Explore`).

### Step 5: Compose the issue body

Compose the issue body following the conventions and templates collected in Step 2.

#### When a template exists

1. Select the template best suited to the user's request (if multiple)
2. Fill in each section of the template (form fields in YAML frontmatter or markdown sections)
3. Respect the default values for `labels`, `assignees`, etc. specified in the template's frontmatter
4. Do not leave template comments (`<!-- -->`) or placeholders in the final body — they are instructions for the author

#### When no template exists

Follow any guidance in the repository's LLM files. Otherwise, use the following baseline structure:

**For a bug report**:

```markdown
## Overview

<Brief description of the bug>

## Steps to reproduce

1. ...
2. ...

## Expected behavior

<What should happen>

## Actual behavior

<What actually happens>

## Environment

- OS / version / related info

## Additional context

<Error logs, screenshots, links to related files, etc.>
```

**For a feature request**:

```markdown
## Background / problem

<Why this feature is needed>

## Proposal

<How to solve it>

## Alternatives

<Other options considered>

## Additional context

<Related information>
```

**For a task**:

```markdown
## Goal

<What you want to achieve>

## Background

<Why this task is needed>

## Acceptance criteria

- [ ] ...
- [ ] ...

## References

<Reference links, etc.>
```

#### Adding Mermaid diagrams (optional)

If the service supports Mermaid notation (GitHub Issues, some Linear views, etc.), include a diagram when:

- The discussion centers on a processing flow across multiple components → **sequence diagram**
- A proposal involving architecture or data model → **class diagram** or **ER diagram**
- A proposal involving workflows or state transitions → **flowchart** or **state diagram**

Omit diagrams when they would be redundant (e.g., docs-only changes, trivial typo fixes), or when the service does not support Mermaid.

### Step 6: Decide on title and metadata

#### Title

- Follow repository conventions (prefix, issue-type tag, component name, etc.)
- If no convention exists, follow the style of existing issues
- Express the content concisely (so it's instantly clear what the issue is about)
- Match the language of existing issues in the repository

#### Labels / Tags

Select labels/tags from the list obtained in Step 2 that match the issue's content. If the chosen template automatically applies labels, prioritize those.

Do not force-apply labels when no matching one exists.

#### Assignees / Milestone / Project / Priority

- Set only when the user has explicitly specified them
- Follow defaults specified by the template if any
- Otherwise, do not set them (do not auto-assign)

### Step 7: User confirmation

Before creating the issue(s), present the generated title, body, labels, etc. to the user. If Step 3.5 split the input into multiple candidates, present them together as a batch (do not confirm them one-by-one).

What to show:

- The issue-tracking service to be used
- For each candidate:
  - Operation type (create new / append to existing / merge into existing)
  - Target issue number and URL (for append/merge)
  - Title
  - Body (preview)
  - Labels / tags to be applied
  - Assignee / milestone / priority (if any)

Use the `AskUserQuestion` tool to offer the following choices:

- **Create** — proceed with all operations as shown
- **Revise and create** — incorporate feedback and regenerate
- **Cancel** — do not create

### Step 8: Create or update issues

Use the tool / CLI / API corresponding to the identified service. When there are multiple operations approved in Step 7, execute them sequentially.

#### For GitHub Issues

**Creating a new issue**:

```bash
gh issue create \
  --title "<title>" \
  --body "$(cat <<'EOF'
<body>
EOF
)" \
  --label "<label1>,<label2>" \
  [--assignee "<assignee>"] \
  [--milestone "<milestone>"]
```

**Appending to an existing issue (add a comment)**:

```bash
gh issue comment <issue-number> --body "$(cat <<'EOF'
<append content>
EOF
)"
```

**Merging into an existing issue (update the body)**:

```bash
gh issue edit <issue-number> --body "$(cat <<'EOF'
<updated body>
EOF
)"
```

If merging into a closed issue and the user approved reopening, also run `gh issue reopen <issue-number>`.

#### For other services

- Use the corresponding MCP tool, CLI, or API
- Follow the steps documented in LLM files / skills

#### Common

- If an operation fails because a label, assignee, etc. doesn't exist or is invalid, re-run without that parameter
- If an operation fails for other reasons, report the error to the user. When processing multiple operations, after a failure ask the user whether to continue with the remaining ones or stop

### Step 9: Report the result

After all operations complete, briefly report:

- Per issue: number / ID, URL, title, operation type (create / append / merge)
- Applied labels / tags
- Any failed operations along with the cause
- A summary of skipped duplicate candidates, if any

---

## Notes

- Respect the issue-tracking service specified by the repository. Do not assume GitHub Issues
- Do not expand the user's request beyond what was stated. Do not add unspecified requirements or specs
- Always prioritize the repository's issue templates when they exist
- Do not leave template comments or placeholders in the final body
- Verify that labels, assignees, and milestones exist before specifying them (specifying non-existent ones will fail)
- Do not include sensitive information (API keys, credentials, internal-only info). Warn the user if detected
- Class names, method names, and component names in Mermaid diagrams must match the actual code (do not invent them)
- Never create an issue without user confirmation (always run Step 7)
- Even when the input contains multiple topics, never silently create multiple issues — always run the split confirmation in Step 3.5
- Always run the existing-issue search (Step 3.6) unless `--skip-exists` or an equivalent natural-language instruction is present
- Only append to / merge into an existing issue after user approval. When merging, integrate the prior body rather than overwriting it destructively
- Whenever this skill conflicts with rules defined by the target repository, always defer to the repository (see the "Precedence over target-repository rules" section)
