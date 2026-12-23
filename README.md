# Ideator

A personal tool for brainstorming tech startup ideas by learning from startups that are already working elsewhere.

Ideator collects evidence about rising startups from public sources and turns each one into a standardized profile. It then mines those profiles for new ideas using named strategies. Ideas can be put through automated market research, and everything can be browsed in a local dashboard.

This document is a **functional specification**: it describes what Ideator does and how it behaves. The technical architecture is covered in a separate document.

---

## 1. Goals

- **Surface ideas with evidence behind them.** Every idea traces back to real startups, the traction they have gained and the pages that document it.
- **Support several mining strategies.** The system makes it straightforward to add new strategies.
- **Check whether ideas transfer.** For each idea, assess whether it would work in a target market and whether it already exists there.
- **Grow sources one at a time.** Start with whatever is free and easy, and add sources later without reworking the rest.

---

## 2. Core concepts

| Concept | Definition |
|---|---|
| **Source** | A place Ideator gets information from, such as an incubator directory, a funding news feed or a launch platform. Sources are plug-ins. |
| **Startup profile** | A standardized card for one company, built by merging everything gathered about it. It describes what the company does and its traction: incubator, funding stage and revenue stage. |
| **Lens** | A mining strategy that produces candidate ideas from startup profiles, such as geographic arbitrage or vertical swap. |
| **Idea** | A candidate startup concept produced by a lens. It links to the profiles that inspired it. |
| **Assessment** | An automated due-diligence report on an idea, done for a target market. Target markets are, in order of priority: France, EU, World. |

---

## 3. How it works

Ideator works in three steps, each launched separately. Each step uses the results of the previous one.

```
Ingest ────▶ Mine ───▶ Assess
(startups)   (ideas)   (diligence)
```

### 3.1 Ingest: build startup profiles

Ingestion scrapes the enabled sources (YC batches, funding articles, launch posts, etc.) and aggregates what it finds into one **startup profile** per company, even when sources spell the name differently or use different domains. Each profile has these fields:

| Field | Description |
|---|---|
| Identity | Name, website, HQ country, markets served, founding year |
| One-liner | What the company does, in one sentence |
| Problem | The pain it addresses |
| Customer | Who pays: B2B or B2C, segment, company size or persona |
| Vertical | The industry it serves |
| Business model | Subscription, marketplace take rate, usage-based, transactional, etc. |
| Pricing | Price points, if public |
| Distribution | How it acquires customers: product-led, sales-led, partnerships, SEO, etc. |
| Enabler ("why now") | The technology, regulation or behaviour shift that makes it possible now |
| Incubator | Incubator or accelerator and batch, such as "YC W26" |
| Funding | Stage (bootstrapped, pre-seed, seed, Series A, Series B or later), total raised and date of the latest round |
| Revenue | Stage (pre-revenue, post-revenue, profitable) |

Funding and revenue stages are marked as unknown until a source mentions them. Each profile links to the pages it was built from, and says if the company has closed.

Profiles are **living**: when there is new or changed information about a startup, the next ingestion regenerates its profile from everything gathered about it. The profile keeps the date it was last updated.

### 3.2 Mine: generate ideas through lenses

A **lens** is a named, self-contained strategy. Each lens has its own input parameters, such as a set of startups, a target market or a free-text theme, and outputs ideas. Initial lenses:

| Lens | What it does | Example output |
|---|---|---|
| **Geographic arbitrage** | Takes a startup with strong traction that is absent from the target market and proposes a localized version. | "X, but for France", adapted to French regulation and buying habits |
| **Vertical swap** | Keeps the problem and business model but applies them to a different customer segment or industry. | "X's workflow tool, for notaries" |
| **Enabler swap** | Starts from an enabler specific to the target market (new regulation, public data release, subsidy scheme) and looks for profiles whose model fits it. | A US model that only becomes possible in France after a new mandate |
| **Unbundle / rebundle** | Pulls one feature out of a large product to stand alone, or combines several point solutions into one. | One module of a large horizontal suite, sold separately |
| **Trend cluster** | Groups similar profiles that share a problem, model or enabler, names the underlying trend and proposes what these startups leave open. | "Six startups automate customs brokerage: a tool for the importers who switch between brokers" |

Every idea has these fields:

- **Title and pitch:** a short pitch of 3–5 sentences
- **Lens:** the lens that produced it
- **Inspirations:** the linked source profiles
- **What changed:** what is different from the inspirations (geography, vertical, model, etc.)
- **Target market:** the market it is aimed at
- **Breakdown:** the same fields as a profile (problem, customer, model, distribution, enabler)
- **Sources:** the web pages that prove its enabler, for the enabler swap lens

Lens runs are **idempotent**: running a lens again with the same parameters on unchanged profiles does not produce duplicate ideas. A run can be forced to get new ideas from the same profiles.

### 3.3 Assess: automated due diligence

Each idea gets an **assessment** for its target market. The assessment is a structured report in which every fact found on the web cites its sources, and assumptions are shown as such. Only its summaries, which repeat these facts, have no citations of their own:

| Section | Content |
|---|---|
| **Local competition** | Existing companies in the target market doing the same or something close, with their stage and funding. Rated as none, weak, or crowded. |
| **Transfer blockers** | Regulation, payment habits, purchasing processes, language, data availability, and any incumbents protected by the market structure. |
| **Local enablers** | Factors that make the idea easier or more timely in the target market. |
| **Market sizing** | A rough order of magnitude for the target market, with the reasoning shown. |
| **Key risks** | The main reasons this might fail. |
| **Verdict** | Promising, Uncertain or Weak, with a confidence level and a one-paragraph rationale. |

An assessment is dated and can be re-run. A previous assessment is kept as history and never overwritten.

---

## 4. Dashboard

Ideator is used through a dashboard served by a **local web server**:

| Section | What you can do there |
|---|---|
| **Overview** | See the latest startups, ideas and assessments at a glance, along with the most recently funded startups. |
| **Sources** | See the configured data sources, switch them on or off, and launch an ingestion. |
| **Startups** | Browse, search and filter the startup cards, and launch a lens. Open one to see its full profile, the pages it was built from and the ideas it inspired. |
| **Ideas** | Browse, search and filter the ideas produced by lenses, and launch market research on one for a chosen target market. Open an idea to see its pitch, its breakdown, the startups that inspired it and its assessments. |
| **Assessments** | Browse, search and filter the results of market research, and open one to read the full report. |
| **Runs** | Follow the progress of every run (ingestion, lens, market research), and look up past runs and their errors. |

Startups, ideas and assessments link to one another, so you can move from an idea to its inspirations or its market research in one click. Runs execute in the background, so you can keep browsing while they progress.

---

## 5. Data sources

- Sources are **plug-ins** with a common contract: fetch raw items, then extract the information that feeds startup profiles. Adding a source requires no change to the rest of the app.
- Sources can be switched on and off individually.
- **Start with free, easy sources** and add paid or harder ones later. Candidates for the first set:
  - Public incubator and accelerator directories (for example Y Combinator's company directory)
  - Launch platforms (Product Hunt, Show HN)
  - Funding news feeds (tech press RSS feeds, and EU-focused startup news for local competition)
  - Public revenue disclosures (founders publishing their MRR or ARR)
- **Manual input.** You can add a startup by pasting a URL. Ideator builds its profile from that page, and it can then be used like any other startup.

---

## 6. Getting started

Ideator currently includes the directories of Y Combinator, a16z speedrun and Antler, funding news from EU-Startups and AlleyWatch, pasted pages, the geographic arbitrage, vertical swap, trend cluster and enabler swap lenses, and assessments. The other sources and lenses described above are still to come.

You need [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org/) 24 or 26, [pnpm](https://pnpm.io/) and an [OpenRouter](https://openrouter.ai/) API key.

1. Install the dependencies: `uv sync` in `backend/`, and `pnpm install` in `frontend/`.
2. Put your key in `backend/.env`: `OPENROUTER_API_KEY=...`
3. Choose the database in each terminal used for the backend: `export IDEATOR_DB=data/ideator.db`. Without it, Ideator uses the development database, `data/dev.db`.
4. Create the database, or update it after a new version: `uv run alembic upgrade head` in `backend/`.
5. Start the three programs, each in its own terminal:
   - the API: `uv run uvicorn api.main:app` in `backend/`
   - the worker: `uv run python -m worker` in `backend/`
   - the dashboard: `pnpm dev` in `frontend/`
6. Open http://localhost:5173 and launch an ingestion from **Sources**.

The first ingestion covers about 2,400 startups, takes about 20 minutes and costs about $2. A lens run costs about $0.20 for five ideas, or $0.50 for enabler swap, which searches the web, and an assessment about $0.25. The models used, the most a run can spend and how far back each source goes are set in `backend/config.toml`.
