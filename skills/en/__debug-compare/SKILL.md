---
name: __debug-compare
description: Comparative debugging procedure for "works in environment A but fails in environment B" problems. Forces identifying the subject of the error and filling a table of identical checks on both sides. Use for environment differences, configuration differences, and "it works in that other project" investigations.
---

# debug-compare

A procedure for identifying the root cause by comparing the working environment against the failing one.
**The goal is to block the confirmation bias of checking only one side and hastily concluding "the setups are basically identical."**

---

## Precedence over target-repository rules

Whenever any part of this skill (investigation steps, commands used for checks, comparison table format, how experiments are run, etc.) conflicts with rules defined by the target repository's LLM files, skills, documentation, or conventions, **always defer to the target repository's rules**. The steps in this skill are generic defaults and must not override repository-specific policy.

Watch out for conflicts such as:

- The repository has its own debugging or troubleshooting guide → follow that guide first and use this skill as a supplement
- The repository defines per-environment verification methods (required commands, access methods, permissions) → follow them
- Some environments (e.g. production) have constraints on running checks or experiments → follow the repository's constraints and do not run experiments without approval
- The repository defines where to record findings or a reporting format (issues, documentation, etc.) → follow it

When in doubt, do not act unilaterally — ask the user.

---

## Steps

### Step 1: Identify the subject of the error

Write down, as a single noun, the "thing that is missing / failing" that the error message points to.
(Example: `nx: not found` → the subject is "the `nx` command (binary)")

### Step 2: Directly verify the subject's existence, location, and resolution path on the failing side

Before forming hypotheses, perform the cheapest checks first:

- Does the thing **exist** in the failing environment (on disk / in configuration)?
- If it exists, **where** is it?
- **How** does the caller resolve it (PATH / import resolution / config lookup, etc.)?

"Its name appeared in the install log" is not proof of existence.
**A package being present and its binary/shim being on the resolution path are two different things.**

### Step 3: Build a comparison checklist

Enumerate the items that could be the cause (where dependencies are declared, versions, config files,
environment variables, generation of the execution environment, etc.).

### Step 4: Check every item on BOTH sides using the same method, and fill in the table

| Item | Working side | Failing side | Diff? |
| ---- | ------------ | ------------ | ----- |

**Rule: anything checked on one side must be checked on the other side with the same command and the same method.**
While the table has empty cells, do not start expanding hypotheses or investigating distant causes
(such as platform-side changes).

### Step 5: Only items that show a difference become hypothesis candidates

- If there are zero differences, go back to Step 3 and add more items (the check granularity is too coarse)
- If there are multiple differences, eliminate them one variable at a time, starting with the cheapest to verify

### Step 6: Verify hypotheses with the smallest, cheapest experiment

Change only one variable per experiment. Before running it, state explicitly "what observation would prove or disprove the hypothesis."

## Anti-patterns (learned the hard way)

- Checking only one side and concluding "basically identical"
- Digging into flashy hypotheses (platform regressions, etc.) before verifying the location of the error's subject
- Confusing "it exists" with "it is on the resolution path"

## Notes

- Keep experiments minimal and single-variable; ask the user before any destructive operation or one with external side effects
- Whenever this skill conflicts with rules defined by the target repository, always defer to the repository (see the "Precedence over target-repository rules" section)
