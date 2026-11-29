#!/usr/bin/env python3
"""Create the project's GitHub labels, milestones and issues from docs/tasks.csv.

Uses only the Python standard library and the GitHub CLI (`gh`).

Safe by default: without --apply it only PRINTS what it would do and changes nothing.
Run it once, from a clone of the repository, after `gh auth login`.

Examples
  python scripts/github_setup.py                                  # dry run, prints everything
  python scripts/github_setup.py --apply --dev-a alice --dev-b bob
  python scripts/github_setup.py --apply --only labels            # labels only
  python scripts/github_setup.py --apply --repo OWNER/REPO ...    # when not run inside the clone

It is safe to re-run: existing milestones and issues with the same title are skipped.
"""
import argparse
import csv
import json
import os
import shutil
import subprocess
import sys

LABELS = [
    # name, colour, description
    ("backend", "1d76db", "Backend, API, calculation or Excel generation"),
    ("frontend", "0e8a16", "React user interface"),
    ("database", "5319e7", "Schema, models, migrations"),
    ("documentation", "0075ca", "Documentation"),
    ("testing", "fbca04", "Tests and test plans"),
    ("bug", "d73a4a", "Something is not working"),
    ("enhancement", "a2eeef", "New capability or improvement"),
    ("high-priority", "b60205", "Needed for the working demo"),
    ("blocked", "000000", "Waiting on something; say what in a comment"),
    ("task", "c5def5", "Planned project task from docs/TASKS.md"),
    ("setup", "bfdadc", "Repository, environment and workflow setup"),
    ("needs-faculty", "d4c5f9", "Needs a faculty decision or input"),
]

MILESTONES = [
    "Milestone 1: Repository and project setup",
    "Milestone 2: Backend foundation",
    "Milestone 3: Frontend foundation",
    "Milestone 4: Core project workflow",
    "Milestone 5: Integration and reporting",
    "Milestone 6: Testing and submission",
]

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CSV = os.path.join(HERE, "..", "docs", "tasks.csv")


def run(cmd, apply, input_text=None, capture=False):
    """Print the command; run it only when --apply is set."""
    shown = " ".join(("'%s'" % c if (" " in c or "[" in c) else c) for c in cmd)
    print("  $ " + shown)
    if not apply:
        return ""
    result = subprocess.run(cmd, input=input_text, text=True, capture_output=True)
    if result.returncode != 0:
        sys.stderr.write("    FAILED: %s\n" % (result.stderr.strip() or result.stdout.strip()))
        raise SystemExit(1)
    return result.stdout if capture else ""


def read_tasks(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    known = {name for name, _, _ in LABELS}
    for r in rows:
        for label in r["labels"].split(";"):
            if label and label not in known:
                raise SystemExit("Unknown label %r in task %s" % (label, r["task_id"]))
        if r["milestone"] not in MILESTONES:
            raise SystemExit("Unknown milestone %r in task %s" % (r["milestone"], r["task_id"]))
    return rows


def issue_body(r):
    deps = r["dependencies"].replace(";", ", ") or "none"
    criteria = "\n".join("- [ ] " + line for line in r["acceptance_criteria"].splitlines() if line.strip())
    return (
        "**Task ID:** {id}\n"
        "**Assigned to:** {dev}\n"
        "**Priority:** {pri}\n"
        "**Depends on (task IDs):** {deps}\n\n"
        "## Description\n{desc}\n\n"
        "## Acceptance criteria\n{criteria}\n\n"
        "_Source: docs/TASKS.md. Use the pull request template and link this issue._\n"
    ).format(id=r["task_id"], dev=r["assigned"], pri=r["priority"], deps=deps, desc=r["description"], criteria=criteria)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--apply", action="store_true", help="actually run the gh commands (default: dry run)")
    p.add_argument("--repo", help="OWNER/REPO (default: the repository of the current directory)")
    p.add_argument("--csv", default=DEFAULT_CSV, help="task file (default: docs/tasks.csv)")
    p.add_argument("--dev-a", help="GitHub username of Developer A (assignee)")
    p.add_argument("--dev-b", help="GitHub username of Developer B (assignee)")
    p.add_argument("--only", choices=["labels", "milestones", "issues"], help="run just one step")
    args = p.parse_args()

    tasks = read_tasks(args.csv)
    if args.apply:
        if not shutil.which("gh"):
            raise SystemExit("The GitHub CLI (gh) is not installed. See https://cli.github.com/")
        if subprocess.run(["gh", "auth", "status"], capture_output=True).returncode != 0:
            raise SystemExit("Not logged in. Run `gh auth login` first.")
    else:
        print("DRY RUN: nothing will be created. Add --apply to run these commands.\n")

    repo_flag = ["--repo", args.repo] if args.repo else []
    api_repo = args.repo if args.repo else "{owner}/{repo}"
    assignee = {"Developer A": args.dev_a, "Developer B": args.dev_b}

    if args.only in (None, "labels"):
        print("Labels (%d)" % len(LABELS))
        for name, colour, desc in LABELS:
            run(["gh", "label", "create", name, "--color", colour, "--description", desc, "--force"] + repo_flag, args.apply)

    if args.only in (None, "milestones"):
        print("\nMilestones (%d)" % len(MILESTONES))
        existing = set()
        if args.apply:
            out = run(["gh", "api", "repos/%s/milestones?state=all&per_page=100" % api_repo, "--jq", ".[].title"], True, capture=True)
            existing = {line.strip() for line in out.splitlines() if line.strip()}
        for title in MILESTONES:
            if title in existing:
                print("  skip (exists): " + title)
                continue
            run(["gh", "api", "repos/%s/milestones" % api_repo, "--method", "POST", "-f", "title=" + title], args.apply)

    if args.only in (None, "issues"):
        print("\nIssues (%d)" % len(tasks))
        existing = set()
        if args.apply:
            out = run(["gh", "issue", "list", "--state", "all", "--limit", "1000", "--json", "title"] + repo_flag, True, capture=True)
            existing = {i["title"] for i in json.loads(out or "[]")}
        for r in tasks:
            if r["issue_title"] in existing:
                print("  skip (exists): " + r["issue_title"])
                continue
            cmd = ["gh", "issue", "create", "--title", r["issue_title"], "--body-file", "-", "--milestone", r["milestone"]] + repo_flag
            for label in r["labels"].split(";"):
                cmd += ["--label", label]
            who = assignee.get(r["assigned"])
            if who:
                cmd += ["--assignee", who]
            run(cmd, args.apply, input_text=issue_body(r))

    print("\nDone." if args.apply else "\nDry run finished. Review the output, then re-run with --apply.")
    if args.apply:
        print("Next: create the GitHub Projects board and add the issues (docs/GITHUB_SETUP.md, step 6).")


if __name__ == "__main__":
    main()
