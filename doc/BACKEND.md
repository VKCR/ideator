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
├── lenses/     One file per lens, and what they share in common.py
├── llm/        Calls to OpenRouter through Pydantic AI
├── citations   Citing the pages that a web research found
├── errors      Failures worded for the user
├── db/         SQLAlchemy models and Alembic migrations
└── config      Settings, such as the model used for each task and the spending caps
```

The API and the worker are two processes that share this code.

---

## 2. API

| Endpoint | Purpose |
|---|---|
| `GET /startups`, `/startups/{id}` | Browse startups, or get one with its scraped items and the ideas it inspired |
| `GET /startups/filters` | List the countries and incubators to filter startups by |
| `GET /ideas`, `/ideas/{id}` | Browse ideas, or get one with its inspirations and assessments |
| `GET /assessments`, `/assessments/{id}` | Browse assessments, or get a full report |
| `GET /sources`, `PATCH /sources/{name}` | List sources, and switch them on or off |
| `GET /lenses` | List lenses and the parameters each one accepts |
| `POST /runs` | Launch an action with its parameters |
| `GET /runs`, `/runs/{id}` | Browse runs, or follow the progress of one |

Lists accept search, filter and sort parameters, and return one page at a time with the total number of results.

Launching a run is refused while an identical one is queued or running.

---

## 3. Worker

The worker executes one run at a time, oldest first:

1. Take the next queued run and mark it as running.
2. Call the matching action, which reports its progress and LLM cost along the way.
3. Mark the run as succeeded, skipped, or failed with its error.

A run interrupted by a crash is marked as failed when the worker restarts. Only one worker can run on a database.

---

## 4. Actions

### Ingest

1. Scrape the enabled sources.
2. Save new and changed items. For a new article, ask a model which company it is about first. An article about no single company is saved without a startup, so that it is not paid for again.
3. Match them to startups, creating the ones that don't exist yet. Two items are about the same startup if they give the same domain or, when one of them has no domain, the same name.
4. Regenerate the profile of each startup whose items have changed, several at a time, and save each one as soon as it is ready.
5. Compute the embeddings that are missing or come from another model than the configured one.

A profile or an article that fails does not stop the run. It is reported, and tried again by the next ingestion.

Given a URL, the run covers that page only:

1. Fetch the page and extract its text. Only public web addresses are opened, including after a redirect.
2. Ask a model which company the page is about, as for an article. Its website is kept only if the page's address, text or links confirm it.
3. Save the page, match it to a startup by the rule above, and write that startup's profile and embedding.

A page already scraped by a source is left to that source, and the run is skipped. The exception is an article in which no company was found: the model looks again.

### Mine

1. Call the lens with its parameters and the force option.
2. Save the ideas it returns, linked to the startups that inspired them, or mark the run as skipped. If the lens stops before the end, for example at its spending cap, the ideas it already wrote are still saved. The run is then marked as failed, as it is when an idea could not be written, so that the same run can be launched again.

The geographic arbitrage lens works in two steps:

1. Give a model a one-line summary of each startup that is neither based in the target market nor serving it, and ask for the best ones to bring there. At most 1,000 are compared: the closest to the theme by embedding or, without a theme, those with the most traction. A pre-seed round does not count as traction, since some directories give one to nearly every company. Between startups with the same traction, those with the most complete profile come first. This step is left out when the user has chosen the startups, unless a theme or a smaller number of ideas is given.
2. Write one idea for each startup chosen.

Startups that already inspired an idea for this market are left out until their profile changes. A forced run includes them, and gives the model the earlier ideas so that it proposes something different.

The vertical swap lens works in the same two steps, with these differences:

- The model chooses pairs of a startup and a new customer, even when the user has chosen the startups. One startup can give several ideas.
- Startups already in the target market are included, since the customer changes. The market can also be the world.
- A startup is left out only if it already inspired an idea for the same market and the same requested customer. When a failed run is launched again, its startups can still be used, and only the missing ideas are asked for.

The trend cluster lens works in three steps:

1. Group similar startups by comparing their embeddings, with average-linkage clustering, and without a model. The result is a tree: from the top, any branch that has more than 15 startups or is too varied is split, and groups of fewer than 4 are dropped.
2. Give a model the groups, up to 1,000 startups in all: the closest to the theme first or, without a theme, the most similar ones. It chooses the best trends, names them and leaves out the startups that don't belong. Each group gives one trend at most.
3. Write one idea for each trend, from the profiles of all its startups.

When the user has chosen the startups, they form a single trend and the first two steps are left out. A group is used once at least 3 of its startups have inspired an idea together, until one of these changes or most of the group is new or has changed. If a startup has no usable embedding, the run fails and asks for an ingestion, which computes it. When a failed run is launched again, only the missing ideas are asked for.

The enabler swap lens works in four steps:

1. Give a model the target market, the date and the theme, and let it search the web for what recently became possible or necessary there: laws, public data, subsidies. It is told the enablers of the earlier ideas, to look for others.
2. From its notes and the numbered pages found, list the enablers. As in an assessment, each one must cite its pages by their number, and an unknown number is refused.
3. For each enabler, take the 60 startups absent from the market whose embedding is the closest, and ask a model for the best pairs of an enabler and a startup. Each enabler is used once.
4. Write one idea for each pair, from the pages cited and the startup's profile. The idea keeps the title and address of these pages.

When a failed run is launched again, only the missing ideas are asked for, from a new research.

The unbundle / rebundle lens works in one of two directions:

- **Unbundle.** A model chooses startups whose product does several jobs, from their one-line summaries. Each one then gives an idea, written from its profile and up to 15,000 characters of the pages about it, since only these list what the product does in detail.
- **Rebundle.** A model chooses groups of 2 to 4 startups that sell different things to the same customer. Each group gives an idea, written from their profiles.

When the user has chosen the startups, the choice is left out: each one is unbundled, or all of them are combined into a single idea. A startup is used once for each market and direction until its profile changes, except in combinations chosen by the user. When a failed run is launched again, only the missing ideas are asked for.

### Assess

1. **Research.** Give the idea and target market to a model that searches the web, through OpenRouter's Exa search. It returns notes, and code collects the address, title and an excerpt of every page the searches found.
2. **Write.** Give the notes and the numbered pages to the model, which writes the report and cites pages by their number. A number that is not in the list is refused and the model corrects it, so a report can't cite a page that was not found.
3. Save the report as a new assessment, with the pages it cites.

Competitors, blockers and enablers must cite at least one page. A step of the market sizing or a risk may rest on an assumption, and is then shown as having no source.

---

## 5. Plug-ins

Sources and lenses are Python classes, listed in a registry by name.

| Plug-in | Receives | Returns |
|---|---|---|
| **Source** | An HTTP client | Scraped items, each with its URL, content, publication date, the name and website of the company, and whether it is still in business. An article comes with its links instead of the company |
| **Lens** | Its own parameters and the force option | Ideas, each with the startups that inspired it and any web pages it relies on, or "skipped" |

Each lens declares the parameters it accepts as a Pydantic model, which the API publishes as a JSON Schema, and reads the profiles it needs from the database. Unless forced, it returns "skipped" if none of these profiles has been updated since its last successful run with the same parameters.

Saving is left to the actions, so that every plug-in's output is stored the same way.

---

## 6. LLM calls

Every LLM call goes through the `llm` module, which selects the model configured for the task, validates the output against a Pydantic model, and adds the cost to the current run. A run that reaches its spending cap is stopped and marked as failed, once the calls under way are finished. So is a run whose costs are not reported, or that meets an error that every call would meet, such as a refused API key. A request that fails or times out is sent again up to twice. OpenRouter gives no cost for these failed requests, so they are not counted.
