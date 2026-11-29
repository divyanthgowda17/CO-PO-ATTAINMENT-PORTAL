# GitHub setup guide

Nothing described here has been done yet. The repository, branches, labels, issues and project board do not exist until one of you completes these steps. Everything below uses only your own GitHub accounts.

Do the steps in order. Roles: **A** = Developer A, **B** = Developer B. These steps correspond to tasks M1-01 to M1-04.

## 1. Before you start
- Both of you have a GitHub account, Git installed, and Python 3.10+ and Node 18+ (see the README).
- Optional: the [GitHub CLI](https://cli.github.com/) (`gh`) makes steps 2, 7 and 8 easier. Log in with `gh auth login`. Never paste tokens into files or chat.
- Decide the repository owner (one of your personal accounts, or a GitHub organisation if the department has one). The examples use `<OWNER>`.

## 2. Create the repository (A)
On GitHub: **New repository**.
- Name: `co-po-attainment-portal`
- Visibility: **Private** (keep it private until faculty approve publication and you have confirmed that no institutional material is included)
- **Do not** tick "Add a README", ".gitignore" or "license". The repository must be empty so that your first push does not conflict. No license is included on purpose; choose one later only if you and the institution decide to.

With the CLI instead: `gh repo create <OWNER>/co-po-attainment-portal --private`

## 3. Push the initial code (A)
This is the one commit that goes straight to `main`. Everything afterwards goes through pull requests.

```bash
cd co-po-attainment-portal          # the folder that contains backend/, frontend/, docs/ ...

# Check there is nothing that must not be committed
ls -a                               # no .env, no *.xlsx, no node_modules/, no .venv/

git init
git branch -M main
git config user.name  "Your Name"
git config user.email "you@example.com"     # the email linked to your GitHub account

git add .
git status                          # read the list. Remove anything surprising with: git rm --cached <file>
git commit -m "chore: initial import of starter project and repository setup"

git remote add origin https://github.com/<OWNER>/co-po-attainment-portal.git
git push -u origin main
```
If the push is refused with an authentication error, run `gh auth login`, or set up an SSH key and use the `git@github.com:<OWNER>/co-po-attainment-portal.git` address instead.

## 4. Create `develop` and the two working branches (A)
```bash
git switch -c develop
git push -u origin develop

git switch -c feat/backend-development develop
git push -u origin feat/backend-development

git switch develop
git switch -c feat/frontend-development
git push -u origin feat/frontend-development

git switch feat/backend-development        # A continues here
```
Set `develop` as the default branch: **Settings → General → Default branch → switch to `develop`**. New pull requests then target `develop` by default.

## 5. Add the second developer (A, then B)
- A: **Settings → Collaborators → Add people**, give B **Write** access.
- B: accept the email invitation, then follow the clone steps in [CONTRIBUTING.md](../CONTRIBUTING.md#1-clone-the-repository-once) and switch to `feat/frontend-development`.

## 6. Protect the branches (B)
**Settings → Branches → Add branch protection rule** (or **Rules → Rulesets**), once for `main` and once for `develop`:
- Require a pull request before merging
- Require **1** approving review
- Dismiss stale approvals when new commits are pushed (recommended)
- Block force pushes
- Do not allow deletion
- After CI exists (tasks M1-11 and M1-12): require the status checks to pass

> Branch protection on **private** repositories may need a paid GitHub plan. If **Settings → Branches** will not let you enforce rules on your account, check whether your account qualifies for free upgrades through GitHub Education, or agree to follow the rule by hand ("nobody pushes to `main` or `develop`") and check each other's history. Do not skip the rule.

Check it works: try `git push origin develop` from a clone with a trivial commit. It should be rejected.

## 7. Labels, milestones and issues (B for labels and milestones, A for issues)

**Option 1: script (recommended).** Run from a clone, after `gh auth login`:
```bash
# See exactly what would happen. Creates nothing.
python scripts/github_setup.py

# Create labels and milestones (task M1-03)
python scripts/github_setup.py --apply --only labels
python scripts/github_setup.py --apply --only milestones

# Create all 68 issues, assigned to the two developers (task M1-04)
python scripts/github_setup.py --apply --only issues --dev-a <A_USERNAME> --dev-b <B_USERNAME>
```
Re-running is safe: existing milestones and issues with the same title are skipped. If you made a mistake, delete the wrong issues on GitHub and run it again.

**Option 2: manual.**
1. **Issues → Labels**: create these labels.

| Label | Colour | Meaning |
|---|---|---|
| `backend` | `1d76db` | Backend, API, calculation, Excel |
| `frontend` | `0e8a16` | React interface |
| `database` | `5319e7` | Schema, models, migrations |
| `documentation` | `0075ca` | Documentation |
| `testing` | `fbca04` | Tests and test plans |
| `bug` | `d73a4a` | Something is not working |
| `enhancement` | `a2eeef` | New capability or improvement |
| `high-priority` | `b60205` | Needed for the working demo |
| `blocked` | `000000` | Waiting on something; say what |
| `task` | `c5def5` | Planned task from `docs/TASKS.md` |
| `setup` | `bfdadc` | Repository and workflow setup |
| `needs-faculty` | `d4c5f9` | Needs a faculty decision |

2. **Issues → Milestones**: create the six milestones named in [TASKS.md](TASKS.md).
3. **Issues → New issue → Project task**: for each task use the *Suggested issue title*, description, acceptance criteria, labels and assignee from [TASKS.md](TASKS.md). `docs/tasks.csv` holds the same data for copy and paste.

## 8. Project board (A)
1. **Projects → New project → Board**. Name: `CO-PO Attainment Portal`. Link it to the repository.
2. Columns (the Status field): `Backlog`, `Ready`, `In progress`, `In review`, `Done`.
3. Add fields: **Priority** (single select: High, Medium, Low), **Developer** (single select: A, B), **Task ID** (text).
4. Add the issues: in the project, **+ Add item** and search the repository, or with the CLI:
   ```bash
   gh auth refresh -s project
   gh issue list --state open --limit 200 --json url --jq '.[].url' | \
     while read -r url; do gh project item-add <PROJECT_NUMBER> --owner <OWNER> --url "$url"; done
   ```
5. Workflows (Project → ⋯ → Workflows): item added → `Backlog`; pull request merged → `Done`; issue closed → `Done`.
6. Views worth creating:
   - **Board** grouped by Status.
   - **By milestone**: table grouped by Milestone.
   - **By developer**: table grouped by Developer.
   - **Blocked**: filter `label:blocked`.
7. Working habit: at most two items per person in `In progress`; move an item to `In review` when its PR is open; `blocked` issues get a comment saying what they wait for.

## 9. Kickoff checklist: complete before application development begins

**Both developers**
- [ ] Names and GitHub usernames filled in the README team table (via PRs M1-13 and M1-14)
- [ ] Repository cloned; `git config user.name` and `user.email` set
- [ ] Read [CONTRIBUTING.md](../CONTRIBUTING.md) and [TEAM_PLAN.md](TEAM_PLAN.md)
- [ ] Backend runs on a clean clone: `pytest` passes, `/api/health` returns ok (M1-05, A)
- [ ] Frontend runs on a clean clone: `npm run build` passes, dashboard loads with the backend running (M1-06, B)
- [ ] One practice PR each, reviewed by the other, merged into `develop` through GitHub
- [ ] One merge conflict resolved following CONTRIBUTING (M1-14)
- [ ] Confirmed a direct push to `main` and `develop` is rejected (or the manual agreement is written down)
- [ ] Confirmed `git status` shows no `.env`, spreadsheet or student data before every commit

**Developer A**
- [ ] Repository created, initial code pushed, branches created, B added (steps 2 to 5)
- [ ] Issues created and project board set up (step 7 and 8)

**Developer B**
- [ ] Branch protection enabled and tested (step 6)
- [ ] Labels and milestones created (step 7)
- [ ] List of open methodology questions sent to faculty (task M4-09), because the answers gate the calculation tasks

**Shared decisions to make in the first meeting**
- [ ] Repository owner and who can change settings
- [ ] How and where you meet (suggested: twice a week) and where decisions are recorded ([DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md))
- [ ] Where the real sample workbook and ZIP files are kept (outside the repository)
- [ ] Target dates for the six milestones, added to [PROJECT_ROADMAP.md](PROJECT_ROADMAP.md)
