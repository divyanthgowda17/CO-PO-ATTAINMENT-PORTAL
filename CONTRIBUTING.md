# Contributing

This is a two-person project. Both developers follow the same rules, review each other's work, and keep the history honest: every commit and pull request should describe work that person actually did.

## The rules in one place
1. **Never commit directly to `main`.** It holds stable, reviewed code only.
2. **Never commit directly to `develop` either.** Changes reach `develop` through a pull request.
3. Every pull request is **reviewed and approved by the other developer** before it is merged.
4. Commit small and often, with a message that says what changed and why.
5. **No secrets and no real student data**, ever. See [Secrets and student data](#secrets-and-student-data).
6. Update the documentation when behaviour, setup or decisions change.

The one exception to rule 1 is the very first push of the starter code (see [docs/GITHUB_SETUP.md](docs/GITHUB_SETUP.md)). After branch protection is on, there are no exceptions.

## Branches

| Branch | Purpose | Who pushes |
|---|---|---|
| `main` | Stable, demonstrable code. Receives only reviewed release PRs from `develop`. | Nobody directly |
| `develop` | Integration branch. Everything is merged here first and must keep tests passing. | Nobody directly; PRs only |
| `feat/backend-development` | Developer A's working branch (backend, database, calculation, Excel, backend tests) | Developer A |
| `feat/frontend-development` | Developer B's working branch (React UI, integration, frontend tests) | Developer B |
| `<type>/<area>/<TASK-ID>-<short-name>` | Optional short-lived task branch, e.g. `feat/backend/M2-05-course-models`, `docs/shared/M1-13-team-table`, `fix/frontend/M5-07-api-down-message` | Task owner |

**How the two kinds of branch work together**
- Your area branch is your default place to work. When a task is done, open a PR from it into `develop`. After the PR is merged, update your area branch from `develop` and carry on.
- Use a separate task branch when you want to work on two things at once, or when a task is large and you want it reviewed on its own. Create it from `develop` and open its PR into `develop`.
- Types: `feat`, `fix`, `docs`, `test`, `chore`, `refactor`.

**Merge method.** Merge PRs into `develop` with **Create a merge commit**, not squash and not rebase. This keeps each developer's individual commits visible in history and keeps area branches in step with `develop`.

## Commit messages
Format: `type(scope): short summary (TASK-ID)`

```
feat(backend): add course and student models (M2-05)
fix(frontend): show error when the API is unreachable (M5-07)
docs: record faculty answers on absent-student handling (M4-09)
test(backend): cover duplicate USN in roster import (M2-10)
chore: pin frontend dependency versions (M1-09)
```

- Summary in the imperative, under about 72 characters.
- One logical change per commit. Do not combine a refactor, a feature and a docs edit in one commit.
- Do not commit work in progress that breaks the tests on a branch that has an open PR.

## Everyday commands

### 1. Clone the repository (once)
```bash
git clone https://github.com/<OWNER>/co-po-attainment-portal.git
cd co-po-attainment-portal
git config user.name  "Your Name"
git config user.email "you@example.com"     # use the email linked to your GitHub account
```

### 2. Start working: get the latest code and switch branches
```bash
git fetch origin
git switch develop
git pull origin develop

# Developer A
git switch feat/backend-development        # first time: git switch -c feat/backend-development origin/feat/backend-development
# Developer B
git switch feat/frontend-development       # first time: git switch -c feat/frontend-development origin/feat/frontend-development

# Bring your branch up to date with develop before you start each task
git merge origin/develop
```

Create an optional task branch from `develop`:
```bash
git switch develop && git pull origin develop
git switch -c feat/backend/M2-05-course-models
```

Check where you are at any time:
```bash
git status
git branch --show-current
```

### 3. Commit your work
```bash
git status                          # see what changed
git diff                            # read your own changes
git add backend/app/models.py       # add specific files; avoid `git add .` until you have checked `git status`
git commit -m "feat(backend): add course and student models (M2-05)"
```

### 4. Push your branch
```bash
git push -u origin feat/backend-development     # first push of a branch
git push                                        # later pushes
```

### 5. Open a pull request
On GitHub: **Pull requests → New pull request**, base `develop`, compare your branch. Fill in the template and link the task issue (for example `Closes #12`). Request the other developer as reviewer.

With the GitHub CLI:
```bash
gh pr create --base develop --head feat/backend-development \
  --title "feat(backend): course and student models (M2-05)" \
  --body "Closes #12. Adds models and CRUD endpoints; tests added."
```

### 6. Review a pull request
```bash
gh pr checkout 12                   # or: git fetch origin pull/12/head:pr-12 && git switch pr-12
```
Run the code and the tests. Then on GitHub use **Files changed → Review changes**: leave at least one specific comment (a question, a risk, or something done well), then **Approve** or **Request changes**. Use the reviewer checklist in the PR template.

What a useful review looks like:
- Did you run it, and what happened?
- Are bad inputs handled (blank, duplicate, out of range)?
- Is anything hard-coded that should be configuration (weights, thresholds)?
- Are any assumptions presented as faculty-approved when they are not?
- Are tests and documentation updated?

### 7. Merge a pull request
The **author** merges after (a) the other developer approved, (b) checks are green, and (c) conversations are resolved. Use **Create a merge commit** into `develop`. Then:
```bash
git switch develop && git pull origin develop
git switch feat/backend-development && git merge develop
```
Delete finished task branches (not the two area branches or `develop`/`main`):
```bash
git push origin --delete feat/backend/M2-05-course-models
git branch -d feat/backend/M2-05-course-models
```

### 8. Release to `main`
When `develop` is stable and tests pass, open a PR from `develop` into `main`. The other developer reviews, then it is merged with a merge commit. Tag the final submitted version:
```bash
git switch main && git pull origin main
git tag -a v1.0 -m "Minor project submission"
git push origin v1.0
```

## Resolving merge conflicts
A conflict means both of you changed the same lines. Resolve it on **your branch**, never on `main`, and never with a force push.

```bash
git fetch origin
git switch feat/frontend-development
git merge origin/develop
# Git reports: CONFLICT (content): Merge conflict in <file>

git status                          # lists files marked "both modified"
```
Open each file. Conflicting sections look like this:
```
<<<<<<< HEAD
your version
=======
the other version
>>>>>>> origin/develop
```
Decide what the final text should be (yours, theirs, or a combination), delete the three marker lines, then:
```bash
git add path/to/file
git commit                          # accept the prepared merge message
# run the tests / build again, then
git push
```
- Not sure what the other person meant? Ask them before choosing.
- Want to start over: `git merge --abort`.
- Never run `git push --force` on `main`, `develop` or a branch the other person uses.

**Reducing conflicts:** keep PRs small, merge `develop` into your branch at the start of each task, and stay inside your own folder (`backend/` for A, `frontend/` for B) unless the task says otherwise. Shared files (README, docs) are where conflicts happen: pull before you edit them and commit them quickly.

## Pull request expectations
- One task per PR, linked to its issue.
- Describe what you ran to test it.
- Keep PRs reviewable: aim for under about 400 changed lines. Split larger work.
- Respond to review comments by pushing new commits to the same branch.
- Review the other person's PR within two working days.
- Draft PRs are welcome for early feedback.

## Testing before you open a PR
```bash
# Backend
cd backend && source .venv/bin/activate && pytest

# Frontend
cd frontend && npm run build
```
Once CI is added (tasks M1-11, M1-12) it runs the same checks on each PR.

## Secrets and student data
- Never commit passwords, API keys, tokens or database credentials. Keep them in a local `.env` file (git-ignored). Commit only `.env.example` with placeholder values.
- Never commit real student names, USNs or marks, nor the faculty's real workbook or the source ZIP files. Use synthetic data. `*.xlsx` and `*.csv` are git-ignored by default for this reason.
- If you commit a secret by mistake: **do not just delete it in a new commit**, because it stays in history. Tell the other developer, rotate or change the secret immediately, and ask for help removing it from history before pushing if possible.

## Shared responsibilities
Both developers must: understand the whole project, review each other's PRs, take part in integration and testing, update documentation when relevant, and make genuine commits. Details are in [docs/TEAM_PLAN.md](docs/TEAM_PLAN.md).

## Labels
`backend`, `frontend`, `database`, `documentation`, `testing`, `bug`, `enhancement`, `high-priority`, `blocked`, plus `task`, `setup` and `needs-faculty`. Use `blocked` with a comment saying what the task is waiting for.
