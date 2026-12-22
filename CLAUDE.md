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
- Lint and format: `uv run ruff check --fix` and `uv run ruff format`

Frontend, from `frontend/`:

- Install: `pnpm install`
- Run: `pnpm dev`, on http://localhost:5173
- Run all tests: `pnpm test`
- Run one test: `pnpm test src/file.test.ts -t "test name"`
- Lint and check types: `pnpm lint` and `pnpm typecheck`
- Build: `pnpm build`
- Add a shadcn/ui component: `pnpm dlx shadcn@latest add <name>`

Not available yet: starting the API and worker, creating a migration and regenerating the API client. Add each command here once it exists.

## Rules

- Change the schema only through an Alembic migration.
- Make every LLM call through the `llm` module.
- Sources and lenses return data; only actions save it.
- Never edit the generated API client. Regenerate it when the API changes.
- Automated tests never call a real website or model.
- When running the app to check a change, use the development database. Never touch the real one, which holds the user's data.
- Ask before launching anything that spends LLM credits.

## Before calling a change done

- Run the tests and linters for the side you changed.
- For interface changes, check the result in the browser, including the console.
