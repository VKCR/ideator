# Frontend

This document gives an overview of how Ideator's frontend is organized. For the overall design of the app, see [ARCHITECTURE](ARCHITECTURE.md). For the endpoints it calls, see [BACKEND](BACKEND.md).

---

## 1. Code organization

```
frontend/src/
├── pages/        One folder per dashboard section
├── components/   Shared elements: tables, filters, cards, status badges
├── api/          Generated TypeScript client and data-fetching hooks
├── lib/          Logic shared by the pages, such as filters stored in the URL
└── App           Routes. The shell and its navigation are in `components/Layout`
```

---

## 2. Pages

Routes are handled by React Router.

| Route | Shows | Launches |
|---|---|---|
| `/` | Latest startups, ideas and assessments, and recently funded startups | – |
| `/sources` | Sources, with their on/off switches | Ingest |
| `/startups` | Startup cards, with search and filters | Mine |
| `/startups/:id` | Full profile, the pages it was built from and the ideas it inspired | – |
| `/ideas` | Ideas, with search and filters | Assess |
| `/ideas/:id` | Pitch, breakdown, inspirations and assessments | Assess |
| `/assessments` | Assessments, with search and filters | – |
| `/assessments/:id` | Full report | – |
| `/runs` | Current and past runs | – |
| `/runs/:id` | Parameters, progress, cost and error of a run | A skipped Mine run again, by force |

---

## 3. Data

- **Server data** is fetched and cached by TanStack Query, through one hook per endpoint.
- **Filters, search and sorting** are stored in the URL, so a filtered list can be bookmarked and survives going back.
- **Types** come from the generated client, which is regenerated when the API changes.

---

## 4. Runs

Each action has a launch form, which opens from the pages listed above.

The Mine form starts with the choice of a lens, then shows the parameters that lens declares and the force option. The startups ticked in the list are passed to the lens. The list of ideas and an idea's page link to it with all the startups of an idea ticked. A lens can mark a parameter as hidden when startups are ticked, as the lenses do for the description of the startups. The choices a lens offers, such as a market, get their labels from `lib/labels.ts`.

Once a run is launched, the app polls the API until it finishes, then refreshes the data it affects. If a lens run is skipped, the app says so and offers to force it. An indicator in the navigation shows the current run and its progress on every page.

---

## 5. Look and feel

The interface is built with Tailwind and shadcn/ui components. It favours dense, readable lists over decoration, and is designed for desktop screens.

Every page shares the same frame, with a fixed sidebar on the left and the page content on the right:

```
┌─────────────┬──────────────────────────────────────┐
│ Ideator     │ Startups                      [Mine] │
│             ├──────────────────────────────────────┤
│ Overview    │ Search   Vertical ▾   Stage ▾        │
│ Sources     ├──────────────────────────────────────┤
│ Startups    │ Acme      Invoicing   Seed           │
│ Ideas       │ Globex    Logistics   Series A       │
│ Assessments │ Initech   HR          Pre-seed       │
│ Runs        │ ...                                  │
│             │                                      │
│ ● Ingest 40%│                                      │
└─────────────┴──────────────────────────────────────┘
```

- **Sidebar:** links to the six sections, with the current run at the bottom.
- **List pages:** title and launch button at the top, then search and filters, then the results.
- **Detail pages:** a header with the name and key facts, the main content below, and related items in a column on the right, such as the ideas a startup inspired.
- **Launch forms:** open in a dialog on top of the current page.
