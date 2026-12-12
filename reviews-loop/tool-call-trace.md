# Tool-call walk-through: do the calls hang together, does attach / not-attach work?

Read-only review of `lean/DESIGN.md` and `lean/PLAYBOOKS.md`. Nothing was run; nothing is built. The sequences are traced by hand against the design.

**Short answer.** The loop and tool set are sound and the attach rule is clear in intent. Six things are not written down yet (G1 to G6); each is a sentence or a column. The weakest case is (c).

## 1. The six cases

Format: tool(key arguments) -> what comes back. Gaps [G1] to [G6] are listed in section 2.

### a. Tester, application context attached: "check the new limit field works, limit is 5,000 for a maker"

1. Package holds one line: "Payments app: 42 screens, 9 kept tests, 6 notes".
2. `search("limit field")` -> a list of matches, including the screen [G1: what a match line and a handle look like; G2: stated search does not cover screens].
3. `read(screen handle)` -> outline, elements, how to get there. Model sees the field and a Save button.
4. `plan(...)`, size "piece of work".
5. Reply of kind question: go-ahead request with fields (screen, Save, limit 8). Person clicks; code writes `go_ahead`.
6. `act(switch role: maker)`, `act(open: screen handle)` -> what changed. `observe` -> live outline with element handles.
7. Per value: `act(fill, 4999)`, `act(click Save)`, `act(reload)`, `verify(value = 4999, expected from: person)`. Same for 5000, 5001, blank, letters.
8. 5,001 saves. `finding.draft(...)` -> code reproduces from a clean start [return value "reproduced 3 of 3" is not described and not on the list of allowed figure sources; small].
9. Review step, final reply.

**Verdict: works.** Only G1 and G2 touch it.

### b. Tester, new notebook, nothing attached, application nobody has explored

1. Package has no context line. Model must open the application: `act(open: address)` [G3: where the address comes from; the allowed list is configuration and the design does not say the model sees it].
2. `observe` -> outline. Model finds its way: `act(click menu)`, `observe`, repeated until the limit field is found. Code builds the map on each step.
3. Then as case (a), steps 4 to 9; offers screen notes at the end.

**Verdict: works**, given G3. The new map "starts a new context", but it is not said that this notebook is then attached to it [G4]; screens and kept items carry a subject, not a notebook, so "what this notebook produced itself" cannot otherwise be worked out.

### c. Tester, attached: "re-run last week's limits test and tell me what changed"

1. `search("limits test")` -> must find last week's test. If a person kept it, it is a `kept` row with a title: found. If nobody kept it, it is only a `path` row, which has no title and is not searched [G2, G5]. Past runs are not part of a subject's context, so the request text does not help unless last week's notebook is attached.
2. `read(kept test handle)` -> steps and last results [not stated that `read` shows earlier `test_result` rows].
3. Go-ahead question (last week's has expired and belonged to another notebook). Fine.
4. `replay(path handle)` -> "only the differences" [G5: differences against what, and how a kept test points to its path. `path.outcomes` is the obvious baseline but it is not said. `kept.run` is described only for queries.]
5. `observe` / `verify` on any difference; final reply.

**Verdict: possible but the least specified.** Two sentences fix it.

### d. Analyst, source context attached: "how many payments failed yesterday?", then "include returns"

1. `search("failed payments")` -> table notes and a kept query [G2: table notes are not in the stated search].
2. `read(kept query handle)` -> the SQL and its parameters.
3. `kept.run(handle, date = yesterday)` or `sql.run(sql, name "failed_by_day")` -> summary, handle, checks [the `name` argument is implied by "a result handle is its name" but not listed; "yesterday" needs today's date in the package; both small].
4. `compare(yesterday vs earlier days, split by batch)` -> difference and largest contributors.
5. Final reply with `{failed_by_day.count[1]}`.
6. Follow-up starts a new run. Package shows the earlier run: request, reply, result names. `read("failed_by_day")` -> the query. `sql.run(changed query)`.
7. `remember(kind told, scope team, quote, about "failed")`. Code adds "Noted".

**Verdict: works.** The best-specified case; the follow-up mechanism is right.

### e. Analyst, new notebook, nothing attached, source with no notes

1. Model needs table names. No tool lists them and the package is not said to hold them [G3].
2. `profile(table)` -> counts, empties, distinct values, ranges. `sql.run(select a few rows)`. `profile(status column)` -> the values.
3. `sql.run(count for yesterday)`; `compare` against earlier days.
4. Final reply, stating what it assumed "failed" means. Offers notes.
5. Person approves the notes. Nothing writes them: no tool fills `dict_table.one_row_is` or `dict_column.meaning` [G6].

**Verdict: works for the answer; the learning is not saved** until G6 is fixed, and this is how a context gets built for the next notebook.

### f. Analyst, an earlier notebook attached: "have we seen an issue like this before?"

1. Package line: "Notebook 'Batch failures March': 6 runs, 9 results".
2. `search(key terms from the pasted error)` -> matching past runs [G2: `run` has no stored final reply and runs are not in the stated search].
3. `read(run handle)` -> request, reply, steps, queries. Possibly `read(result name)` [G1: a result name from another notebook can clash with one in this notebook].
4. Final reply: yes or no, which run, what it found then.

**Verdict: works once runs are searchable.** Not attached: it says so and offers, provided the "a context exists" line reaches it [G4].

## 2. The gaps

| # | Gap | Cases |
|---|---|---|
| G1 | Handles are defined only for results. What a screen, kept item, run, path, memory or table-note handle looks like, and what a `search` hit contains, is not said | all |
| G2 | Search is stated as full-text over `kept` and `memory` only. The examples need it over screens, table notes, paths and past runs. `run` stores no final reply; `path` has no title | a, c, d, f |
| G3 | With nothing attached the model does not know the table names or the application's address. These are the source itself, not context, but nothing says the model is shown them | b, e |
| G4 | Two attach details: how the model learns "a context exists but is not attached", and whether a notebook that starts a context is attached to it | b, f |
| G5 | Re-running a test: how a kept test links to a path, what `replay` compares against, how an unkept test is found | c |
| G6 | Nothing writes table or screen notes, and nothing says what creates a `kept` row ("nobody has to press keep") | c, e |

## 3. The attach rule

| Question | Finding |
|---|---|
| Visible when attached vs not | Clear, and enforced by code. Good |
| Memories | Mostly clear. Person and team memories follow the person; subject memories need the context. Section 5 also always loads project-scope memories, which 3.1 does not mention. A team memory such as "failed means rejected plus returned" is knowledge about a source that arrives in a New notebook; acceptable, but intended? |
| Where new learning is written | Clear when attached. Not attached: "starts a new context", but not what happens if one already exists and the person declined it [G4] |
| Second notebook attaching what the first built | Yes: rows carry a subject and `notebook_context` points to it. For the analyst it is empty until G6 is fixed |
| Settings vs context | Fine. Safe columns, the reads list, sign-in state and go-aheads always apply. `dict_column` holds both `safe` (setting) and `meaning` (context); show only the first when not attached |
| Leftover "arrives automatically" | Two places: section 5 Kept work ("past runs the person may see") and section 6.2 ("when a screen differs from the map"). See fix 8. The playbook is fine |

## 4. Fixes (eight)

1. **Handles and search hits (section 7, replace "A result handle is its `named_result` name.").** "`search` returns up to ten hits, each one line: kind, handle, title, and which context it came from. A handle is `kind:id` (`screen:12`, `kept:7`, `run:31`, `path:4`, `table:payments`). A result's handle is the name the bot gave it in `sql.run`; a result from an attached notebook is prefixed with that notebook's id. `read` takes any handle."

2. **Search coverage (section 7, replace the first sentence of the search paragraph).** "Search is Postgres full-text over kept work, memory, table and column notes, screens (name, outline, element names), path titles, and the request and final reply of runs." Schema: add `reply` to `run` and `title` to `path`.

3. **What is not context (section 3.1, add a bullet).** "**Not context.** The names of the allowed tables with their columns and types, the allowed applications with their start address, and today's date are in the package for every notebook. Notes about what they mean are context."

4. **Context exists, context created (section 3.1, add to "Attach later" and "Where new learning goes").** "Code adds one line to the package: 'A context for X exists, last updated D, not attached.'" and "A notebook that starts a context is attached to it from then on. If one already exists and the person does not attach it, the new one is kept separately under its own name."

5. **Writing notes (6.1 and 6.2, `remember` row).** "With scope subject and `about` a table, column or screen, this writes the table or screen note. Proposed notes are stored inactive until the person approves them."

6. **What creates kept work (section 5, Kept work, replace "Nobody has to press keep.").** "Code saves the query behind every final answer, and the path and checks of every tester run, as a draft titled from the request. A person saying 'keep' marks it kept. Drafts are searchable."

7. **Re-running a test (6.2, `replay` row).** "Takes a path or a kept test (a kept test names its path). Differences are against the outcomes recorded with the path. `read` on a kept test shows its last results. A replay that presses dangerous controls needs a go-ahead like any run. `finding.draft` returns 'reproduced n of m', which may be quoted as a figure."

8. **Three wording fixes so nothing arrives unattached.** Section 5, Kept work: replace "past runs the person may see" with "past runs in the attached contexts". Section 6.2: replace "When a screen differs from the map" with "When a map is attached and a screen differs from it". Section 3.1, "What follows the person": add "and project-wide memories" after "their team".
