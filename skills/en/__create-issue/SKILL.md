---
name: __create-issue
description: Create an appropriate issue based on the user's request and the repository's conventions
user-invocable: true
---

# create-issue

A skill that analyzes the user's request and creates an issue following the issue-tracking service and conventions specified by the repository.

The issue tracker varies by repository (GitHub Issues, Linear, Jira, Notion, others). This skill does not assume a specific service — it identifies which service to use from the repository's LLM files, skills, and documentation.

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

From the user's input, determine:

- **Type of issue**: bug report / feature request / task / question / documentation improvement / other
- **Scope**: which component or feature it pertains to
- **Urgency / priority**: only if the user explicitly stated it

If information is insufficient, use the `AskUserQuestion` tool to gather what's needed. Examples of what to clarify:

- Bug reports: reproduction steps, expected behavior, actual behavior, environment
- Feature requests: the problem to solve, proposed solution, alternatives considered
- Tasks: the goal to achieve, acceptance criteria

Do not ask unnecessary questions when the user has already provided sufficient information.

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

Before creating the issue, present the generated title, body, labels, etc. to the user for confirmation.

What to show:

- The issue-tracking service to be used
- Title
- Body (preview)
- Labels / tags to be applied
- Assignee / milestone / priority (if any)

Use the `AskUserQuestion` tool to offer the following choices:

- **Create** — create the issue as-is
- **Revise and create** — incorporate feedback and regenerate
- **Cancel** — do not create

### Step 8: Create the issue

Use the tool / CLI / API corresponding to the identified service.

#### For GitHub Issues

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

#### For other services

- Use the corresponding MCP tool, CLI, or API
- Follow the steps documented in LLM files / skills

#### Common

- If creation fails because a label, assignee, etc. doesn't exist or is invalid, re-run without that parameter
- If creation fails for other reasons, report the error to the user and let them handle it

### Step 9: Report the result

After the issue is created, briefly report:

- Issue number / ID and URL
- Applied labels / tags
- Title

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
