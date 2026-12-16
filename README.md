# Ideator

A personal tool for brainstorming tech startup ideas by learning from startups that are already working elsewhere.

Ideator collects evidence about rising startups from public sources and turns each one into a standardized profile. It then mines those profiles for new ideas using named strategies. Ideas can be put through automated market research, and everything can be browsed in a local dashboard.

This document is a **functional specification**: it describes what Ideator does and how it behaves. The technical architecture is covered in a separate document.

---

## 1. Goals

- **Surface ideas with evidence behind them.** Every idea traces back to real startups and to the signals that show those startups are working.
- **Support several mining strategies.** The system makes it straightforward to add new strategies.
- **Check whether ideas transfer.** For each idea, assess whether it would work in a target market and whether it already exists there.
- **Grow sources one at a time.** Start with whatever is free and easy, and add sources later without reworking the rest.

---

## 2. Core concepts

| Concept | Definition |
|---|---|
| **Source** | A place Ideator gets information from, such as an incubator directory, a funding news feed or a launch platform. Sources are plug-ins. |
| **Startup profile** | A standardized card for one company, built by merging every signal and description gathered about it. |
| **Signal** | One piece of dated evidence that a startup is rising, such as "accepted into YC W26", "raised a €12M Series A" or "reports $1M ARR". Each signal has a type, a date and a link to where it came from. |
| **Momentum score** | A score per startup computed from its signals, weighted by strength and recency. |
| **Lens** | A mining strategy that takes one or more profiles and produces candidate ideas, such as geographic arbitrage or vertical swap. |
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
| Stage | Latest known funding stage and total raised |
| Signals | The full dated list of signals, with links |
| Momentum score | How strongly the startup is rising now, computed from its signals (see below) |

Each **signal** in a profile has these fields:

- `type`: one of the signal types below
- `date`: when the event happened, not when it was collected
- `value`: an amount, a batch name or a metric, where one applies
- `source` and `url`: where the signal came from

Each signal type has a strength, adjustable in configuration. Indicative types, from weakest to strongest:

| Strength | Signal type | Examples |
|---|---|---|
| Low | Launch / visibility | Product Hunt launch, Show HN, press mention |
| Low–Medium | Selection | Accepted into a recognized incubator or accelerator |
| Medium | Funding | Pre-seed, seed or Series A or later (scaled by amount) |
| Medium–High | Growth proxies | Fast headcount growth, many job openings, rising web traffic |
| High | Revenue / PMF | Public revenue or ARR figures, profitability, verified MRR |

The **momentum score** is the sum of a startup's signals, each weighted by its strength and its age:

```
momentum = Σ strength × recency
```

- **Strength** comes from the signal type, and is scaled by the amount for funding and revenue.
- **Recency** starts at 1 and halves every 6 months (adjustable in configuration), so the score falls when no new signals arrive.

Profiles are **living**: ingesting again adds new signals, updates the momentum score and refreshes fields whose source descriptions changed. Each event is recorded as one signal, even if several sources report it. The profile keeps the date each field was last updated.

### 3.2 Mine: generate ideas through lenses

A **lens** is a named, self-contained strategy. It takes profiles as input and outputs ideas. Lenses can be switched on or off and run separately. Initial lenses:

| Lens | What it does | Example output |
|---|---|---|
| **Geographic arbitrage** | Takes a high-momentum startup that is absent from the target market and proposes a localized version. | "X, but for France", adapted to French regulation and buying habits |
| **Vertical swap** | Keeps the problem and business model but applies them to a different customer segment or industry. | "X's workflow tool, for notaries" |
| **Enabler swap** | Starts from an enabler specific to the target market (new regulation, public data release, subsidy scheme) and looks for profiles whose model fits it. | A US model that only becomes possible in France after a new mandate |
| **Unbundle / rebundle** | Pulls one feature out of a large product to stand alone, or combines several point solutions into one. | One module of a large horizontal suite, sold separately |
| **Trend cluster** | Groups profiles that share a problem, model or enabler and that gained momentum together, then names the underlying trend. | "Five vertical AI-agent companies for back-office tasks raised in Q3" |

Every idea has these fields:

- **Title and pitch:** a short pitch of 3–5 sentences
- **Lens:** the lens that produced it
- **Inspirations:** the linked source profiles
- **What changed:** what is different from the inspirations (geography, vertical, model, etc.)
- **Target market:** the market it is aimed at
- **Breakdown:** the same fields as a profile (problem, customer, model, distribution, enabler)

Lens runs are **idempotent**: running a lens again on the same profiles does not produce duplicate ideas.

### 3.3 Assess: automated due diligence

Each idea gets an **assessment** for its target market. The assessment is a structured report in which every claim cites its sources:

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
| **Overview** | See the latest startups, ideas and assessments at a glance, along with the startups whose momentum is rising fastest. |
| **Sources** | See the configured data sources, switch them on or off, and launch an ingestion. |
| **Startups** | Browse, search and filter the startup cards. Open one to see its full profile, its signal timeline and the ideas it inspired. |
| **Ideas** | Browse, search and filter the results of lens runs, and launch new ones. Open an idea to see its pitch, its breakdown, the startups that inspired it and its assessments. |
| **Assessments** | Browse the results of market research runs, and launch new ones on a chosen idea and target market. |
| **Runs** | Follow the progress of every run (ingestion, lens, market research), and look up past runs and their errors. |

Startups, ideas and assessments link to one another, so you can move from an idea to its inspirations or its market research in one click. Runs execute in the background, so you can keep browsing while they progress.

---

## 5. Data sources

- Sources are **plug-ins** with a common contract: fetch raw items, then extract the signals and descriptions that feed startup profiles. Adding a source requires no change to the rest of the app.
- Sources can be switched on and off individually.
- **Start with free, easy sources** and add paid or harder ones later. Candidates for the first set:
  - Public incubator and accelerator directories (for example Y Combinator's company directory)
  - Launch platforms (Product Hunt, Show HN)
  - Funding news feeds (tech press RSS feeds, and EU-focused startup news for local competition)
  - Public revenue disclosures (founders publishing their MRR or ARR)
- **Manual input.** You can add a startup by pasting a URL. Ideator builds its profile from that page, and it can then be used like any other startup.
