---
name: __work-summary
description: Summarize work activity for a given period into a per-day table, from git commits, PR history, and Notion updates. The day boundary can be set to any hour, e.g. 6:00
user-invocable: true
---

# work-summary

A skill that aggregates work activity for a given period into a **per-day table**. Use it for retrospectives, work reports, and taking stock of work logs.

The key point of this skill is that **the day boundary can be placed at any hour**. Late-night work rolling over into the next day would misrepresent actual working patterns, so by default one day is treated as `6:00–29:59:59` (output uses past-24 hour notation such as 27:04).

---

## Precedence over target-repository rules

Whenever any part of this skill (how aggregation targets are identified, the issue-tracking service, output format, etc.) conflicts with rules defined by the target repository's LLM files, skills, documentation, or conventions, **always defer to the target repository's rules**.

Watch out for conflicts such as:

- The repository defines its own work-log / activity-log skill → follow it and skip the corresponding steps of this skill
- The repository designates an issue-tracking service other than Notion (GitHub Issues, Linear, Jira, etc.) → substitute that service for the Notion part in Step 4
- The repository defines what information may be disclosed → keep everything collected and displayed within that scope

When in doubt, do not act unilaterally — ask the user.

---

## Steps

### Step 1: Pin down the premises

Determine the following from the user's instructions. **For anything not explicitly specified, proceed with the defaults and state them in the result** (do not ask each time).

| Item | Default |
| --- | --- |
| Period | The period specified. "This month" means the 1st of the current month through today |
| Day boundary | `6:00` (= 6:00–29:59:59) |
| Timezone | `+09:00` |
| Target repository | The current repository |

### Step 2: Enumerate the commit author identities

**The same person may be using multiple author emails** (a company account and a personal account, a hostname-derived default email, etc.). Missing one can drop entire working days, so always check first.

```bash
git log --all --since=<period start date> --format='%ae%x09%an' | sort -u
```

Pick out the ones belonging to the person from the output. If there is an email you cannot judge, ask the user.

PR aggregation on GitHub uses a login name separately (the default is the result of `gh api user`).

### Step 3: Run the aggregation script

```bash
python3 ~/.claude/skills/__work-summary/scripts/collect.py \
  --since 2026-08-01 --until 2026-08-31 \
  --author okuda.y@example.com --author private@example.com
```

Main options:

| Option | Description |
| --- | --- |
| `--since` / `--until` | Aggregation period (working-day based, both ends inclusive). `--until` defaults to today |
| `--author` | Commit author email. **Can be given multiple times**. Defaults to `git config user.email` |
| `--gh-author` | GitHub login name. Can be given multiple times. Defaults to `gh api user` |
| `--boundary-hour` | Hour at which the day starts (default `6`). Set to `0` for calendar days |
| `--tz` | Timezone (default `+09:00`) |
| `--repo` | Path of the target repository (default: current) |
| `--fetch` | Run `git fetch --all` before aggregating |
| `--no-pr` | Skip PR aggregation (do not call `gh`) |
| `--history-margin-days` | Extra days of slack given to `git log --since` (default `90`). Normally leave it alone |
| `--format json` | For post-processing downstream |

`--history-margin-days` is insurance. `git log --since` is not a date filter but a **cutoff for history traversal**, so commits whose committer date was shifted by a rebase can be missed. The script fetches with a wide margin and does the actual filtering by author date. Only reduce it if an extremely large repository makes this slow.

What the script does internally:

- Runs `git log --all --no-merges --numstat` **exactly once** to get commits and line counts together
- Collapses commits duplicated by rebase / cherry-pick using `(author date, subject)`
- Shifts timestamps by the boundary hour to determine the working day
- Extracts `FV-1234`-style ticket IDs from commit messages
- Assigns PRs separately: `createdAt` as the open date and `mergedAt` as the merge date

If the work spans multiple repositories, run the script with different `--repo` values and combine the results.

### Step 4: Pick up Notion updates (optional — only when Notion is in use)

If Notion is used for task management, issues created or updated there are part of the work, so pick them up.

```
notion-search:
  query: <project name or tags>
  query_type: internal
  filters.created_by_user_ids: [<your user ID>]
  filters.created_date_range: { start_date: ..., end_date: ... }
  max_highlight_length: 0
```

You can get your own user ID by passing `id: "self"` to `notion-fetch`.

**Known limitations (always state them in the result)**:

- `created_date_range` can return the same results even when the period is changed, so it **cannot be used for per-day bucketing by creation date**. The only thing that can actually be assigned to days is the search result's `timestamp` (= last-updated time, UTC), so **state explicitly that the bucketing is "last-updated based"**
- Because the search is semantic, **items may be missed**. Do not state counts as definitive
- Add that an accurate creation-date-based aggregation would require a Notion export or direct API calls

### Step 5: Compose the table and observations

Do not paste the script output as-is; rebuild it into a table **with a "Main work" column you write yourself**. Read the commit subjects in the per-day breakdown and compress each day's substantive output into one or two sentences.

Recommended table columns:

`Date / Day / Active hours / commits / PR (open/merged) / Diff / Main work / Notion`

After the table, write **trends**. Not a mechanical enumeration — state what the data actually shows:

- Whether the nature of the work changed between the first and second half of the period (e.g. groundwork → feature development)
- The **reason** behind outlier numbers (for days with a large diff, always inspect the breakdown to determine whether it was mechanical reformatting or a design change)
- Patterns in working hours (frequency of late-night work, consecutive working days)
- Days with no activity

### Step 6: Add caveats

State the limits of the aggregation. At minimum:

- **"Active hours" is the span from the first commit to the last commit, not actual working time** (it excludes investigation, review, design, and other non-commit work)
- Diff line counts are easily inflated by mechanical bulk reformatting. Do not use them alone as a measure of actual work
- If multiple identities were combined, say so
- If Notion was included, the limitations from Step 4

---

## Notes

- `git` is required. PR aggregation requires an authenticated `gh` environment (use `--no-pr` otherwise)
- Because `--all` is used, remote-tracking branches are also included. Add `--fetch` to aggregate against the latest state
- **Merge commits are excluded** (`--no-merges`). If the workflow should count merge work itself as activity, say so and decide the policy first
- When the results are used for work reports or evaluations, do not state the numbers as definitive. They remain estimates derived from the traces left by commits and PRs
- If anything in this skill conflicts with the target repository's rules, always defer to the repository
