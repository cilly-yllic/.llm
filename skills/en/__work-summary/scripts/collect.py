#!/usr/bin/env python3
"""Aggregate work activity per day (git commits + GitHub PRs).

The key point is that the day boundary can be placed at any hour (default 6:00).
To keep late-night work from rolling over into the next day, timestamps are
shifted by the boundary hour before taking the date.

Usage:
    python3 collect.py --since 2026-08-01 --until 2026-08-31
    python3 collect.py --since 2026-08-01 --format json
"""

import argparse
import collections
import datetime as dt
import json
import re
import subprocess
import sys

RECORD_SEP = "\x01"


def run(cmd, cwd=None, check=True):
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if check and p.returncode != 0:
        sys.exit(f"command failed: {' '.join(cmd)}\n{p.stderr.strip()}")
    return p.stdout


def parse_args():
    ap = argparse.ArgumentParser(description="Aggregate work activity per day")
    ap.add_argument("--since", required=True, help="Start date YYYY-MM-DD (working-day based, inclusive)")
    ap.add_argument("--until", help="End date YYYY-MM-DD (working-day based, inclusive). Defaults to today")
    ap.add_argument("--repo", default=".", help="Path of the target repository (default: current)")
    ap.add_argument(
        "--boundary-hour",
        type=int,
        default=6,
        help="Hour at which the day starts. 6 means one day is 6:00-29:59:59 (default: 6)",
    )
    ap.add_argument("--tz", default="+09:00", help="Timezone used for aggregation (default: +09:00)")
    ap.add_argument(
        "--author",
        action="append",
        default=[],
        help="Commit author email(s) to include. Can be given multiple times. Defaults to git config user.email",
    )
    ap.add_argument(
        "--gh-author",
        action="append",
        default=[],
        help="GitHub login name(s) to include. Can be given multiple times. Defaults to gh api user",
    )
    ap.add_argument("--no-pr", action="store_true", help="Skip PR aggregation (do not call gh)")
    ap.add_argument("--fetch", action="store_true", help="Run git fetch --all before aggregating")
    ap.add_argument("--pr-limit", type=int, default=300, help="Maximum number of PRs to fetch (default: 300)")
    ap.add_argument(
        "--history-margin-days",
        type=int,
        default=90,
        help=(
            "Extra days of slack given to git log --since (default: 90). "
            "--since cuts off history traversal itself, so commits whose dates were "
            "shifted by a rebase can be missed. Fetch with a wide margin and do the "
            "actual filtering by author date"
        ),
    )
    ap.add_argument("--format", choices=["markdown", "json"], default="markdown")
    return ap.parse_args()


def make_tz(spec):
    m = re.fullmatch(r"([+-])(\d{2}):?(\d{2})", spec)
    if not m:
        sys.exit(f"invalid --tz format: {spec} (e.g. +09:00)")
    sign = 1 if m.group(1) == "+" else -1
    return dt.timezone(sign * dt.timedelta(hours=int(m.group(2)), minutes=int(m.group(3))))


def collect_commits(args, tz, workday):
    """Run git log exactly once and collect commits and numstat together."""
    authors = args.author or [run(["git", "config", "user.email"], cwd=args.repo).strip()]
    authors = {a.lower() for a in authors if a}

    # --since is not a date filter but a cutoff for history traversal, so going
    # back only to the boundary would drop commits whose committer date was
    # shifted by a rebase. Fetch with a wide margin and do the actual period
    # filtering on the author date side.
    since = (
        dt.date.fromisoformat(args.since) - dt.timedelta(days=max(1, args.history_margin_days))
    ).isoformat()
    out = run(
        [
            "git", "log", "--all", "--no-merges", "--numstat",
            f"--since={since}",
            f"--format={RECORD_SEP}%H\t%aI\t%ae\t%s",
        ],
        cwd=args.repo,
    )

    seen_hash, seen_dup = set(), set()
    commits = []
    for chunk in out.split(RECORD_SEP):
        if not chunk.strip():
            continue
        head, _, rest = chunk.partition("\n")
        parts = head.split("\t", 3)
        if len(parts) < 4:
            continue
        sha, iso, email, subject = parts
        if email.lower() not in authors or sha in seen_hash:
            continue
        seen_hash.add(sha)
        # Collapse identical commits duplicated by rebase / cherry-pick
        dup_key = (iso, subject)
        if dup_key in seen_dup:
            continue
        seen_dup.add(dup_key)

        add = dele = files = 0
        for line in rest.splitlines():
            cols = line.split("\t")
            if len(cols) != 3:
                continue
            files += 1
            if cols[0].isdigit():
                add += int(cols[0])
            if cols[1].isdigit():
                dele += int(cols[1])

        ts = dt.datetime.fromisoformat(iso).astimezone(tz)
        commits.append(
            {
                "sha": sha,
                "ts": ts,
                "day": workday(ts),
                "subject": subject,
                "add": add,
                "del": dele,
                "files": files,
            }
        )
    return commits, sorted(authors)


def collect_prs(args, tz, workday):
    logins = args.gh_author or [run(["gh", "api", "user", "--jq", ".login"], cwd=args.repo).strip()]
    logins = {a.lower() for a in logins if a}

    raw = run(
        [
            "gh", "pr", "list", "--state", "all", "--limit", str(args.pr_limit),
            "--json", "number,title,author,createdAt,mergedAt,state,additions,deletions,changedFiles",
        ],
        cwd=args.repo,
    )
    opened, merged = [], []
    for pr in json.loads(raw):
        if (pr.get("author") or {}).get("login", "").lower() not in logins:
            continue
        created = dt.datetime.fromisoformat(pr["createdAt"].replace("Z", "+00:00")).astimezone(tz)
        opened.append({"day": workday(created), "ts": created, "pr": pr})
        if pr.get("mergedAt"):
            m = dt.datetime.fromisoformat(pr["mergedAt"].replace("Z", "+00:00")).astimezone(tz)
            merged.append({"day": workday(m), "ts": m, "pr": pr})
    return opened, merged, sorted(logins)


def hhmm(ts, boundary):
    """Render late-night times past the boundary as e.g. 25:30."""
    hour = ts.hour + (24 if ts.hour < boundary else 0)
    return f"{hour:02d}:{ts.minute:02d}"


def build(args):
    tz = make_tz(args.tz)
    boundary = args.boundary_hour

    def workday(ts):
        return (ts.astimezone(tz) - dt.timedelta(hours=boundary)).date()

    if args.fetch:
        run(["git", "fetch", "--all", "--quiet"], cwd=args.repo, check=False)

    start = dt.date.fromisoformat(args.since)
    end = dt.date.fromisoformat(args.until) if args.until else dt.date.today()

    commits, authors = collect_commits(args, tz, workday)
    if args.no_pr:
        opened, merged, logins = [], [], []
    else:
        opened, merged, logins = collect_prs(args, tz, workday)

    days = collections.defaultdict(
        lambda: {"commits": [], "prs_opened": [], "prs_merged": []}
    )
    for c in commits:
        if start <= c["day"] <= end:
            days[c["day"]]["commits"].append(c)
    for o in opened:
        if start <= o["day"] <= end:
            days[o["day"]]["prs_opened"].append(o)
    for m in merged:
        if start <= m["day"] <= end:
            days[m["day"]]["prs_merged"].append(m)

    rows = []
    d = start
    while d <= end:
        v = days.get(d, {"commits": [], "prs_opened": [], "prs_merged": []})
        cs = sorted(v["commits"], key=lambda x: x["ts"])
        tickets = sorted({t for c in cs for t in re.findall(r"[A-Z]{2,}-\d+", c["subject"])})
        rows.append(
            {
                "date": d.isoformat(),
                "weekday": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][d.weekday()],
                "span": f"{hhmm(cs[0]['ts'], boundary)}–{hhmm(cs[-1]['ts'], boundary)}" if cs else "",
                "commits": len(cs),
                "pr_opened": len(v["prs_opened"]),
                "pr_merged": len(v["prs_merged"]),
                "additions": sum(c["add"] for c in cs),
                "deletions": sum(c["del"] for c in cs),
                "files": sum(c["files"] for c in cs),
                "tickets": tickets,
                "commit_list": [
                    {"time": c["ts"].strftime("%m/%d %H:%M"), "subject": c["subject"]} for c in cs
                ],
                "opened_list": [
                    {"number": o["pr"]["number"], "title": o["pr"]["title"],
                     "additions": o["pr"]["additions"], "deletions": o["pr"]["deletions"],
                     "changedFiles": o["pr"]["changedFiles"]}
                    for o in sorted(v["prs_opened"], key=lambda x: x["ts"])
                ],
                "merged_list": [
                    {"number": m["pr"]["number"], "title": m["pr"]["title"]}
                    for m in sorted(v["prs_merged"], key=lambda x: x["ts"])
                ],
            }
        )
        d += dt.timedelta(days=1)

    return {
        "meta": {
            "since": start.isoformat(),
            "until": end.isoformat(),
            "boundary_hour": boundary,
            "tz": args.tz,
            "commit_authors": authors,
            "gh_authors": logins,
            "active_days": sum(1 for r in rows if r["commits"] or r["pr_opened"] or r["pr_merged"]),
            "total_days": len(rows),
            "total_commits": sum(r["commits"] for r in rows),
            "total_pr_opened": sum(r["pr_opened"] for r in rows),
            "total_pr_merged": sum(r["pr_merged"] for r in rows),
        },
        "days": rows,
    }


def render_markdown(data):
    m = data["meta"]
    out = []
    out.append(
        f"# Work summary {m['since']} – {m['until']}"
        f" (1 day = {m['boundary_hour']}:00–{m['boundary_hour'] + 24 - 1}:59 {m['tz']})"
    )
    out.append("")
    out.append(f"- commit author: {', '.join(m['commit_authors']) or '-'}")
    out.append(f"- GitHub author: {', '.join(m['gh_authors']) or '- (PRs not aggregated)'}")
    out.append(
        f"- {m['active_days']} / {m['total_days']} active days, "
        f"{m['total_commits']} commits, PRs: {m['total_pr_opened']} opened / {m['total_pr_merged']} merged"
    )
    out.append("")
    out.append("| Date | Day | Active hours | commits | PR (open/merged) | Diff | Tickets |")
    out.append("|---|---|---|---|---|---|---|")
    for r in data["days"]:
        diff = f"+{r['additions']:,} / -{r['deletions']:,}" if r["commits"] else "—"
        out.append(
            f"| {r['date']} | {r['weekday']} | {r['span'] or '—'} | {r['commits']} | "
            f"{r['pr_opened']} / {r['pr_merged']} | {diff} | {', '.join(r['tickets']) or '—'} |"
        )

    out.append("")
    out.append("## Per-day breakdown")
    for r in data["days"]:
        if not (r["commits"] or r["pr_opened"] or r["pr_merged"]):
            continue
        out.append("")
        out.append(f"### {r['date']} ({r['weekday']}) {r['span']}")
        for c in r["commit_list"]:
            out.append(f"- {c['time']} {c['subject']}")
        for p in r["opened_list"]:
            out.append(
                f"- [PR open] #{p['number']} {p['title']} "
                f"(+{p['additions']}/-{p['deletions']}, {p['changedFiles']}f)"
            )
        for p in r["merged_list"]:
            out.append(f"- [PR merged] #{p['number']} {p['title']}")
    return "\n".join(out)


def main():
    args = parse_args()
    data = build(args)
    if args.format == "json":
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(data))


if __name__ == "__main__":
    main()
