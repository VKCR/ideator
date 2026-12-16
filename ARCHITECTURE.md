# Ideator architecture

This document describes the technical architecture of Ideator at a high level: its components, its tech stack and the rules that shape it. For what the app does and how it behaves, see the [README](README.md).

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
| **Ingest** | Optionally, a startup URL | Builds startup profiles: scrapes the given URL, or all enabled sources by default, merges what it finds into new or existing profiles, then updates their embeddings | Low |
| **Mine** | A lens, the startups to use and a target market | Generates ideas | High |
| **Assess** | One idea and one target market | Researches the idea and writes a cited report | High |

Profiles can also be rebuilt from the stored raw items, for example after a prompt change.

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

Holds raw scraped items, signals, profiles, ideas, assessments, embeddings and runs. Actions exchange data only through it.

### Plug-ins

Each source and each lens is a self-contained module that follows a common interface and is listed in a registry.

### Configuration

A configuration file holds the strength of each signal type, the recency half-life, the model used for each task and the spending caps.

---

## 4. Tech stack

| Concern | Choice |
|---|---|
| Frontend | Vite, React, TypeScript, TanStack Query |
| API | Python, FastAPI |
| Storage | SQLite, with SQLAlchemy for access and Alembic for migrations |
| Scraping | httpx, feedparser |
| LLM | Pydantic AI through OpenRouter |
| Web search | OpenRouter's built-in web search |
| Clustering | NumPy, scikit-learn |
| Tooling | uv, ruff and pytest for Python; pnpm for the frontend |

---

## 5. Key rules

1. **No repeated work.** Ingest compares each scraped item, such as a company listing or an article, with the version already in the database. Only items that are new or whose content has changed are sent to the LLM and used to update profiles. A Mine run is identified by a hash of its inputs, prompt version and model, and is skipped if an identical run has already succeeded, unless the user forces it.
2. **Provenance.** Scraped items are stored in their original form and linked to wherever relevant.
3. **History.** Past runs are kept with their date, parameters and outcome. Ideas and assessments from earlier runs stay available after new ones.
