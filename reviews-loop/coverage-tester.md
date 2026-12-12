# UI tester: coverage of the established tools

Read-only review. Nothing was run, built or installed. Everything here comes from reading
`DESIGN.md`, `PLAYBOOKS.md`, `FOUNDATION.md`, `ui-tester-tools.md` and `established-tools-overview.md`.

How to read the columns:

- **Ours**: Yes (with the section or tool), Partly, or No. "Yes" means `DESIGN.md` or `PLAYBOOKS.md` says it.
  Something that only `FOUNDATION.md` says counts as Partly, because `DESIGN.md` is what gets built.
- **Verdict**: Done (nothing to add), Add now, Later (deferred already, or sensible to defer), Skip (does not fit).
- "Add now" was kept strict: a good human tester does it day to day, or it makes the bot markedly more
  reliable or more like a person. Each one points to a change in section 4 (C1 to C10, P1 to P6).

Short names: PW = Playwright, PW MCP = Playwright's MCP tools, BU = browser-use, SH = Stagehand.

## 1. Counts

| | Count |
|---|---|
| Rows | 100 |
| Ours: Yes | 47 |
| Ours: Partly | 32 |
| Ours: No | 21 |
| Verdict: Done | 47 |
| Verdict: Add now | 19 |
| Verdict: Later | 21 |
| Verdict: Skip | 13 |

The 19 "Add now" rows collapse into 10 small design changes and 6 playbook lines. No new tool is added.

## 2. Feature inventory

### A. Seeing the page

| # | Capability | Who has it | Ours | Verdict |
|---|---|---|---|---|
| 1 | Page as a text outline, each element with a handle | PW MCP, SH, BU 0.x | Yes: `observe` | Done |
| 2 | Narrow the view: one part, a depth, lines matching a text | PW MCP (`browser_snapshot`, `browser_find`), BU 0.x | Yes: `observe` | Done |
| 3 | Large output kept out of the model's context (file plus link, caps) | PW MCP, BU 1.0, SH v3 | Yes: results by handle, section 3 | Done |
| 4 | Old page views trimmed from history | SH v3, BU | Yes: the package holds only the last result in full, section 3 | Done |
| 5 | Mark what is new since the last look | BU 0.x (`*[index]`) | Yes: `act` returns what changed | Done |
| 6 | Page header on every result: address, title, HTTP status, console error count | PW MCP (`### Page`) | Partly: console errors and failed requests are recorded per step; address, title and status are not stated | Add now (C1). This is how a person knows where they are |
| 7 | Verdict on where it landed: fine, sign-in page, error page | Earlier plan (`session.start` landing); overview 2.2 | No | Add now (C1). The core of "knows the site is broken without being told" |
| 8 | Element states in the outline: disabled, ticked, required, invalid, focused | PW snapshot | Yes: comes with the outline (Appendix A shows `required`) | Done |
| 9 | Screenshot shown to the model | PW MCP, SH, Midscene, BU | Yes: `look` | Done |
| 10 | Find by picture for canvas or unlabelled elements, then replay without a model | Midscene; PW mouse by coordinates; SH hybrid | Partly: `look`, and coordinates through `script.run` | Later. Only if an application has canvas screens |
| 11 | Pull data from a page into a fixed shape | SH `extract`, BU `extract`, Momentic `extract` | Partly: `observe` matching lines; a script can read a table | Skip. `verify` and scripts cover what a tester needs |
| 12 | Shadow DOM | PW, SH, BU | Yes: the engine walks it (not said in the design) | Done |
| 13 | Frames inside the page | PW, SH | Yes: `observe` | Done |
| 14 | Console messages | PW MCP | Yes: `inspect`, and recorded on every step | Done |
| 15 | Network request list, one request in detail | PW MCP, Momentic | Yes: `inspect` | Done |
| 16 | Read cookies and stored values | PW MCP, Momentic | Yes: `inspect` | Done |
| 17 | Set or clear cookies and stored values | PW MCP, Momentic | Partly: `script.run` | Skip. Rare; the script route is enough |

### B. Acting on the page

| # | Capability | Who has it | Ours | Verdict |
|---|---|---|---|---|
| 18 | Open an address, back, reload | All | Yes: `act` | Done |
| 19 | Forward | PW, Skyvern, Momentic | No | Add now (C3). One word; the playbook already says "think about going back" |
| 20 | Click, double-click, right-click, hover | All | Yes: `act` | Done |
| 21 | Fill, type, tick, select; several fields in one call | PW MCP (`browser_fill_form`), all | Yes: `act` | Done |
| 22 | Press a key | All | Yes: `act` | Done |
| 23 | Type slowly, key down and up, copy and paste | PW, Momentic | Partly: `script.run` | Skip. Rare |
| 24 | Scroll | BU, SH, Skyvern, Momentic, PW wheel | No | Add now (C3). One word; lists that load more as you scroll need it |
| 25 | Drag and drop | PW MCP, Momentic, SH | Yes: `act` | Done |
| 26 | Upload a file | All | Yes: `act` | Done |
| 27 | Download a file: notice it, check it | PW MCP (Events), Skyvern, Datadog (name, size, hash) | No | Add now (C3, C4). Checking an export or a statement PDF is daily work in a bank |
| 28 | Answer a pop-up dialog (alert, confirm, prompt) | PW MCP, Momentic | Yes: `act` | Done |
| 29 | Open dialog or file chooser blocks everything else until answered | PW MCP (modal state) | Partly: `FOUNDATION.md` says copy; `DESIGN.md` is silent | Add now (C1). Otherwise every later step fails for no visible reason |
| 30 | Tabs: open, switch, close | PW MCP, BU, Momentic | Yes: `act` | Done |
| 31 | Two signed-in sessions side by side | PW MCP (`isolatedContext`) | Partly: `act` switch role | Later. Switching role is enough for maker and checker |
| 32 | Custom drop-down in two steps | SH (`twoStep`) | Yes: the bot clicks, observes, clicks | Done |
| 33 | Wait for a text, for a text to go, or a time | PW MCP, all | Yes: `act` wait | Done |
| 34 | One rule for "the page has settled" after each action | PW MCP (`waitForCompletion`) | Yes: code waits on every step (rule in `FOUNDATION.md`) | Done |
| 35 | Say how the wait ended: settled or timed out | Research build list (`settled`); `FOUNDATION.md` (`settled_by`) | Partly: `FOUNDATION.md` only | Add now (C1). This is the spinner that never ends |
| 36 | Element must be visible, steady, enabled before a click; one match only | Playwright | Yes: the engine | Done |
| 37 | Refuse a handle from an older page view | PW; `FOUNDATION.md` | Yes: `FOUNDATION.md` A1 | Done |
| 38 | Run code or JavaScript in the page | PW MCP, Momentic, BU 1.0 | Yes: `script.run` | Done |
| 39 | Fake a server response; go offline | PW MCP, Momentic, testRigor | Yes: `script.run` | Done |
| 40 | Window size, colour scheme | PW MCP | Yes: `script.run` (mobile sizes deferred) | Done |
| 41 | Save the page as a PDF | PW MCP, BU | Yes: `script.run` | Done |
| 42 | Solve a captcha | Skyvern | No | Skip. Not for internal test systems |
| 43 | Call an API inside a test | Momentic, Datadog, testRigor, BU 1.0 | Partly: possible in a script, not named | Later. Belongs with test-data set-up, which is deferred |

### C. Finding elements again, and healing

| # | Capability | Who has it | Ours | Verdict |
|---|---|---|---|---|
| 44 | Choose the best locator by score (test id, role and name, label, text, CSS last) | Playwright | Yes: Appendix C, `browser_generate_locator` used by code | Done |
| 45 | Write the test from the steps that actually ran, with the locators that worked | PW generator (journal, "do not improvise") | Partly: code writes a path per run; `script.write` is not tied to it | Add now (C5). Cheap, and it removes most invented locators |
| 46 | Several stored locators per element, tried in order | Datadog, mabl, BU 0.x, `FOUNDATION.md` | No (section 11: "tests break after small page changes") | Later. Already deferred with a trigger |
| 47 | Accept a fallback only if it matches one element; pin attributes that must match | mabl, Datadog | No | Later, with 46 |
| 48 | Update the stored element only after a run passes | Datadog, mabl, Momentic | No | Later, with 46 |
| 49 | On a miss, ask the model once and carry on | SH, Skyvern (`ai='fallback'`), Momentic, Reflect | Partly: the script fails, the bot looks and proposes a repair | Later, with 46 |
| 50 | Permanent repair offered as a change to review | Momentic (pull request), PW healer, Octomind | Yes: 6.2, repair shown for approval | Done |
| 51 | Temporary recovery steps (close a banner, a pop-up) | Momentic (at most 3) | Partly: the bot does it by hand when exploring; scripts do not | Later. Add if banners break scripts in practice |
| 52 | Re-run one failing test and stop at the error with the page still open | PW healer (`test_debug`) | No | Add now (C2). The design says "the bot looks at the page" but a finished script leaves no page |
| 53 | Mark a test that cannot be fixed as known-broken, with a note | PW healer (`test.fixme`) | Partly: "flagged for retiring" | Later |
| 54 | Heal store per branch and environment, with expiry | Momentic | No | Skip. No heal store yet |
| 55 | Match by meaning ("Confirm" became "Approve") | mabl | No | Later, with 46 |

### D. Caching and replay

| # | Capability | Who has it | Ours | Verdict |
|---|---|---|---|---|
| 56 | Kept test runs again with no model | PW, SH cache, Midscene, Skyvern | Yes: `script.run`, `replay` | Done |
| 57 | Cache of actions keyed by instruction and page | SH, Midscene, Momentic | No | Skip. A kept script is our cache |
| 58 | A run turned into code, branch by branch, with a model fallback | Skyvern | Partly: `script.write` | Skip. Different product shape; AGPL |
| 59 | Replay mode that never changes the store (for pipelines) | Midscene (`read-only`) | Partly: implied | Skip until pipelines exist |

### E. Checks

| # | Capability | Who has it | Ours | Verdict |
|---|---|---|---|---|
| 60 | Visible, text, value, list or count | PW MCP `browser_verify_*`, all | Yes: `verify` | Done |
| 61 | Not there, enabled or disabled, ticked, attribute, address | Momentic `checkElement*`, Datadog, testRigor | Partly: only through a script | Add now (C4). "The button is greyed out for a maker" is an everyday check |
| 62 | Style or colour | Momentic, testRigor | Partly: script, or `look` | Skip |
| 63 | Outline template with patterns for the changing parts | Playwright (`toMatchAriaSnapshot`) | Partly: `replay` compares recorded outcomes; `verify` has no template kind | Later. Scripts can use it today |
| 64 | A failed check does not stop the rest (soft check) | Momentic `soft…`, Playwright | Partly: not stated for case tables | Add now (C2). One result per case |
| 65 | Model-judged check on a page or a picture | Momentic `assert`, `assertVisually`; testRigor `using ai` | Yes: `look` and "feels wrong", kept apart from pass and fail | Done |
| 66 | General "check the page for errors" | testRigor | Yes: console errors and failed requests on every step; "feels wrong" | Done |
| 67 | Check what was sent to the server, or how many requests | Datadog, Momentic | Yes: `inspect` | Done |
| 68 | Expected result written down per step before acting | PW planner (`expect[]`) | Yes: 6.2 "Expected results", with the source of each | Done |

### F. How it looks

| # | Capability | Who has it | Ours | Verdict |
|---|---|---|---|---|
| 69 | Compare a screenshot with a stored one; say what changed | PW, Momentic `visualDiff`, testRigor, Reflect | Yes: `look`, changed regions flagged by code | Done |
| 70 | Masks, tolerance, fixed browser and window size for the comparison | PW, Applitools, testRigor (allowance %) | No | Later. The model judges the flagged regions, so a tolerance matters less at first |

### G. Planning and writing tests

| # | Capability | Who has it | Ours | Verdict |
|---|---|---|---|---|
| 71 | Test plan document: suites, tests, steps, expected results | PW planner | Partly: `plan` for the run; the case table inside the script | Later. Section 11 (suites) |
| 72 | Explore the application, then write tests from it | PW generator, Octomind, QA Wolf | Yes: 6.2, explore by hand then `script.write` | Done |
| 73 | Record a person's clicks as a test | PW recorder, Datadog, Reflect | No | Skip. The design says so (Appendix C) |
| 74 | Tests in plain English or YAML | testRigor, Momentic, Midscene | No | Skip. A kept test is a readable Playwright script |
| 75 | Crawl the whole application | PW coverage prompt | Yes: crawl script (section 3), "getting to know" playbook | Done |

### H. Organising tests

| # | Capability | Who has it | Ours | Verdict |
|---|---|---|---|---|
| 76 | Suites, tags, run order, dependency rules | QA Wolf `rules.yaml`, Checkly, Playwright | No | Later. Section 11 |
| 77 | Shared steps with parameters | Momentic modules, testRigor rules, Datadog subtests | Yes: 6.2 shared helpers | Done |
| 78 | Same test over a table of values | Playwright, all | Yes: table of cases | Done |
| 79 | Generated values (pattern, date, unique id), saved and reused | Datadog, testRigor | Partly: playbook "recognisable name"; code can generate | Later. Test data is deferred |
| 80 | Values passed from one test to the next | QA Wolf | No | Skip |
| 81 | Set-up before and clean-up after | Momentic `before`/`after`, Playwright | Partly: two playbook lines | Later. Deferred |
| 82 | If and loop inside a test | Momentic | Yes: it is code | Done |
| 83 | Stable test identity and versions | Momentic slugs, Skyvern revisions | Yes: `kept` with versions | Done |

### I. Signing in

| # | Capability | Who has it | Ours | Verdict |
|---|---|---|---|---|
| 84 | Saved signed-in state per role, with a lifetime | PW `storageState`, Momentic `autoAuth` | Yes: 6.2 "Signing in", `signin` table | Done |
| 85 | Saved state includes IndexedDB | PW, Momentic | Partly: not stated | Add now (C7). Three words; some single sign-on libraries keep the token there |
| 86 | Check the sign-in still works before the run; notice when it stops | Momentic (TTL), PW seed test | Partly: "when one expires" is handled, but not how it is noticed | Add now (C1, C7) |
| 87 | One-time codes from an authenticator (TOTP) | Datadog, Momentic, testRigor | No: a person signs in | Later |
| 88 | Email or SMS inbox for codes and links | Momentic, QA Wolf, Datadog, testRigor, Reflect | No | Later. Needed only when a flow under test sends mail |
| 89 | Client certificate, NTLM, basic auth, proxy, extra headers | Datadog | No | Later, but ask early: bank-internal applications often sign in this way, and a saved state file does not carry it |
| 90 | Model sees secret names only; values removed from all output | PW MCP, BU 1.0, SH | Partly: `FOUNDATION.md` only | Later. Safety rules are parked; the bot holds no passwords today |
| 91 | Browser limited to allowed addresses | PW MCP | Yes: 6.2 hard rule (parked) | Done |

### J. Flaky results, triage, staying on course

| # | Capability | Who has it | Ours | Verdict |
|---|---|---|---|---|
| 92 | Run a failure again from a clean start before believing it | Playwright, Checkly, Datadog | Yes: `finding.draft`, "reproduced n of m" | Done |
| 93 | Passed, flaky, failed as labels; flaky list; quarantine | Playwright, Momentic | Partly: `oddity`, `seen_once` | Later |
| 94 | Tiered retries; retry from another region | QA Wolf, Checkly | No | Skip |
| 95 | Sort each failure by cause: product, test, flaky, environment, data | Momentic, mabl, QA Wolf, Checkly | Partly: application or script only | Add now (C6, P2) |
| 96 | Compare the failed run with the last run that passed | QA Wolf | Partly: `replay` returns differences from recorded outcomes; scripts do not | Add now (C2) |
| 97 | Read the trace for triage without a viewer | Playwright trace reader | Partly: `FOUNDATION.md` only | Add now (C2). It is where the failure details come from |
| 98 | Stop triaging one by one when most of the run failed | Momentic (20 failures and half the run) | Partly: playbook "many failures at once, suspect the script" | Add now (P3). Widen the line to environment and sign-in |
| 99 | Know which build is under test; tie results to it | mabl (deployment events), Checkly | Partly: `test_result.build` and the map hold a build; nothing says where it comes from or checks it | Add now (C8) |
| 100 | Loop guards: same action repeated, failures in a row, forced final answer | BU 0.x, SH v3; `FOUNDATION.md` Part C | Partly: "about three tries, then park", wrap-up at 80%, hand-over | Add now (C9). Code tells the bot it is repeating |

### K. Reporting, evidence, running elsewhere (short, mostly deferred)

These are listed in short form and are not in the counts. Most are deferred already.

| Capability | Who has it | Ours | Verdict |
|---|---|---|---|
| Finding with expected, actual, steps, evidence | QA Wolf | Yes: `finding.draft`, playbook | Done |
| Trace for every run; screenshot per step; video | PW, Checkly, Datadog | Yes: Appendix C, 6.2 | Done |
| JUnit or Allure output; pass rate over time | Momentic, mabl, QA Wolf | Partly: `test_result`; a Playwright script can emit JUnit | Later |
| Tickets, chat notices | QA Wolf | No | Later. Deferred |
| Run on deploy or pull request; schedules; locations; alert rules; maintenance windows | Checkly, Datadog, QA Wolf, Momentic | No | Later. Deferred |
| Sharding, browser pool, leased data for parallel runs | Momentic, QA Wolf, Datadog | No | Skip for now |
| Accessibility scan | QA Wolf (axe-core) | No | Later. Deferred |
| A stored map of the application, read in parts | None of the tools read has one | Yes: the map | Done. We are ahead here |
| Knowledge that is proposed by the bot and approved by a person | Devin | Yes: section 5 | Done |
| Pause for a person and resume | QA Wolf ("asks a question"), Temporal, LangGraph | Yes: section 3 | Done |

## 3. Introspection check

What a person at the keyboard notices without being told, and whether the design makes the bot notice.

| # | What a person notices | Covered? | Where, or what is missing | Text to add |
|---|---|---|---|---|
| 1 | The site is down, or the page is an error page | No | "Feels wrong" mentions links that lead to an error page, but no step says "this is an error page" | C1 (health line), P1 |
| 2 | A sign-in page where it should not be; it has been logged out | Partly | 6.2 "Signing in" says what to do when a session expires, not how the bot finds out | C1, C7 |
| 3 | A spinner never ends | No | Code "waits for the page to settle" but never says the wait ran out | C1 (`still loading`) |
| 4 | The page is blank | Partly | Only if the bot happens to call `look` | C1 (`blank`) |
| 5 | A click did nothing | Partly | `act` "returns what changed"; an empty change is not called out | C1 (`nothing changed`), P6 |
| 6 | A dialog is in the way | Partly | `act` can answer one; nothing tells the bot one is open | C1 (`dialog open`) |
| 7 | Wrong environment or wrong build | No | The build is stored but never read or compared | C8 |
| 8 | It was thrown out of the application (another address) | No | | C1 (`left the application`) |
| 9 | The same action that worked before now fails | Partly | `replay` shows differences; a failing script does not | C2 (first step that differs from the last passing run) |
| 10 | Its own script is wrong, not the application | Yes | 6.2 "decides whether the application or the script is wrong"; playbook last line | Widen to five causes: C6, P2 |
| 11 | Test data it relied on is missing | No | Set-up is deferred, but noticing is not written anywhere | C6, P4 |
| 12 | It is going in circles | Partly | Section 4 "after about three failed attempts"; left to the model to count | C9 |
| 13 | The map it is using is out of date | Yes | 6.2 step result says what changed against the map; section 5 notes are re-checked; routes show "last passed" | C8 adds the build difference in one line |
| 14 | It does not know the expected result | Yes | 6.2 "Expected results": a guess is "not confirmed"; section 4 ask rules | None |
| 15 | It needs a credential or a role | Partly | Asked only when a session expires mid-run. A role never signed in, or a role that is not allowed on a screen, is not covered | C1 (`not allowed`), C7 (roles listed up front) |
| 16 | It needs a decision from the person | Yes | Section 3 question replies; section 4 assume or ask | None |
| 17 | A page is slow | Yes | 6.2 "Feels wrong": response times against the usual | None |
| 18 | A file was downloaded, a new tab opened | No | | C3 |

## 4. "Add now": exact text

### DESIGN.md

**C1. Section 6.2, after the paragraph "What code does on every page step". Add:**

> **The health line.** Every step result starts with one line worked out by code, so the bot sees what
> a person at the keyboard sees without asking: the address, the title, the HTTP status of the page,
> and a verdict. The verdict is `ok`, `sign-in page`, `error page`, `not allowed`, `blank`,
> `still loading` (the page did not settle in the time allowed), `dialog open` (nothing else works
> until it is answered) or `left the application`. After an action it adds `nothing changed` when the
> page, the address and the requests are all the same as before. A verdict the step did not expect is
> not a test fail: the bot stops that item and finds the cause first. Starting rules: a sign-in page
> is the screen recorded when the person signed in, or a page with a password field; an error page is
> a 4xx or 5xx status on the page itself, or the application's known error screen; blank is an outline
> of fewer than five lines.

**C2. Section 6.2 tool table, replace the `script.write`, `script.run` row with:**

> | `script.write`, `script.run` | Write a test as a real browser script (Playwright), and run it. A script runs with no model calls, the same way every time, through the same guard and go-ahead as any other step. It returns one result per case; a failing case does not stop the others. For each failure, code reads the trace and returns the step that failed, the error, the health line, the outline, the screenshot, console errors and failed requests at that moment, and the first step where this run differs from the last run that passed. `script.run` can run one case again and stop at the failure with the page still open, so the bot can use `observe` and `inspect` on it |

**C3. Section 6.2 tool table, replace the `act` row with:**

> | `act` | Open a screen or address, go back, go forward, reload; click, double-click, right-click, hover; scroll; fill, type, tick or untick, select, upload a file, drag and drop; press a key; answer a pop-up dialog (accept, dismiss, type into it); open, switch or close a tab; switch role; wait for something. Returns the health line, what changed, any new tab or downloaded file, and the Playwright line that ran |

**C4. Section 6.2 tool table, replace the `verify` row with:**

> | `verify` | Check a condition on the page: visible or not there, text, value, enabled or disabled, ticked, attribute, address, count, sorted, total, downloaded file (name, type, not empty) |

**C5. Section 6.2, "Playing to its strength: the tester writes code", add a bullet:**

> - A script is written from the steps that actually ran while exploring (each `act` result carries
>   the Playwright line that ran), not from memory. So its locators are ones that already worked.

**C6. Section 6.2, same list, replace the bullet "When a script fails, the bot looks at the page…" with:**

> - When a step or a script fails, the bot works out which of five causes it is before it reports,
>   and says which: the application (a defect, once reproduced), its own script or action (wrong
>   element, wrong wait, wrong expected value), the environment (down, slow, another build), the
>   sign-in (logged out, role not allowed), or the test data (the record it relied on is gone or has
>   changed). Only the first is a `fail`. The others are `blocked`, with the cause. A script it
>   repairs is shown as a change for approval, not changed silently.

And in section 7, `test_result`: add a column `cause  -- application | script | environment | sign_in | test_data` after `result`.

**C7. Section 6.2, replace the "Signing in" paragraph with:**

> **Signing in.** A person signs in once per role in a browser the tool opens; code saves the
> signed-in state (cookies, local storage and IndexedDB), and keeps each role's session alive during a
> run where the application allows. Before a run, code opens the start page with each saved state. The
> package lists the roles and whether each sign-in still works, so the bot asks for a missing role at
> the start, not halfway. If a step lands on the sign-in page mid-run, code restores the saved state
> once and tells the bot, which goes back to where it was. If that fails, the bot parks the items that
> need that role, carries on, and asks.

**C8. Section 6.2, after "Signing in". Add:**

> **Which environment, which build.** At the start of a run code records the address of the
> environment and the build it is running. A setting per application says where the build shows: a
> text on the page, a version address or a response header. Both go into the first step result, every
> `test_result` and the details panel. If the build differs from the one the map or the last passing
> run was seen on, the result says so in one line. If the build cannot be read it says "build
> unknown"; it is never left out.

**C9. Section 4, "Doing the whole job" table, row "Gets unstuck". Add at the end of the right-hand cell:**

> Code helps it notice: when the same call with the same arguments has given the same result three
> times, or the run is back on the same screen in the same state for the third time with no plan item
> ticked in between, the next package says so in one line. Starting values.

**C10. Appendix C, add a row:**

> | Downloads (reported under `### Events`) | Named in the `act` result; `verify` checks the file |

### PLAYBOOKS.md, "UI tester"

**P1. Add after "If a map is attached…":**

> - Read the health line on every step. If the page is a sign-in page, an error page, blank, still
>   loading or outside the application and you did not expect that, stop that item and find out why.
>   It is not a test fail.

**P2. Last bullet, replace "If a script fails, work out whether the application or the script is wrong, and say which." with:**

> When something fails, decide which it is before you report: the application, your script, the
> environment, the sign-in, or the test data. Only the first is a defect. Say which.

**P3. Replace "If a script reports many failures at once, suspect the script before the application." with:**

> - If many checks fail at once, suspect the script, the environment or the sign-in before the
>   application. Run one case by hand to see.

**P4. Add:**

> - Before a test that relies on a record (a payment waiting for approval, a user with a limit),
>   check the record is there and in the state you need. If it is not, say so and report the item as
>   blocked.

**P5. Add:**

> - In a script, wait for the thing you expect (a text, a row, a status), never for a fixed time. Use
>   the locators from the steps you recorded.

**P6. Add:**

> - If a click did nothing, do not just click again. Look for the reason: disabled, covered, a dialog
>   open, a request that failed.

## 5. Things in the research that stood out

1. **`FOUNDATION.md` and `DESIGN.md` disagree on the tester.** `FOUNDATION.md` (A1 to A6) says to build
   stored locators per element, a re-find ladder, heal events and proposals now, and that "steps are the
   source of truth; code is generated from them". `DESIGN.md` defers healing to section 11 and has the
   model write the script. `FOUNDATION.md` also names tables `DESIGN.md` does not have (`element_locator`,
   `heal_event`, `path_step`, `auth_state`, `proposals`) and says the outline is "the only thing the model
   sees of a page", while `DESIGN.md` has `look`. One of the two should be brought into line before building.
2. **The research checklist was scored against an older plan** (`HANDOFF.md`), not this design. Several
   rows it marks "missing" are now covered (dialogs, console and network, form fill, run code, network
   faking). Several it marks "have" are now deferred (stored locators, healing, set-up recipes, TOTP).
3. **Playwright MCP no longer returns the page after an action.** At the version read, the outline after a
   click goes to a file and the reply only links to it. So "`act` returns what changed" is ours to build
   (compare two outlines); it does not come free. The notes say this was read, not observed.
4. **browser-use 1.0 threw away its element indexing and replay and went code-first**: the model writes
   Python against the browser. That backs the code-first choice here. It also means the re-find ladder
   exists only in the old 0.x line.
5. **No tool read has a real map of the application.** The map is the one place this design is ahead.
6. **Every tool that heals does it quietly, and updates its stored element only after a pass.** Playwright's
   healer is told "Do not ask user questions". Our "repair shown for approval" is stricter than all of them.
7. **Nobody ships the health check as a feature.** Playwright MCP gives the raw facts (address, title,
   status, console count, modal state) on every reply; the older plan had a "landing" verdict; the current
   design lost it. This is the largest gap against the owner's "it should know without being told".
8. **Sign-in may be the first real blocker.** Datadog lists client certificates, NTLM and proxy sign-in. A
   saved state file holds cookies, local storage and IndexedDB only. If the bank's test applications use
   Windows sign-in or certificates, "a person signs in once" will not carry over as designed. My own note,
   not from the research and not checked: Playwright's saved state does not include session storage, which
   some single sign-on libraries use by default.
9. **Weak sources.** The mabl, Reflect and Octomind entries are from search snippets only. QA Wolf and
   testRigor were read in part. Nothing in the research was run.

## 6. Limits of this review

- Nothing was run. No tool was installed. No file other than this one was written.
- Coverage was judged from the text of `DESIGN.md` and `PLAYBOOKS.md`. Where Playwright gives something
  for free (shadow DOM, element states, strict locators) it is marked Yes even though the design does not
  say it.
- The counts are of the 100 numbered rows. Section K lists reporting, scheduling and memory items in
  short form and is not counted.
