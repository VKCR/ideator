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

There is no code yet, so there are no commands. Once the tooling exists, list here how to install, run the app, run all tests or a single one, lint, create a migration and regenerate the API client.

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
