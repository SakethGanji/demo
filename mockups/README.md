# Workplace mockups

46 static HTML pages, one per screen state, for porting to another code base. Demo data only: nothing here
calls a backend and the buttons do nothing.

Open `index.html`. The first 14 pages listed there define the design; the other 32 are further states of the
same screens (each Ask outcome, each tab) and only matter when you build that state.

## What is in this folder

| File | What it is |
|---|---|
| `index.html` | thumbnail list linking every page |
| `NN-name.html` | the markup of one screen state |
| `mockups.css` | every style the pages use, in one file (the studio's full stylesheet) |
| `fonts/` | the two fonts the stylesheet loads |
| `img/NN-name.jpg` | a picture of each page at 1440 × 1100 |
| `export.js` | regenerates all of the above from the running studio |

Page numbers: 01–27 Data analyst and the screens every role shares, 30–38 UI tester, 40 Process analyst,
50–54 project-wide places, 60–63 around the project.

## Where the source is

The pages are snapshots of a React feature in `apps/workflow-studio/src/features/subjects/`:

- `SubjectsPage.tsx`: every component (Ask bar, working-on bar, tables, live run, site map, places)
- `demo.ts`: all the demo data, typed
- `subjects.css`: the styles specific to these screens (class prefix `sj-`)

Shared styles come from the studio: `gl-` (glass buttons and surfaces), `nb-` (notebook), `wk-` (work),
`bt-` (bots). In `mockups.css` they are all merged. When porting, `subjects.css` is the part that is new.

To regenerate after a change: run the studio on port 5173, then `node mockups/export.js`.

## The design in one page

Three roles, each with its own tools and its own way of storing what it learns. They share the Ask bar, the
tables, notes and facts, and the workflow and app builders.

| Role | Works on | Its own tools | Its own storage |
|---|---|---|---|
| Data analyst | a dataset | `schema.describe`, `query.search/get/run/save/new_version` | saved queries with versions, query runs |
| UI tester | a site | `browser.open/act/read`, `site.pages/page/path/describe`, `test.save/run/explain` | site map (pages, elements, links, page versions), kept tests, test runs |
| Process analyst | a process | `doc.list/read/search`, `repo.read/search`, `process.save` | processes and their steps, each step with its source |

Shared by all three: `table.*`, `note.save`, `fact.*`, `usecase.*`, `workflow.*`, `app.*`, and the seven
`finish.*` outcomes.

Full definitions:

- `PLAN-BOTS-BACKEND.md` section 14: the agent loop, storage, and every tool with arguments and effect
- `PLAN-BOTS-BACKEND.md` section 15: the UI tester's browser steps and site map
- `PLAN-BOTS-REVIEW.md` sections 5 and 6: the reviews the design came from, use cases, risks
