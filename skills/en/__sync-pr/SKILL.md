---
name: __sync-pr
description: Update an existing Pull Request's title and body to match the latest changes on the current branch. Use after making additional changes post-PR creation.
user-invocable: true
---

# Pull Request Sync Skill

Update an existing PR's title and body to match the latest changes on the current branch.
Use this when code has been modified after the PR was created, to keep the PR body in sync with the current state.
Includes Mermaid diagrams in the PR body based on the changes (GitHub renders them natively).

## Precedence over target-repository rules

Whenever any part of this skill (PR conventions and templates, whether and how to generate Mermaid diagrams, the section-classification heuristics, the PR update tool, push behavior, title conventions, etc.) conflicts with rules defined by the target repository's LLM files, skills, documentation, or conventions, **always defer to the target repository's rules**. The steps in this skill are generic defaults and must not override repository-specific policy.

Watch out for conflicts such as:

- The repository defines its own PR creation/update skill or workflow → follow that skill/workflow and skip the corresponding steps in this skill
- The repository defines PR templates, required sections, or title conventions (prefix, Issue ID format, language) → take precedence over this skill's default structure
- The repository defines Mermaid diagram policy (whether to generate, allowed types, colors/notation, size limits) → take precedence over this skill's defaults (generation conditions, color coding, stereotypes)
- The repository forbids auto-updating PR bodies or editing certain sections → leave those sections alone and update only what is permitted
- The repository specifies a PR update tool other than `gh pr edit` → use that instead
- The repository defines auto-push policy (no auto-push, no direct push to certain branches, signed commits required, etc.) → follow it
- The repository defines reviewer assignment, label workflows, or draft handling → either avoid changing these or limit changes to what the policy allows

When in doubt, do not act unilaterally — ask the user.

## Steps

### 0. Collect repository conventions and retrieve existing PR

#### 0a. Check repository PR conventions

Investigate the following **in parallel** to understand this repository's PR conventions:

1. **Check for PR templates**:
   - `.github/PULL_REQUEST_TEMPLATE.md`
   - Under `.github/PULL_REQUEST_TEMPLATE/`
   - `docs/pull_request_template.md`
2. **Check LLM files and skill files**:
   - Check `CLAUDE.md`, files under `.claude/`, and other LLM instruction files for PR body guidelines, section structure, title conventions (prefixes, Issue ID format, etc.)
3. If conventions are found, follow them. If not, treat the existing PR body structure as the convention

#### 0b. Retrieve existing PR and parse sections

1. Retrieve the PR associated with the current branch:

```bash
gh pr view --json number,title,body,url,isDraft,labels,baseRefName
```

2. If no PR is found, display an error message and exit
3. Parse the existing PR body by `##` headings into sections. Each section includes all text from the heading line to just before the next `##` heading (including image URLs, links, and comments)

### 1. Collect and analyze changes

Use the `baseRefName` obtained in Step 0b as the base branch.

#### 1a. Identify information needed for the PR body

Based on the conventions collected in Step 0a, identify what information is needed to update the PR body. Use the following priority:

1. **If the repository has a PR creation skill**: Follow that skill's information collection and analysis items. If the skill uses subagents, also reference its prompt structure
2. **If the repository's LLM files specify a PR body format**: Reverse-engineer the information needed to fulfill that format
3. **If a PR template exists**: Reverse-engineer the information needed to fill each section of the template
4. **If none of the above exist**: Collect the following basic information:
   - Changed file list and diff statistics
   - Commit list
   - Purpose and summary of changes
   - Scope of impact
   - Whether there are breaking changes
   - Test status

#### 1b. Collect change information

Use **Agent tool (`subagent_type: general-purpose`)** to launch a subagent that collects and analyzes the information identified in Step 1a.

Include the following in the subagent prompt:

- Git commands to get diffs against the base branch (`git fetch`, `git diff`, `git log`, etc.)
- Analysis instructions corresponding to the required information identified in Step 1a
- Instructions to read not only changed files but also referenced related files to understand accurate relationships

#### 1c. Integrate analysis results

After receiving the subagent's results, determine the following:

- **Purpose of changes**: What this PR is trying to achieve, based on commit messages and diffs
- **Type of change**: Feature development, specification change, bug fix, refactoring, or other
- **Scope of impact**: Which packages/features are affected
- **Breaking changes**: Whether there are API changes, DB schema changes, config file changes, etc.

### 2. Generate Mermaid diagrams

If the repository's PR creation skill or LLM files have conventions about diagrams (generation conditions, types, notation rules, etc.), follow them.
If no conventions exist, use the following default rules to generate diagrams.

Generate diagrams in Mermaid notation based on the information received from the subagent in Step 1b.

#### Conditions for generating diagrams

Generate diagrams when any of the following apply:

- Classes or interfaces were added/changed -> Generate a **class diagram**
- Call flows between multiple components were changed -> Generate a **sequence diagram**
- CI/CD workflow files were changed -> Generate a **workflow diagram (Before/After)**

**Skip** diagrams entirely (omit the section) in these cases:

- Documentation-only changes
- Config file changes other than CI/CD (`.gitignore`, `.prettierrc`, etc.)
- Minor fixes within a single file (typo fixes, constant value changes, etc.)
- Test code-only changes

#### Class diagram

A diagram showing the structure and relationships of classes/interfaces related to the changes.
The goal is for reviewers to see at a glance "what was added/changed and how it connects to existing code."

**Scope**:

- Center on changed classes/interfaces
- Include their direct relations (parent classes, implemented interfaces, injected dependencies)
- Do not include classes unrelated to the changes

**Distinguishing new/modified**:
Use stereotypes + color coding so reviewers can immediately identify which items were added/changed in this PR:

- Newly added -> `<<new>>` stereotype + green background (`style ClassName fill:#d4edda,stroke:#28a745,color:#155724`)
- Modified existing -> `<<modified>>` stereotype + yellow background (`style ClassName fill:#fff3cd,stroke:#ffc107,color:#856404`)
- Context-only existing classes -> No stereotype, no style (default color)

**Notation**:

- Only include properties/methods necessary to understand the changes (no need to list all methods)
- Access modifiers: `+` public, `-` private, `#` protected
- Relationships: `<|--` inheritance, `<|..` implementation, `-->` dependency (DI, etc.)
- Use `class` declarations for class names containing generics or special characters
- Place `style` directives together after class definitions and relationships

**Example**:

```
classDiagram
    class Item {
        <<new>>
        +name: string
        +value: number
        +description?: string
    }
    class ItemService {
        <<modified>>
        -itemRepository: ItemRepository
        +getItem(id: string) Item
        +listItems(filter: Filter) Item[]
    }
    class ItemRepository {
        +findById(id: string) Item
        +save(item: Item) void
    }
    ItemService --> ItemRepository : uses
    ItemService ..> Item : returns

    style Item fill:#d4edda,stroke:#28a745,color:#155724
    style ItemService fill:#fff3cd,stroke:#ffc107,color:#856404
```

#### Sequence diagram

A diagram showing the request/processing flow through the changed parts.
The goal is for reviewers to follow "how requests flow with this change."

**Scope**:

- Show processing flows that were newly added or modified by the changes
- Do not include existing unchanged flows

**Notation**:

- Name participants by component type (e.g., `Controller`, `Service`, `Repository`, `DB`)
- Use actual method names for method calls
- Use `alt`/`else` for conditionals, `loop` for loops, `opt` for optional blocks as appropriate
- Only show error handling branches with `alt` when it is the key point of the change

**Example**:

```
sequenceDiagram
    participant Client
    participant Controller
    participant Service
    participant Repository
    participant DB

    Client->>Controller: POST /resource
    Controller->>Service: processRequest(id)
    Service->>Repository: findById(id)
    Repository->>DB: SELECT FROM table
    DB-->>Repository: data
    Repository-->>Service: Entity
    alt found
        Service->>Repository: save(entity)
        Service-->>Controller: Result
    else not found
        Service-->>Controller: throw NotFoundException
    end
    Controller-->>Client: 200 OK / 404
```

#### Workflow diagram (CI/CD changes)

A diagram showing job dependency changes before and after when CI/CD config files are modified.
The goal is for reviewers to see at a glance "how the CI pipeline structure changes."

**Structure**: Place two flowcharts side by side: Before (pre-change) and After (post-change).

**Notation**:

- Use `flowchart LR` (left to right) to express job dependencies
- Use job names as-is for nodes
- Arrows (`-->`) represent `needs` dependencies
- Before diagram: highlight deleted/renamed jobs in red (`style nodeName fill:#f8d7da,stroke:#dc3545,color:#721c24`)
- After diagram: highlight added/renamed jobs in green (`style nodeName fill:#d4edda,stroke:#28a745,color:#155724`)
- Leave unchanged jobs in default color

#### Size limits

To avoid overly large diagrams that become hard to read, keep to these guidelines:

- Class diagrams: 10 classes or fewer
- Sequence diagrams: 15 steps or fewer
- Workflow diagrams: 15 jobs or fewer per diagram

### 3. Diff-update existing PR body

Do not fully overwrite the existing PR body. Instead, update it section by section.
This prevents loss of image URLs, links, and comments manually added by the user.

#### Section classification method

Classify each section as **update target** or **preserve target** based on the PR template and repository conventions obtained in Step 0a.

If conventions or templates do not explicitly specify, use the following heuristics:

**Update targets** (sections that can be auto-generated from code changes):

- Change summary/overview (e.g., Summary, Changes)
- Change type/category (e.g., Type of Change)
- Diagrams/architecture (e.g., Diagrams, Architecture)
- Compatibility (e.g., Breaking Changes)
- Review focus areas (e.g., Review Points)
- Test items (e.g., QA, Test Plan)

**Preserve targets** (sections likely to contain manual user additions):

- Link collections (e.g., Related Links)
- Checklists (e.g., Checklist, Verification) — check states may have been changed
- Screenshots/demos (e.g., Screenshots, Demo) — image URLs may have been added
- Verification content (e.g., Verification) — manually written
- Design review (e.g., Design Review) — may contain check states or comments

**When in doubt**: If a section contains image URLs, checkboxes (`- [x]`/`- [ ]`), or text that appears to have been manually added, **preserve** it.

#### Assembly method

1. Use the existing PR body's section structure (parsed in Step 0b) as the foundation
2. Replace only the update target sections with new content
3. Insert preserve target sections with their existing content as-is
4. If a section not in the existing PR body is newly needed (e.g., adding a diagrams section), insert it at an appropriate position
5. If the existing PR body contains custom sections not defined in the template, keep them in their original position

### 4. Push unpushed commits if any

```bash
# Check diff against remote
git log origin/HEAD..HEAD --oneline

# Push if there are unpushed commits
git push
```

### 5. Update the PR

```bash
gh pr edit <PR number> \
  --title "New PR title" \
  --body "$(cat <<'EOF'
[PR body created above]
EOF
)"
```

### 6. Report results

Once the PR is updated, report the following to the user:

- PR URL
- Updated PR title
- Summary of main changes (diff from the previous PR version)

## Notes

- For PR title prefixes (Issue IDs, ticket numbers, etc.), follow conventions if specified in the repository's LLM files or skill files. If no conventions exist, infer from commit messages or branch names, and maintain any existing prefix on the PR title
- Keep the PR title concise. Match the language to the existing PR title or repository conventions
- If there are breaking changes, explain them clearly in the PR body
- For large changes, be specific about areas that need particular review attention
- Mermaid diagram class names and method names must match actual code (do not use fictional names)
- Do not fully overwrite the existing PR body — use section-level diff updates. Do not delete image URLs, links, screenshots, or comments manually added by the user
- Use `gh pr edit`, not `gh pr create` (this is an update to an existing PR)
- Preserve any custom sections or free-form text in the existing PR body that are not defined in the template
- Whenever this skill conflicts with rules defined by the target repository, always defer to the repository (see the "Precedence over target-repository rules" section)
