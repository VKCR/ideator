# Testing

This document describes how Ideator is tested. For the code being tested, see [BACKEND](BACKEND.md) and [FRONTEND](FRONTEND.md). The commands to run are in [CLAUDE](../CLAUDE.md).

---

## 1. Overview

| Layer | Tool | What is tested |
|---|---|---|
| Backend | Pyright, ruff, pytest | Types, and the API, worker, actions, sources and lenses |
| Frontend | TypeScript, Oxlint, Prettier, Vitest | Types, and logic such as filters stored in the URL |
| Full app | Browser, API | Each change to what the app does, checked by hand |

The automated tests are free, repeatable and work offline: they never call a real website or model.

---

## 2. Backend

- **Database:** tests run against a temporary SQLite file created by the Alembic migrations, so the migrations are tested too.
- **API:** routes are called through FastAPI's test client.
- **Worker:** tests queue a run, let the worker execute it, then check its status, progress and error. They cover failed, skipped and interrupted runs.
- **Sources:** each source is tested on sample pages saved in the repository.
- **LLM calls:** Pydantic AI's test models stand in for the real ones. Tests check what the app does with an answer, including an invalid one or a run that reaches its spending cap.
- **Key rules:** the rules in [ARCHITECTURE](ARCHITECTURE.md), such as not repeating work, each have their own tests.

```
backend/tests/
├── fixtures/     Sample pages, one folder per source
└── ...           Same layout as the code
```

---

## 3. Frontend

Vitest covers the code that contains logic, such as the filters stored in the URL and the Mine form built from a lens's parameters. Components that only display data are not tested.

Test files sit next to the code they test.

---

## 4. Full app

Any change to what the app does is checked by using the feature from end to end, with the API and the worker running. This uses a separate development database, so real data is never touched.

- **Interface:** the feature is used in a browser, and the console is checked for errors.
- **API, worker and actions:** a run is launched, then its status, its errors and the data it saved are checked.

There is no automated browser test suite.

---

## 5. Real sources and models

Whether a website has changed its format, or a model writes good profiles and ideas, can only be checked for real. These checks are launched by hand, on a few items at a time to limit the cost, and are never part of the test suite.
