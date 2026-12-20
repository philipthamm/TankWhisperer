# Contributing

Use English for code, commits, issues and documentation. Run the same checks as CI on a feature branch and open a pull request against main.

```sh
pip install -r requirements-ci.txt
pip install --no-deps -e . --no-build-isolation
ruff check .
ruff format --check .
python -m compileall -q tankwhisperer
pytest --cov=tankwhisperer --cov-fail-under=80
python -m playwright install chromium
pytest tests/browser/test_ui.py
TANK_SCREENSHOTS=docs/screenshots pytest tests/browser/test_ui.py
python scripts/check_docs.py
shellcheck scripts/*.sh
actionlint
```

The browser tests write images to `artifacts/screenshots/` by default. Review screenshots before committing updates. Use `python scripts/assets.py` with CairoSVG and Pillow to regenerate raster branding and diagrams.

## GitHub workflow

The default branch is `main`. The branch rule requires a pull request, resolved conversations, linear history and up-to-date branches. The active [Protect main ruleset](https://github.com/philipthamm/TankWhisperer/rules/29823329) requires the `ci-required` check from GitHub Actions, with no bypass actors. The repository uses squash merging and deletes merged head branches.

```sh
gh repo view philipthamm/TankWhisperer --json defaultBranchRef,visibility
gh api repos/philipthamm/TankWhisperer --jq '{allow_auto_merge,allow_squash_merge,allow_merge_commit,allow_rebase_merge,delete_branch_on_merge}'
gh api repos/philipthamm/TankWhisperer/rules/branches/main
gh pr checks
gh pr merge --auto --squash
gh pr view --json state,mergeCommit
```

After a successful pull request CI run, the Auto-merge workflow requests GitHub's native squash merge for the tested commit of a non-draft pull request from a repository member's branch. Drafts get a fresh CI run when marked ready for review. GitHub enforces the `main` ruleset, including the required `ci-required` check, resolved conversations and an up-to-date branch. Bring stale branches up to date to run CI again.

Fork and bot pull requests require explicit maintainer opt-in. CI has read-only permissions. The separate Auto-merge workflow uses its GitHub token to request the merge through the API. It does not check out pull request code.

## Release gate

Before tagging v1.0.0, complete the [hardware acceptance record](docs/hardware/validation.md), verify Home Assistant availability handling and review the [project plan](PROJECT_PLAN.md). Passing x86_64 tests validates the mock and application logic. ARMv6 timing, power, GPIO and installation require a physical Pi.
