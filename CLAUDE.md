# CLAUDE.md

Ideator is a local, single-user app that builds startup profiles from public sources, mines them for ideas and assesses those ideas.

## Docs

Read the relevant doc before changing an area, and update it in the same change if the design moves.

- [README.md](README.md): what the app does
- [doc/ARCHITECTURE.md](doc/ARCHITECTURE.md): components, tech stack, key rules
- [doc/DATABASE.md](doc/DATABASE.md): tables and conventions
- [doc/BACKEND.md](doc/BACKEND.md): code layout, API, worker, actions, plug-ins
- [doc/FRONTEND.md](doc/FRONTEND.md): pages, data fetching, look and feel
- [doc/TESTING.md](doc/TESTING.md): what to test and how

## Commands

Backend, from `backend/`:

- Install: `uv sync`
- Run all tests: `uv run pytest`
- Run one test: `uv run pytest tests/test_file.py::test_name`
- Lint and format: `uv run ruff check --fix` and `uv run ruff format`, or `uv run ruff check` and `uv run ruff format --check` to only check
- Check types: `uv run pyright --warnings`
- Create or update the database: `uv run alembic upgrade head`
- Run the API: `uv run uvicorn api.main:app --reload`, on http://localhost:8000
- Run the worker: `uv run python -m worker`. Restart it after changing the code
- Create a migration: edit `db/models.py`, then `uv run alembic revision --autogenerate -m "what changes"` and check the result

These commands use the development database, `backend/data/dev.db`. The user's real one is `backend/data/ideator.db`, selected with `IDEATOR_DB=data/ideator.db`.

Frontend, from `frontend/`:

- Install: `pnpm install`
- Run: `pnpm dev`, on http://localhost:5173
- Run all tests: `pnpm test`
- Run one test: `pnpm test src/file.test.ts -t "test name"`
- Lint and format: `pnpm lint` and `pnpm format`, or `pnpm format:check` to only check
- Check types: `pnpm typecheck`
- Build: `pnpm build`
- Regenerate the API client: `pnpm generate`
- Add a shadcn/ui component: `pnpm dlx shadcn@latest add <name>`

Hooks in `.claude/hooks/` format, lint and type-check each edited file, and run every check and test when Claude tries to finish. If something fails, fix it only if your own changes caused it or the user asked you to. Otherwise change nothing and tell the user what fails: the hook then lets you finish. In a new worktree, run both install commands first.

Model calls need `OPENROUTER_API_KEY` in `backend/.env`. To check an ingestion on a few startups, start the worker with `IDEATOR_MAX_PROFILES=5`: the others wait for the next ingestion.

Built so far: the Y Combinator source, pasted pages and the geographic arbitrage lens. Update this list as other sources and lenses are added.

## Rules

- Change the schema only through an Alembic migration.
- Make every LLM call through the `llm` module.
- Sources and lenses return data; only actions save it.
- Never edit the generated API client. Regenerate it when the API changes.
- Automated tests never call a real website or model.
- When running the app to check a change, use the development database. Never touch the real one, which holds the user's data.
- Ask before launching anything that spends LLM credits.

## Making a change

The main session works directly on `main`. A sub-agent that writes code works in its own worktree and branch. Whoever writes the change is its **author**.

Every change goes through these steps in order:

1. **Check.** The author runs the tests, linters and type checks for the side changed. If the change affects what the app does, they also run the app on the development database, use the feature from end to end and check the result. For interface changes, that means in the browser, including the console.
2. **Review loop.** The author and the `reviewer` sub-agent go back and forth until the bugs are ironed out, as described below.
3. **Final review.** The user always reviews the change themselves. Show them the change, the main problems the loop fixed, and anything left open. Wait for their explicit approval.
4. **Land.** Commit to `main`, or merge the branch into it, then push.

If the user asks for edits in the final review, go back to step 1.

### Review loop

The main session runs the loop, including when the author is a sub-agent. In each round:

1. Start a new `reviewer`. Tell it what to review, what the change is meant to do, and every finding from earlier rounds with the author's answer.
2. If it approves, the loop ends. Leave the change as it is, and pass any remaining nits on to the user.
3. Otherwise, the author fixes each blocking finding or disputes it with evidence, fixes nits where it is quick and safe, and repeats the checks. Then start the next round.

Stop after 5 rounds, or sooner if the same finding keeps coming back. The change has then not passed: take the open findings to the user.

A branch must be up to date with `main` when it is reviewed. If `main` has moved by the time it lands, update the branch and repeat the checks. If that causes conflicts or failures, go back to step 1.
