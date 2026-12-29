<!--
  ⚠️  Base branch must be `develop`, not `main`.
  If the "base:" dropdown above says `main`, change it to `develop` before creating this PR.

  Read CONTRIBUTING.md before opening your first PR.
-->

## Linked issue

Closes #

## What this PR does

<!-- A short summary of the change and why it is needed. -->

## How it was tested

<!-- Commands you ran, tests you added, or steps a reviewer can follow to check the change. -->

## Removes

<!-- If this PR deletes old code, docs or config, list it here. Otherwise delete this section. -->

## Checklist

- [ ] The base branch is `develop`
- [ ] This PR solves one issue, and I commented on that issue to claim it before starting
- [ ] Commit messages and the PR title follow [Conventional Commits](https://www.conventionalcommits.org/)
- [ ] The checks in CONTRIBUTING.md pass locally (backend: `ruff check`, `ruff format --check`, `pytest`; frontend: `pnpm lint`, `pnpm build`)
- [ ] Backend or engine changes are covered by tests (new adapters include a fixture)
- [ ] I have reviewed my own code and take full ownership of it
