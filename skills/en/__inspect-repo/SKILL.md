---
name: __inspect-repo
description: Inspect a repository across 7 aspects — spec alignment, design consistency, readability, root-cause handling, security, behavioral correctness, and tests/operations — and produce a severity-ordered report. Changes no code; --create-issues files the findings as Issues
user-invocable: true
options:
  - name: scope
    type: string
    default: ""
    description: Path, module, or feature name to limit the inspection to (default: whole repository)
  - name: focus
    type: string
    default: ""
    description: Check item numbers to focus on (e.g. "2,5,6"; default: all items)
  - name: create-issues
    type: boolean
    default: false
    description: After reporting, file the findings as Issues (uses the __create-issue skill; asks the user before creating)
---

# inspect-repo

A skill that reads the repository's specs, README, related documentation, and existing implementation to understand the project's purpose and design principles, inspects it against 7 check items, and produces a severity-ordered report.

**No code is changed** at this stage. The inspection report is the deliverable; only with `--create-issues` are the reported findings filed as Issues, after user confirmation.

When the spec and the implementation disagree, do not assume the implementation is correct — report it as an item that needs spec clarification.

---

## Precedence over target-repository rules

Whenever any part of this skill (where documentation lives, the commands for tests / builds / static analysis, which operations are permitted, severity levels, report format, the Issue tracker, Issue granularity and templates, etc.) conflicts with rules defined by the target repository's LLM files, skills, documentation, or conventions, **always defer to the target repository's rules**. The steps here are generic defaults and must not override repository-specific policy.

Watch out for conflicts such as:

- The repository defines its own inspection / audit / review skill or checklist → follow that skill or checklist and skip the corresponding items here (this skill's items may be used as supplementary aspects)
- The repository defines commands or environments for tests / builds / static analysis (Docker, a specific Node version, etc.) → they take precedence over this skill's inference
- The repository restricts execution ("certain tests must not run locally", "never access production config files", etc.) → skip those verifications and report them as "not verified"
- The repository defines severity levels (P0–P3, Critical/High/Medium/Low, etc.) → they take precedence over this skill's default levels
- The repository defines an inspection report template or destination (a specific directory, a wiki page, etc.) → follow it
- The repository specifies a non-GitHub issue tracker (Linear, Jira, Notion, etc.) → file Issues there
- The repository defines its own Issue creation skill, templates, or label conventions → follow them instead of, or within, `__create-issue`
- The repository defines how security findings are handled (never in public Issues, a dedicated reporting channel, etc.) → file security findings through that channel

When in doubt, do not act unilaterally — ask the user.

---

## Arguments and options

```
/__inspect-repo [options]
```

### Options

- `--scope <path / module / feature>` — Limit the inspection target. Defaults to the whole repository. If the scope is too large, Step 1 asks the user to prioritize
- `--focus <item numbers>` — Check items to focus on, by number (e.g. `--focus 2,5,6`). Defaults to all items. Obvious problems in other items are still reported
- `--create-issues` — After reporting, file the findings as Issues via the `__create-issue` skill. Always asks the user before creating

Equivalent natural-language instructions (e.g. "inspect only the auth module", "focus on security", "turn the findings into Issues") are detected and treated the same as the flags.

---

## Steps

### Step 1: Preparation and target identification

1. From the repository's LLM files (`CLAUDE.md`, `AGENTS.md`, under `.claude/`), `CONTRIBUTING.md`, CI config, `package.json` / `Makefile` / `pyproject.toml`, etc., identify:
   - Repository-specific inspection / review rules or checklists
   - Commands for tests, builds, lint, type checks, and static analysis
   - Operations that must not be performed; environments and files that must not be accessed
   - The Issue tracker and its conventions (when `--create-issues` is given)
2. Fix the target scope. Follow `--scope` if given; otherwise take in the repository layout (directories, modules, main entry points) and target the whole repository. If it is too large to cover in one pass, propose a priority scope and confirm with the user
3. Record what was and was not covered (used in the Step 5 report)

### Step 2: Understand the project's purpose and design principles

Before reading code, review the following to understand the purpose, requirements, and design principles:

- Specifications, requirements, design documents (`docs/`, `spec/`, `design/`, ADRs, etc.)
- README, CHANGELOG, links to wikis
- Artifacts that express the spec: API schemas, DB schemas, type definitions
- The overall shape of the implementation (directory layout, responsibilities of main modules, data flow)

Summarize what you learned briefly and use it as the yardstick for the inspection. **When the spec and implementation disagree, do not assume the implementation is correct; record it in Step 4 as an item needing spec clarification.**

If specs or documentation are missing or stale, note that and use the intent readable from the code as the yardstick. In that case, state explicitly in the report that the yardstick itself is inferred.

### Step 3: Executable verification

Do not only read code — **within what is executable**, run tests, builds, and static analysis.

1. Run the commands identified in Step 1. Typically:
   - Tests (unit, integration)
   - Build, type checks
   - Lint, format checks
   - Dependency vulnerability checks (`npm audit`, `pip-audit`, `cargo audit`, etc., whichever the repository supports)
2. Record anything that could not be run (environment not set up, credentials required, execution restricted, too slow, etc.) as "not run" with the reason
3. **Do not conclude "no problems" from passing tests alone.** In Step 4, confirm the main code paths and failure behavior by reading the code
4. Record each verification's result (summary of passes, failures, warnings)

**Prohibited** (if the repository is stricter, follow it):

- Writes to external services (creating / updating / deleting data via APIs, sending email, notifications, etc.)
- Operations affecting production, staging, or real data
- Reading or printing production config files, credentials, or secrets
- Code changes (including temporary debugging changes; if unavoidable, always revert after verification and state so in the report)
- Environment-altering operations such as package installation or migrations (unless the user explicitly permits)

### Step 4: Inspection against the check items

Check the 7 items below. With `--focus`, concentrate on the specified items but still report obvious problems found in the others.

Record each finding **only after actually reading the code at the location and confirming the evidence**. Findings based on inference alone must be labeled "not verified".

#### 1. Alignment with the spec and purpose

- Any implementation that strays from the project's purpose or requirements
- Missing required features or processing, unintended behavior, or unnecessary added features

#### 2. Design and processing consistency

- Contradictory assumptions, data formats, or state handling across features / modules
- Processing order and dependencies hold together, with no required steps missing
- Partial success / failure does not leave inconsistent data or half-finished state (transaction boundaries, rollback, compensation)
- No unreachable branches, impossible conditions, infinite loops, or inappropriate circular dependencies
- The end-to-end flow from user action to saved / displayed result holds together

#### 3. Readability and maintainability

- Redundant code, unnecessary processing, duplicated code or functions
- Concentration of responsibilities in a file or function that makes understanding or change hard
- Excessive abstraction, fragmentation, or complex dependencies
- **Do not judge by line count or appearance alone; confirm a concrete maintenance burden.** Do not report anything whose burden cannot be explained

#### 4. Root-cause handling

- Conditionals that merely hide symptoms, swallowed exceptions, ad-hoc patches
- The same underlying cause remaining in other features or code paths
- The fix lives where it belongs, rather than forcing a workaround somewhere else

#### 5. Security and data protection

- Gaps in authentication, authorization checks, or input validation
- Processing that could lead to unauthorized access to other users' data, information leakage, or data loss
- Secrets exposed in code, logs, error messages, etc.
- Verifiable vulnerabilities or dangerous usage in dependencies or configuration

#### 6. Behavioral correctness and impact on existing functionality

- Works correctly not only on the happy path but with empty data, boundary values, invalid input, and network failure
- No defects from rapid repeated actions, duplicate processing, concurrency, or reordering
- Compatibility with existing features, APIs, and stored data is preserved
- No serious performance degradation at expected data volumes and usage levels

#### 7. Tests and operations

- Important behavior and failure behavior are properly verified by tests
- Tests actually detect defects rather than merely mirroring the implementation
- Logs and error handling allow root-cause tracing during incidents
- No gaps in required config changes, data migrations, recovery / rollback procedures

#### Organizing findings

- **Merge findings that share a root cause.** Do not inflate the count
- Sort each finding into one of three groups:
  - **Confirmed defects and risks**: evidence confirmed in code or execution results
  - **Items needing spec clarification**: spec / implementation disagreements, or cases where the spec is unknown and correctness cannot be judged
  - **Optional improvement suggestions**: not defects, but with an explainable concrete maintenance burden or benefit
- **Do not propose preference-only changes or refactoring whose benefit cannot be explained**
- Do not treat inference as fact. Label anything without confirmed evidence "not verified"

#### Fix outlook

Avoid unproductive fixes that chase branches that almost never occur (timing gaps, effectively unreachable else branches) and open new holes or spread into unrelated changes along the way. To do so, **establish the fix outlook for each finding before choosing a recommendation**.

- Establish the outlook by checking:
  - **Frequency and harm**: does it occur in normal use, or almost never? What is the harm when it does, and is it reversible?
  - **Steps to close it**: how would it be fixed, what remains to be done, and would a single fix close it?
  - **Side effects**: would the fix open another hole?
  - **Spread**: which files and features would it reach? Would it touch parts unnecessary for the original purpose?
- From the outlook, recommend one of:
  - **Fix**: occurs in normal use, or **is extremely rare but is expected to be closed by a single fix (just a little more work)**
  - **Leave in a comment and an Issue**: extremely rare, and fixing it is expected to open holes or spread into unnecessary parts. Recording the triggering condition, the harm, and the reason for not fixing in a code comment and an Issue is enough
  - **Needs a decision**: extremely rare but with irreversible harm (data loss, leakage, unintended approval, etc.) and not closable with a small fix. Present the outlook and options (split the scope, redesign, accept) and leave it to the user
- **Do not cut mechanically by frequency or review-round count alone.** Neither "rare, so skip" nor "flagged, so fix" — base it on the outlook
- Apply the same thinking to the inspection itself. If confirming a rare branch is expected to balloon, record it as "not verified" and move on

### Step 5: Report

Report in the following format. If the repository defines a report template or destination, follow it.

#### Severity levels (default)

| Severity   | Criteria                                                                                       |
| ---------- | ---------------------------------------------------------------------------------------------- |
| High       | Leads to data loss / corruption, security breach, outage of core functionality, or unauthorized access |
| Medium     | Defects or inconsistencies under specific conditions, clear spec deviation, impact on existing features |
| Low        | Affects only limited conditions, has an operational workaround, or a concrete maintenance burden |
| Suggestion | Not a defect, but the improvement benefit can be explained                                     |

#### Report format

```
# Inspection report: <repository / scope>

## Summary
- Scope covered: <what was inspected>
- Understood purpose and design principles: <2–3 lines>
- Finding counts: High N / Medium N / Low N / Spec clarification N / Suggestions N

## Confirmed defects and risks (by severity)

### [High] <finding title>
- File / line: `path/to/file.ext:123` (list all if several)
- Check item: <1–7>
- Problem and evidence: <what is wrong; the code / execution result that shows it>
- Triggering condition: <which action, data, or timing causes it>
- Impact on users / operations: <nature and extent of impact>
- Fix outlook: <frequency and harm / closable by a single fix? / opens other holes? / spread>
- Recommended action: Fix / Leave in a comment and an Issue / Needs a decision — <fix approach or reason to leave it; keep concrete changes brief>
- Verification status: verified / not verified (<reason>)

### [Medium] ...

## Items needing spec clarification

### <item title>
- File / line: ...
- What the spec (documentation) says: <quote or summary>
- What the implementation does: <summary>
- Question: <which is correct, how should it be handled>
- Impact: <what happens under each interpretation>

## Optional improvement suggestions

### <suggestion title>
- File / line: ...
- Current burden: <concrete maintenance / operational burden>
- Proposal and benefit: ...

## Scope covered and verification results
- Scope covered: <directories, modules, features>
- Verifications run:
  - <command>: <pass / fail / warnings summary>
  - ...
- Verifications not run: <what and why>

## Not covered and remaining concerns
- Not covered: <directories, features, aspects not inspected, and why>
- Remaining concerns: <things that could not be verified but warrant attention>
```

**Reporting principles**:

- List the most important findings first
- Never declare "no problems" in a way that covers uninspected areas. Even when nothing was found in the covered scope, phrase it as "no problems detected within the covered scope" and state what was not covered
- Keep routine reporting concise; limit detailed logs and code quotes to what evidence requires

### Step 6: Filing Issues (only with `--create-issues`)

Skip when `--create-issues` is not given, but add a one-line note at the end of the report asking whether the user wants the findings filed as Issues.

1. **Propose which findings to file.** By default:
   - All "Confirmed defects and risks"
   - "Items needing spec clarification" (as question / clarification Issues)
   - "Optional improvement suggestions" are excluded unless the user requests them
2. **Decide granularity.** Merge findings sharing a root cause into one Issue; keep independent findings separate. Follow the repository's splitting policy (one Issue per change, Epics, etc.) if any
3. **Check the handling of security findings.** If the repository defines a dedicated security reporting channel (private Issues, security advisories, a specific contact), use it and do not put details in public Issues. If nothing is defined, check whether the repository is public and, if so, ask the user how to handle them
4. **Confirm with the user.** Via `AskUserQuestion`, present the list of findings to file (title, severity, grouping) and offer:
   - **File these Issues**
   - **Adjust the selection** — the user specifies what to include or exclude
   - **Do not file Issues**
5. After approval, follow the `__create-issue` skill to create one Issue per target. Copy the relevant finding from the report into each (location, problem and evidence, triggering condition, impact, fix outlook, recommended action, verification status). Do not skip `__create-issue`'s duplicate check against existing Issues
6. Present the created Issue numbers / URLs linked to each finding in the report

---

## Notes

- **No code is changed at this stage.** If a temporary change is needed for verification, always revert it and state so in the report
- Never write to external services, affect production or real data, or read / print secrets
- Do not conclude "no problems" from passing tests alone; confirm main code paths and failure behavior in the code
- When the spec and implementation disagree, do not assume the implementation is correct
- Do not treat inference as fact; label unverified findings "not verified"
- Do not propose preference-only changes or refactoring whose benefit cannot be explained
- Do not inflate the finding count; merge findings sharing a root cause
- For branches that almost never occur, establish the outlook before recommending a fix: fix if a single fix closes it; leave it in a comment and an Issue if holes or scope would grow
- Never declare "no problems" in a way that covers uninspected areas
- Issue creation has external effects, so it always requires user approval
- Whenever this skill conflicts with rules defined by the target repository, always defer to the repository (see the "Precedence over target-repository rules" section)
