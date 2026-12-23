# Database

This document gives an overview of Ideator's database schema: the main tables, what they hold and how they relate. For the role of the database in the app, see [ARCHITECTURE](ARCHITECTURE.md).

---

## 1. Overview

| Table | One row per | Written by |
|---|---|---|
| `raw_items` | Scraped item | Ingest |
| `startups` | Company | Ingest |
| `ideas` | Idea | Mine |
| `assessments` | Report on an idea for a target market | Assess |
| `runs` | Launched action | API, then worker |
| `sources` | Source | API |

Two link tables complete the schema: `startup_items` connects startups to the scraped items that describe them, and `idea_startups` connects ideas to the startups that inspired them.

---

## 2. Tables

### `raw_items`

| Column | Description |
|---|---|
| `source` | The source it was scraped from, or `manual` for a pasted URL |
| `url` | Link to the original page, unique to each item |
| `content` | The item's text or data as published, without page clutter such as ads or counters |
| `published_at` | When the item was published, if known, so that the latest information prevails |
| `updated_at` | When the content was first saved or last changed, or when an article was linked to a startup later on |

An article that is not about a single company is linked to no startup. Items are kept permanently. If a page's content has changed when it is scraped again, its row is updated.

### `startups`

| Column | Description |
|---|---|
| `name`, `aliases`, `domain` | Used to match items to the right company |
| `active` | Whether the company is still in business, according to its sources |
| Descriptive fields | One column per field in the README, from `hq_country` to `enabler` |
| `incubator` | Name and batch. Y Combinator batches are always spelled "YC W26", "YC X26" (spring), "YC S26" or "YC F26" |
| `funding_stage` | Unknown, bootstrapped, pre-seed, seed, Series A, or Series B or later |
| `total_raised`, `last_funded_at` | Total in euros, which is the sum of the known rounds if no source states it, and date of the latest known round |
| `revenue_stage` | Unknown, pre-revenue, post-revenue or profitable |
| `embedding` | Vector computed from the profile, stored as a binary blob |
| `embedding_model` | The model that computed it, since vectors from different models can't be compared |
| `updated_at` | When the profile last changed, empty until it is first generated |

A profile is regenerated from all its raw items when one of them has a more recent `updated_at`. If the company has closed, this only happens when a page about it is pasted. Its embedding is then computed again. The existing row is overwritten, so ideas stay linked to it.

### `ideas`

| Column | Description |
|---|---|
| `run_id` | The run that produced it |
| `lens` | The lens that produced it |
| `title`, `pitch`, `what_changed` | The idea itself |
| `target_market` | France, EU or World |
| Breakdown fields | Problem, customer, business model, distribution and enabler, as in `startups` |
| `sources` | JSON: the number, title and address of the web pages that the idea relies on, empty unless its lens searched the web |

### `assessments`

| Column | Description |
|---|---|
| `idea_id`, `run_id` | The idea it covers and the run that produced it |
| `target_market` | France, EU or World |
| `verdict`, `confidence`, `competition` | Kept as columns so that ideas can be filtered by them |
| `report` | JSON: the text of each section, the numbers of the pages each statement cites, and the title and address of these pages |
| `created_at` | Date of the assessment |

### `runs`

| Column | Description |
|---|---|
| `action` | Ingest, mine or assess |
| `params` | JSON: the options chosen at launch, such as the URL, the lens and its parameters, the idea or the force option |
| `status` | Queued, running, succeeded, failed or skipped |
| `progress`, `message` | How far the run is, from 0 to 1, and what it is doing or, once finished, what it did |
| `error`, `llm_cost` | Why it failed, and its cost in US dollars |
| `created_at`, `started_at`, `finished_at` | Timestamps |

The worker takes the oldest queued run, so this table is also the queue.

### `sources`

| Column | Description |
|---|---|
| `name` | The source's name in the registry |
| `enabled` | Whether it is switched on. A source without a row is on |

---

## 3. Conventions

- **Columns or JSON:** data used to filter, sort or join gets its own column. Data that is only displayed is stored as JSON.
- **Access:** tables are defined as SQLAlchemy models, and schema changes go through Alembic migrations.
- **Dates:** datetimes are stored in UTC.
- **Concurrency:** SQLite runs in WAL mode, so the API can read while the worker writes. Only one process can write at a time, so nothing calls a website or a model with unsaved changes.
