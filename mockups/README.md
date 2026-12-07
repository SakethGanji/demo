# Workplace mockups

57 static HTML pages, one per screen state, for porting to another code base. Demo data only: nothing here
calls a backend and the buttons do nothing.

Open `index.html`. The first 19 pages listed there define the design; the other 38 are further states of the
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
50–54 project-wide places, 60–63 around the project, 64–74 the session-first layout (new session, plan card
for several roles, session views, workspace).

`viewer.html` is a single-file viewer of all pages, for sharing.

## Where the source is

The pages are snapshots of a React feature in `apps/workflow-studio/src/features/subjects/`:

- `SubjectsPage.tsx`: every component (Ask bar, working-on bar, tables, live run, site map, places)
- `demo.ts`: all the demo data, typed
- `subjects.css`: the styles specific to these screens (class prefix `sj-`)

Shared styles come from the studio: `gl-` (glass buttons and surfaces), `nb-` (notebook), `wk-` (work),
`bt-` (bots). In `mockups.css` they are all merged. When porting, `subjects.css` is the part that is new.

To regenerate after a change: run the studio on port 5173, then `node mockups/export.js`.

## The design in one page

The full plan is `PLAN-MASTER.md` at the repository root. It is the single source of truth: user flow,
screens and their components, the calls between screen and backend, backend structure, each role's tools
and stored data, how roles work together, and the build order. Section 2.4 of that file maps each screen
component to the backend call behind it.

There is no home page. A project opens on **New session**; past sessions are listed on the left, and the
places where kept things live sit below them.

| Role | Works on | What it stores and grows |
|---|---|---|
| Data analyst | a dataset | metric definitions, column dictionary, join paths, verified examples, saved queries |
| UI tester | a web application | application map (screens, states, elements with several locators), flows, kept tests |
| Process analyst | a process in documents and code | claims with quotes, rules, process graphs, differences, coverage |

When a job needs more than one role, a plan card shows the steps before anything runs (pages 64–68, 71).

The tool names shown inside some pages (for example `browser.open`, `query.search`) come from an earlier
version of the plan. The current tool lists are in `PLAN-MASTER.md` sections 6 to 9.

## Polished direction (`polish/`)

Eight pages that redo the key screens with more care, two per bot plus the shared screens. They use the same
tokens and app shell (`../mockups.css`) plus one stylesheet each. Where a polished page exists, port it instead
of the first version.

| Page | Shows | New components (class prefix) |
|---|---|---|
| `home.html`, `home-2.html` | entry; Ask bar with a loaded workflow and a change plan | shared, `ph-`: entry card, bot presence, Ask unit, outcome card, step chain, tool-call trace, outcome chips |
| `analyst.html`, `analyst-2.html` | an answer; a tracked issue open | Data analyst, `pa-`: result table, trend with limit line, weekly chart, saved-query card, version timeline, "built on" pin |
| `tester.html`, `tester-2.html` | live run; site map | UI tester, `pt-`: run header with limits, step timeline, browser frame "as read", learned ledgers, node-link site map, page inspector |
| `process.html`, `process-2.html` | a process; differences and handoff | Process analyst, `pp-`: process strip, step ledger with lanes, sources side by side, differences table; shared handoff card and downstream marker |

The polished pages still show the layout from before the session-first change.

Known loose ends: the four stylesheets define overlapping shared pieces (Ask unit, status chips, buttons) under
different prefixes and need merging into one shared set; some demo numbers were added and differ slightly from
the first version; dark theme was not checked.
