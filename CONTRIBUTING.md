# Contributing to UP Live Events

Thanks for your interest in contributing. This guide explains how to pick up work, open a pull request, and get it merged.

UP Live Events lists tech and startup events in one place. It started with Lucknow and is growing to all of Uttar Pradesh. The repository keeps its original name.

- [Product spec](docs/product-spec.md): what we are building, and why.
- [Architecture](docs/architecture.md): how it fits together, and what changes from today's code.
- [AGENTS.md](AGENTS.md): what a coding agent has to read first, if you use one.

> [!IMPORTANT]
> **All pull requests must target the `develop` branch, not `main`.**
> GitHub selects `main` by default — change the base branch to `develop` before you open the PR.
> `main` only receives releases from `develop`. PRs against `main` will be asked to retarget.

## Ways to contribute

- **Pick up a confirmed issue.** Open work is tracked in [issues](https://github.com/LucknowAI/lucknow-live-events/issues). Issues labelled [`good first issue`](https://github.com/LucknowAI/lucknow-live-events/labels/good%20first%20issue) are a good place to start.
- **Report a bug or suggest a feature.** Open an issue and wait for a maintainer to confirm it before you work on it. Describe what happened, what you expected, and how to reproduce it.
- **Suggest a platform or community.** If a tech or startup community in Uttar Pradesh publishes events on a platform we don't cover yet, open an issue with a link to its events page.

## Before you start

1. **Check that the issue is confirmed.** A maintainer has to confirm an issue before anyone works on it. Issues opened by a maintainer are already confirmed. For any other issue, wait until a maintainer adds the [`confirmed`](https://github.com/LucknowAI/lucknow-live-events/labels/confirmed) label, even if you opened it yourself. We may already be replacing that code, or want a different approach.
2. **Check its "Start after" line.** If the issue has one, start only after the issues listed there are merged.
3. **Claim the issue.** Comment "I'm picking this up" on the issue and start. You don't need to be assigned. If someone has already claimed it, pick another issue.
4. **One issue per pull request.** Each PR should solve exactly one issue. If you find something else that needs fixing, open a separate issue.
5. **No issue, no PR.** The only exception is a typo fix.

If a claimed issue has no pull request (a draft is fine) after 7 days, anyone may claim it.

## Workflow

1. **Fork** the repository and clone your fork.
2. **Branch from `develop`:**

   ```bash
   git remote add upstream https://github.com/LucknowAI/lucknow-live-events.git
   git fetch upstream
   git switch -c <type>/<short-description> upstream/develop
   ```

   Example branch names: `feat/bevy-adapter`, `fix/event-date-timezone`, `docs/readme-setup`.

3. **Make your change.** Keep it focused on the issue. One PR should touch one layer (`engine`, `backend`, `frontend`, `db`, `infra` or `docs`) wherever possible.
4. **Run the checks** (see below) and make sure they pass.
5. **Push to your fork** and open a pull request **into `LucknowAI/lucknow-live-events:develop`**.
6. **Fill in the whole PR template.** Link the issue with `Closes #<number>`, cover every item, and tick "I have reviewed my own code and take full ownership of it" once you have.
7. **Add screenshots if the website changes:** at 360, 768 and 1440 px wide, in light and dark once the new design is in place.

Keep your branch up to date with `develop` by rebasing, not merging:

```bash
git fetch upstream
git rebase upstream/develop
git push --force-with-lease
```

## Commit messages

We use [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<optional scope>): <short summary in the imperative mood>
```

| Type | Use for |
|---|---|
| `feat` | A new feature |
| `fix` | A bug fix |
| `docs` | Documentation only |
| `refactor` | Code change that neither fixes a bug nor adds a feature |
| `test` | Adding or fixing tests |
| `chore` | Tooling, dependencies, build config |

Examples: `feat(engine): add Unstop adapter`, `fix(api): handle events without an end date`.

Keep the summary under 72 characters. Use the body to explain *why* the change was needed.

## Running checks

**Backend** (Python 3.12 with [uv](https://docs.astral.sh/uv/), from `backend/`):

```bash
uvx ruff@0.12.12 check .
uvx ruff@0.12.12 format --check .
uv run pytest
```

The tests need a PostgreSQL database. Set `TEST_DATABASE_URL` to one whose name ends in `_test`. If the format check fails, run `uvx ruff@0.12.12 format .` to fix it.

**Frontend** (from `apps/web/`, using [pnpm](https://pnpm.io/)):

```bash
pnpm install
pnpm lint
pnpm build
```

Please use `pnpm` for all JavaScript dependencies — don't commit a `package-lock.json` or `yarn.lock`.

CI runs the same checks on every pull request. If one fails, open the failing job under the **Checks** tab, fix the problem and push again.

## Project guidelines

- **Event sources are platform adapters.** Each platform (Bevy, Unstop, Luma, …) has one adapter that reads its public data and maps it to our standard event shape. A new adapter must ship with a saved sample response (fixture) and a test that runs against it, so the test never needs the network.
- **No AI in the core flow.** Fetching, filtering and storing events use plain HTTP and rules. Don't add calls to LLM providers without an issue that has been agreed with the maintainers.
- **Keep it simple.** Prefer the smallest change that solves the issue. Avoid new dependencies unless the issue calls for them.
- **Clear over clever.** Write code that is readable and maintainable: plain names, small functions, and no tricks the next person has to decode.
- **Own your change.** Review your own code before you open a pull request. You should be able to explain any part of it, and fix it if it breaks.
- **Schema changes** go through an Alembic migration in `backend/alembic/`. Add one only if your issue asks for it.

## Security

- **Never commit secrets** — `.env` files, API keys, tokens or passwords. Use `.env.example` to document new variables.
- If you find a security vulnerability, **do not open a public issue**. Contact the maintainers privately through the [LucknowAI](https://github.com/LucknowAI) organisation instead.

## Review

- A maintainer will review your PR once its checks pass and every item in the PR template is covered. Please respond to feedback by pushing new commits to the same branch.
- The PR title should follow the commit message format above.
- Be patient and kind — everyone here contributes in their own time.

## License

By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).
