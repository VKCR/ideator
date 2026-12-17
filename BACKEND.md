# Backend

This document gives an overview of how Ideator's backend is organized. For the overall design of the app, see [ARCHITECTURE](ARCHITECTURE.md). For the tables, see [DATABASE](DATABASE.md).

---

## 1. Code organization

```
backend/
├── api/        HTTP routes
├── worker/     Takes queued runs and executes them
├── actions/    Ingest, Mine and Assess
├── sources/    One file per source
├── lenses/     One file per lens
├── llm/        Calls to OpenRouter through Pydantic AI
├── db/         SQLAlchemy models and Alembic migrations
└── config      Model used for each task, spending caps
```

The API and the worker are two processes that share this code.

---

## 2. API

| Endpoint | Purpose |
|---|---|
| `GET /startups`, `/startups/{id}` | Browse startups, or get one with its scraped items and the ideas it inspired |
| `GET /ideas`, `/ideas/{id}` | Browse ideas, or get one with its inspirations and assessments |
| `GET /assessments`, `/assessments/{id}` | Browse assessments, or get a full report |
| `GET /plugins`, `PATCH /plugins/{kind}/{key}` | List sources and lenses, and switch them on or off |
| `POST /runs` | Launch an action with its parameters |
| `GET /runs`, `/runs/{id}` | Browse runs, or follow the progress of one |

Lists accept search, filter and sort parameters.

---

## 3. Worker

The worker executes one run at a time, oldest first:

1. Take the next queued run and mark it as running.
2. Call the matching action, which reports its progress and LLM cost along the way.
3. Mark the run as succeeded, skipped, or failed with its error.

A run interrupted by a crash is marked as failed when the worker restarts.

---

## 4. Actions

### Ingest

1. Scrape the enabled sources, or the given URL.
2. Save new and changed items.
3. Match them to startups, creating the ones that don't exist yet.
4. Regenerate the profile and embedding of each startup whose items have changed.

### Mine

1. Unless the run is forced, look for an earlier identical run whose startups have not been updated since. If there is one, skip this run.
2. Load the chosen profiles and pass them to the lens.
3. Save the ideas, linked to the startups that inspired them.

### Assess

1. Give the idea and target market to the research agent, which searches the web.
2. Save its report as a new assessment.

---

## 5. Plug-ins

Sources and lenses are Python classes, listed in a registry by name.

| Plug-in | Receives | Returns |
|---|---|---|
| **Source** | Nothing | Scraped items, each with its URL, content and publication date |
| **Lens** | Startup profiles and a target market | Ideas, each with the startups that inspired it |

Plug-ins do not access the database: the actions load their input and save their output.

---

## 6. LLM calls

Every LLM call goes through the `llm` module, which selects the model configured for the task, validates the output against a Pydantic model, and adds the cost to the current run. A run that reaches its spending cap is stopped and marked as failed.
