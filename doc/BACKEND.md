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

Every lens accepts the same parameters, declared in `lenses/common.py`: the startups chosen by the user or a theme that describes them, but not both, and the number of ideas. All but trend cluster add a target market. They then work in two steps:

1. **Choose.** Give a model a one-line summary of each startup, and ask what to write about. With a theme, it sees the 1,000 startups whose embedding is the closest. Otherwise it sees those the user chose, or all of them, up to the 1,000 with the most traction. Trend cluster has no such limit, since a trend can start among startups that have no traction yet. A pre-seed round does not count as traction, since some directories give one to nearly every company. Between startups with the same traction, those with the most complete profile come first.
2. **Write.** Write each idea with a separate call, from the full profile of its startups.

| Lens | What the model chooses | What the ideas are written from |
|---|---|---|
| Trend cluster | Trends, each with 3 to 50 startups. A startup can belong to several | All the startups of the trend |
| Geographic arbitrage | Startups absent from the target market. This step is left out if the user chose no more startups than the ideas asked for | The startup |
| Vertical swap | At least twice as many verticals as ideas, each rated on pain, budget and reach. The best rated are kept and, between equals, those from different startups | The startup and the verticals it was preferred to |
| Reconfigure | Pieces to combine, from one or more startups. With 60 startups or fewer, the model sees their full profiles | The startups and up to 15,000 characters of the pages about them |

A trend is stored like any idea, with "Not applicable" in the fields that only make sense for a company, and the world as its market.

A startup gives a single geographic arbitrage idea for each market until its profile changes. The other lenses can use a startup again, and tell the model the earlier ideas so that it doesn't repeat them. In every lens, a forced run uses all startups, and launching a failed run again only asks for the missing ideas.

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
| **Lens** | Its own parameters and the force option | Ideas, each with the startups that inspired it, or "skipped" |

Each lens declares the parameters it accepts as a Pydantic model, which the API publishes as a JSON Schema, and reads the profiles it needs from the database. Unless forced, it returns "skipped" if none of these profiles has been updated since its last successful run with the same parameters.

Saving is left to the actions, so that every plug-in's output is stored the same way.

---

## 6. LLM calls

Every LLM call goes through the `llm` module, which selects the model configured for the task, validates the output against a Pydantic model, and adds the cost to the current run. A run that reaches its spending cap is stopped and marked as failed, once the calls under way are finished. So is a run whose costs are not reported, or that meets an error that every call would meet, such as a refused API key. A request that fails or times out is sent again up to twice. OpenRouter gives no cost for these failed requests, so they are not counted.
