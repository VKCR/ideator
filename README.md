# ideator

A personal tool for brainstorming tech startup ideas by learning from startups that are already working elsewhere.

ideator collects evidence about rising startups from public sources and turns each one into a standardized profile. It then mines those profiles for new ideas using named strategies, with geographic arbitrage into France as the first one. Each candidate idea goes through automated due diligence before it reaches you for review in a local dashboard.

This document is a **functional specification**: it describes what ideator does and how it behaves. The technical architecture is covered in a separate document.

---

## 1. Goals and non-goals

### Goals

- **Surface ideas with evidence behind them.** Every idea traces back to real startups and to the signals that show those startups are working.
- **Make transfer to a target market the main question.** The question is "would this work in France, and does it already exist there?", not just "is this startup interesting?"
- **Support several mining strategies.** Geographic arbitrage is first, but the system makes it straightforward to add new strategies.
- **Grow sources one at a time.** Start with whatever is free and easy, and add sources later without reworking the rest.
- **Get better from your reviews.** Your decisions on ideas shape what comes up next.

### Non-goals

- **Not a multi-user product.** There is one user, no accounts, and no sharing.
- **Not a general startup database.** Profiles exist to feed idea generation, not to be a full Crunchbase replacement.
- **Not a founder-fit filter.** ideator does not rank ideas by the user's skills or by vertical.
- **Not non-tech businesses.** Restaurants, retail shops, leisure venues and similar businesses are out of scope (see §3.2).

---

## 2. Core concepts

| Concept | Definition |
|---|---|
| **Source** | A place ideator gets information from, such as an incubator directory, a funding news feed or a launch platform. Sources are plug-ins. |
| **Signal** | One piece of dated evidence that a startup is rising, such as "accepted into YC W26", "raised a €12M Series A" or "reports $1M ARR". Each signal has a type, a strength, a date and a link to where it came from. |
| **Startup profile** | A standardized card for one company, built by merging every signal and description gathered about it. |
| **Momentum score** | A score per startup computed from its signals, weighted by type, strength and recency. |
| **Lens** | A mining strategy that takes one or more profiles and produces candidate ideas, such as geographic arbitrage or vertical swap. |
| **Idea** | A candidate startup concept produced by a lens. It links to the profiles that inspired it. |
| **Target market** | The market an idea is assessed against. France first, then EU, then World. |
| **Assessment** | The automated due-diligence report on an idea for a given target market. |
| **Review** | Your decision on an idea (shortlist, park or discard), with an optional reason and notes. |

---

## 3. Pipeline

ideator runs as five stages. Each stage can be re-run on its own, and each stage only processes what is new or changed since its last run.

```
Collect ──▶ Profile ──▶ Mine ──▶ Assess ──▶ Review
(signals)   (startups)  (ideas)  (diligence) (you)
                                                │
            ◀──────────── feedback ─────────────┘
```

### 3.1 Collect: gather signals

- Each **source** produces raw items such as a company listing, a funding article or a launch post.
- Each item is turned into one or more **signals** with these fields:
  - `type`: one of the signal types below
  - `date`: when the event happened, not when it was collected
  - `value`: an amount, a batch name or a metric, where one applies
  - `source` and `url`: where the signal came from
  - `strength`: set by signal type and adjustable in configuration
- Indicative signal types, from weakest to strongest:

  | Strength | Signal type | Examples |
  |---|---|---|
  | Low | Launch / visibility | Product Hunt launch, Show HN, press mention |
  | Low–Medium | Selection | Accepted into a recognized incubator or accelerator |
  | Medium | Funding | Pre-seed, seed or Series A or later (scaled by amount) |
  | Medium–High | Growth proxies | Fast headcount growth, many job openings, rising web traffic |
  | High | Revenue / PMF | Public revenue or ARR figures, profitability, verified MRR |

- Collection is **idempotent**: running it twice does not duplicate signals.
- Every signal keeps its original source link, so nothing is shown without provenance.

### 3.2 Profile: build standardized startup cards

Signals and descriptions are resolved to a single company, even when sources spell the name differently or use different domains. Each company gets one **startup profile** with these fields:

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
| Momentum score | Computed from the signals |
| Tech filter | Pass or fail, with a reason |

**Tech filter.** A startup passes only if software or technology is central to its value proposition. Physical-only businesses (restaurants, retail, leisure venues, local services without a tech product) are marked as excluded and are never mined. They stay in the database so they are not re-processed.

Profiles are **living**: new signals update the momentum score, and changed descriptions update the breakdown fields. The profile keeps the date each field was last updated.

### 3.3 Mine: generate ideas through lenses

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

**Deduplication.** When different lenses or runs produce essentially the same idea, they are merged into one idea, and all of its inspirations are kept.

### 3.4 Assess: automated due diligence

Each idea gets an **assessment** for its target market. The assessment is a structured report in which every claim cites its sources:

| Section | Content |
|---|---|
| **Local competition** | Existing companies in the target market doing the same or something close, with their stage and funding. Rated as none, weak, or crowded. |
| **Transfer blockers** | Regulation, payment habits, purchasing processes, language, data availability, and any incumbents protected by the market structure. |
| **Local enablers** | Factors that make the idea easier or more timely in the target market. |
| **Market sizing** | A rough order of magnitude for the target market, with the reasoning shown. |
| **Key risks** | The main reasons this might fail. |
| **Verdict** | Promising, Uncertain or Weak, with a confidence level and a one-paragraph rationale. |

- An assessment is dated and can be re-run. A previous assessment is kept as history and never overwritten.
- If an assessment finds a strong local equivalent, the idea is flagged automatically but is not deleted. That a startup succeeded in France is useful information in its own right.

### 3.5 Review: your decisions

In the dashboard, you give each idea one of these statuses:

- **New:** not yet reviewed (the default)
- **Shortlisted:** worth pursuing
- **Parked:** interesting but not now
- **Discarded:** with a reason from a short list (already exists locally, market too small, blocked by regulation, not interesting, not tech, other) plus free text

You can also:

- Add notes to any idea or profile
- Trigger a fresh assessment, or an assessment for a different target market
- Mark a profile as "more like this" or "not relevant"

**Feedback.** Review decisions shape future runs: discard reasons and "more like this" / "not relevant" marks adjust how ideas are ranked and which profiles lenses focus on.

---

## 4. Dashboard

ideator runs as a **local web server** with a dashboard UI. Main views:

1. **Ideas inbox.** New ideas ranked by verdict and the momentum of their inspirations. Can be filtered by lens, target market, verdict and status.
2. **Idea detail.** The pitch, the breakdown, links to inspiration profiles, the full assessment with sources, assessment history, notes and review actions.
3. **Startups.** A searchable, filterable table of profiles (vertical, model, customer, country, stage, momentum). Each row opens the profile detail with its signal timeline.
4. **Trends.** The output of the trend-cluster lens: clusters with their member startups and momentum over time.
5. **Sources and runs.** Each configured source with its status, the time of its last run, item counts and errors. You can start any stage manually from here.

---

## 5. Data sources

- Sources are **plug-ins** with a common contract: fetch raw items, then turn them into signals and descriptions. Adding a source requires no change to the other stages.
- Sources can be switched on and off individually, and each one has its own schedule.
- **Start with free, easy sources** and add paid or harder ones later. Candidates for the first set:
  - Public incubator and accelerator directories (for example Y Combinator's company directory)
  - Launch platforms (Product Hunt, Show HN)
  - Funding news feeds (tech press RSS feeds, and EU-focused startup news for local competition)
  - Public revenue disclosures (founders publishing their MRR or ARR)
- **Manual input.** You can add a startup by pasting a URL. It then goes through the same Profile → Mine → Assess flow.

---

## 6. Target markets

- **France** is the default and the only target market at first.
- The target market is a **setting**, not hard-coded. The EU, specific EU countries, and "World" can be added later. Assessments and the geographic-arbitrage lens take the target market as a parameter.
- Arbitrage can run **in both directions**. A French success that is missing elsewhere is also worth knowing about, even if it is not the main use.

---

## 7. Open questions

- **Run cadence:** on demand only, or scheduled (for example a nightly collect and a weekly mine)?
- **Your own ideas:** should you be able to submit your own idea for assessment, without an inspiring startup behind it?
- **Running cost:** mining and assessment will likely rely on LLM calls and web research. Should there be a per-run budget or limit?
- **Staleness:** when does a signal or an assessment count as too old to trust, and should it then be refreshed automatically?
- **Ranking:** how exactly should momentum, verdict and your feedback combine into one ordering of the inbox?
