# Ideator architecture

This document describes the technical architecture of Ideator at a high level: its components, its tech stack and the rules that shape it. For what the app does and how it behaves, see the [README](../README.md).

---

## 1. Overview

Ideator is a local, single-user app made of a React frontend, a Python API, a background worker and one SQLite file.

```
React app ──HTTP/JSON──▶ FastAPI ──▶ SQLite ◀── Worker
                               (data + run queue)  │
                                                   ├─▶ Sources (HTTP, RSS, APIs)
                                                   └─▶ Pydantic AI ─▶ OpenRouter
                                                                      (models + web search)
```

---

## 2. Actions

The user launches each of these from the dashboard or the API:

| Action | The user chooses | What it does | LLM cost |
|---|---|---|---|
| **Ingest** | Optionally, a startup URL | Builds startup profiles: scrapes the given URL, or all enabled sources by default, then generates the profiles and embeddings of startups with new or changed items | Low |
| **Mine** | A lens, its parameters and, optionally, whether to force the run | Generates ideas | High |
| **Assess** | One idea and one target market | Researches the idea and writes a cited report | High |

Launching an action creates a **run**, which the worker executes in the background while tracking its status, progress, errors and LLM cost.

---

## 3. Components

### Frontend

A single-page React app. It talks to the API through a TypeScript client generated from the OpenAPI schema, and polls it for run progress.

### API

Serves the data, queues runs, reports on their progress and switches sources on or off.

### Worker

A separate process that executes queued runs and records their progress, errors and LLM cost. The queue is a table in the database.

### Database

Holds raw scraped items, profiles, ideas, assessments, embeddings and runs. Actions exchange data only through it.

### Plug-ins

Each source and each lens is a self-contained module that follows a common interface and is listed in a registry.

### Configuration

A configuration file holds the settings, such as the model used for each task, the spending caps and what each source covers.

---

## 4. Tech stack

| Concern | Choice |
|---|---|
| Frontend | Vite, React, TypeScript, React Router, TanStack Query, Tailwind, shadcn/ui |
| API | Python, FastAPI |
| Storage | SQLite, with SQLAlchemy for access and Alembic for migrations |
| Scraping | httpx and trafilatura, with feedparser planned for the funding news feeds |
| LLM | Pydantic AI through OpenRouter |
| Web search | OpenRouter's built-in web search |
| Embeddings and clustering | NumPy, with scikit-learn planned for the trend cluster lens |
| Tooling | uv, ruff, Pyright and pytest for Python; pnpm, Prettier, Oxlint and Vitest for the frontend |

---

## 5. Key rules

1. **No repeated work.** Ingest regenerates a startup's profile only if one of its scraped items, such as a directory listing or an article, is new or has changed. Unless forced, a Mine run is skipped if the same lens has already run with the same parameters, and the profiles it draws on have not changed since.
2. **Provenance.** Scraped items are stored in their original form and linked to wherever relevant.
3. **History.** Past runs are kept with their date, parameters and outcome. Ideas and assessments from earlier runs stay available after new ones.
