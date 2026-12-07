# UI tester: what the established tools actually do (source-level read)

Date of read: 2026-12-07. Method: `git clone --depth 1` of each repository, plus one npm tarball and one PyPI
wheel for older versions. Nothing was run, installed or imported; everything was only read.

How to read the labels:

- **[S path]** = from source, at the path given (paths are relative to the repository root named in section 1).
- **[D url]** = from public documentation at that URL.
- **[U]** = unverified (said by a search snippet, a third party, or inferred by me).

Path prefixes used below: `PW/` = `playwright/packages/`, `SH4/` = `stagehand/packages/`,
`SH3/` = npm `@browserbasehq/stagehand@3.7.4`, `package/dist/esm/lib/v3/`, `BU1/` = `browser-use/browser_use/`
(1.0.11), `BU0/` = wheel `browser_use-0.13.14`, `browser_use/`, `MS/` = `midscene/packages/`, `SK/` = `skyvern/skyvern/`.

Three things changed since the documentation-only round, and they matter for the plan:

1. **Playwright MCP's tools now live inside `playwright-core`** (`PW/playwright-core/src/tools/backend/`). The
   `@playwright/mcp` repository is a thin wrapper. The snapshot, the reference lookup and the locator
   generator are public Playwright API in 1.66 (`page.ariaSnapshot({mode:'ai'})`, `page.getByRef('e2')`).
2. **Stagehand 4 moved its engine into a browser extension and its cache to a Browserbase server.** The local
   file cache and the `agent()` loop only exist in version 3.
3. **browser-use 1.0 deleted its page indexing, its action registry and its history replay.** The model now
   writes Python against raw browser commands. The design we planned to borrow from only exists in 0.x.

---

## 1. Inventory

| Tool | Licence | Where the code is | Version / commit read | What it is |
|---|---|---|---|---|
| Playwright (core, test runner, test agents, MCP tools) | Apache-2.0 | github.com/microsoft/playwright | 1.66.0-next, commit `2cfa0bc` (2026-12-04) | Browser automation library; also holds the MCP tool implementations and the planner/generator/healer agents |
| Playwright MCP | Apache-2.0 | github.com/microsoft/playwright-mcp | 0.0.86, commit `1c32920` (2026-12-01) | Thin MCP server package; depends on `playwright-core 1.66.0-alpha-2026-11-18` |
| Stagehand v4 | MIT | github.com/browserbase/stagehand | `@browserbasehq/stagehand` 4.5.0, commit `e9c01b3` (2026-12-04) | `act` / `observe` / `extract` over a browser; engine runs in a Chrome extension |
| Stagehand v3 | MIT | npm tarball `@browserbasehq/stagehand@3.7.4` (compiled JS) | 3.7.4 | Last version with a local file cache and the `agent()` tool loop |
| browser-use 1.0 | MIT | github.com/browser-use/browser-use | 1.0.11, commit `30dffbb` (2026-12-05) | Agent that writes Python in a persistent REPL against CDP helpers |
| browser-use 0.x | MIT | PyPI wheel `browser_use-0.13.14` | 0.13.14 | Indexed-element agent with an action registry and replayable history |
| Midscene.js | MIT | github.com/web-infra-dev/midscene | core 1.19.0, commit `e064306` (2026-12-04) | Vision-based locate and plan, with a YAML cache of XPaths |
| Skyvern | AGPL-3.0 | github.com/Skyvern-AI/skyvern | 1.0.58, commit `16ff905` (2026-12-06) | Workflow agent that turns a successful run into cached Python code with an AI fallback |
| Momentic, mabl, QA Wolf, testRigor, Datadog, Checkly, Reflect, Octomind | Commercial | Public docs only | Docs as of 2026-12-07 | See section 3 |

Not read: Magnitude, Shortest, LaVague (time; see section 6).

---

## 2. Open-source tools

### 2.1 Playwright MCP (tools inside playwright-core)

#### (a) Tool list

All from **[S `PW/playwright-core/src/tools/backend/*.ts`]**; one file per group, registered in `tools.ts`.
Every element-taking tool uses one of two shared shapes **[S `backend/snapshot.ts` lines 23-33]**:
`element` (optional string, "Human-readable element description used to obtain permission to interact with
the element") and `target` (string, "Exact target element reference from the page snapshot, or a unique
element selector"). "E" below means those two parameters.

Each tool has a `capability` and a `type` (`input`, `assertion`, `action`, `readOnly`). The MCP server exposes
a tool if its capability starts with `core` or is listed in `config.capabilities`, and it is not `skillOnly`
**[S `backend/tools.ts` `filteredTools`]**.

| Tool | Capability | Parameters | Side effect |
|---|---|---|---|
| `browser_snapshot` | core | `target?`, `filename?`, `depth?`, `boxes?` | None; returns the snapshot inline (or to `filename`) |
| `browser_find` | core | `text?` or `regex?`, `maxResults?`, `filename?` | None; searches the snapshot text |
| `browser_click` | core | E, `doubleClick?`, `button?` (left/right/middle), `modifiers?[]` | Clicks |
| `browser_hover` | core | E | Hovers |
| `browser_drag` | core | `startElement?`, `startTarget`, `endElement?`, `endTarget` | Drag and drop |
| `browser_select_option` | core | E, `values[]` | Selects |
| `browser_fill_form` | core | `fields[]` of {E, `name`, `type` (textbox/checkbox/radio/combobox/slider), `value`} | Fills several fields |
| `browser_type` | core-input | E, `text`, `submit?`, `slowly?` | Fills or types; `submit` presses Enter |
| `browser_press_key` | core-input | `key` | Key press |
| `browser_file_upload` | core | `paths?[]` (omit to cancel) | Answers an open file chooser |
| `browser_drop` | core | E, `paths?[]`, `data?` (MIME type to string) | Drops files or data on an element |
| `browser_handle_dialog` | core | `accept`, `promptText?` | Answers an open alert/confirm/prompt |
| `browser_navigate` | core-navigation | `url` | Navigates |
| `browser_navigate_back` | core-navigation | none | Back |
| `browser_tabs` | core-tabs | `action` (list/new/close/select), `index?`, `url?`, `isolatedContext?` | Tab control; `isolatedContext` names a separate cookie jar |
| `browser_wait_for` | core | `time?` (seconds, at most 30), `text?`, `textGone?` | Waits |
| `browser_evaluate` | core | E optional, `function`, `filename?`, `format?` (json/string/default) | Runs JavaScript in the page |
| `browser_run_code_unsafe` | core | `code?`, `filename?` | Runs arbitrary Playwright code with `page` |
| `browser_take_screenshot` | core | E optional, `type?` (png/jpeg/webp), `filename?`, `fullPage?`, `scale` (css/device) | Writes an image file; image may be returned |
| `browser_console_messages` | core | `level` (error/warning/info/debug, default info), `all?`, `filename?` | None |
| `browser_network_requests` | core | `static` (default false), `filter?` (regex), `all?`, `filename?` | None |
| `browser_network_request` | core | `index` (1-based), `part?`, `filename?` | None; one request in detail |
| `browser_emulate_media` | core | `colorScheme?`, `reducedMotion?`, `forcedColors?`, `contrast?`, `media?` | Emulation |
| `browser_resize` | core | `width`, `height` | Resizes |
| `browser_close` | core | none | Closes |
| `browser_get_config` | config | none | None |
| `browser_network_state_set` | network | `state` (online/offline) | Offline switch |
| `browser_route` / `browser_route_list` / `browser_unroute` | network | `pattern`, `status?`, `body?`, `contentType?`, `headers?[]`, `removeHeaders?` / none / `pattern?` | Mocks network responses |
| `browser_cookie_list` / `_get` / `_set` / `_delete` / `_clear` | storage | `domain?`,`path?` / `name` / `name`,`value`,`domain?`,`path?`,`expires?`,`httpOnly?`,`secure?`,`sameSite?` / `name`,`domain?`,`path?` / none | Cookie access |
| `browser_localstorage_list` / `_get` / `_set` / `_delete` / `_clear`, same for `browser_sessionstorage_*` | storage | `key`, `value` as applicable | Web storage access |
| `browser_storage_state` / `browser_set_storage_state` | storage | `filename?` / `filename` | Saves or restores the storage-state file |
| `browser_verify_element_visible` | testing | `role`, `accessibleName` | None; emits an `assertVisible` code line |
| `browser_verify_text_visible` | testing | `text` | None; emits an assertion |
| `browser_verify_list_visible` | testing | `element`, `target`, `items[]` | None; emits an `assertSnapshot` with a `- list:` template |
| `browser_verify_value` | testing | `type`, `element`, `target`, `value` | None; emits an assertion |
| `browser_generate_locator` | testing | E | None; returns the best locator for a reference |
| `browser_mouse_move_xy` / `_click_xy` / `_drag_xy` / `_down` / `_up` / `_wheel` | vision | coordinates; `button?`, `clickCount?`, `delay?`; `deltaX`,`deltaY` | Coordinate input |
| `browser_pdf_save` | pdf | `filename?` | Writes a PDF |
| `browser_start_tracing` / `browser_stop_tracing` | devtools | none | Trace recording |
| `browser_start_video` / `_stop_video` / `_video_chapter` / `_video_show_actions` / `_video_hide_actions` | devtools | `filename?`,`size?`,`fps?`,`cursor?` / `title`,`description?`,`duration?` / annotation style | Video with chapter cards and action overlays |
| `browser_start_recording` / `browser_stop_recording` | devtools | none | Recorder (a person's actions become code) |
| `browser_highlight` / `browser_hide_highlight` / `browser_annotate` | devtools | E, `style?` | Overlay on the page |
| `browser_resume` | devtools | `step?`, `location?` (`file:line`) | Steps a paused test |

Marked `skillOnly` (command-line skill, hidden from MCP): `browser_check`, `browser_uncheck`,
`browser_press_sequentially`, `browser_keydown`, `browser_keyup`, `browser_navigate_forward`, `browser_reload`,
`browser_console_clear`, `browser_network_clear`, `browser_webmcp_list`, `browser_webmcp_call`.

`filteredTools` strips any `selector`, `startSelector`, `endSelector` parameter from the MCP schema, so the model
can only address elements through `target` **[S `backend/tools.ts`]**.

**What every tool returns.** One text block built from fixed sections, in this order
**[S `backend/response.ts` `_build` and `serialize`]**: `### Error`, `### Result`, `### Ran Playwright code`
(the equivalent Playwright code, in the configured language), `### Open tabs` (only if not exactly one),
`### Page` (`- Page URL:`, `- Page Title:`, `- HTTP status:` if not 2xx, `- Console: N errors, M warnings`),
`### Modal state`, `### Snapshot`, `### Events` (new console log link, downloads), `### Paused`. Images follow
as separate parts unless `imageResponses` is `omit`.

#### (b) What the model is shown

The snapshot is YAML, one line per node: `- role "name" [state] [ref=eN] [cursor=pointer]: text`
**[S `PW/isomorphic/ariaSnapshotRenderer.ts` `createKey`]**. States rendered: `[checked]`, `[checked=mixed]`,
`[disabled]`, `[expanded]`, `[active]`, `[invalid]`, `[level=N]`, `[pressed]`, `[required]`, `[selected]`,
`[aria-hidden]`, optional `[box=x,y,w,h]`. Properties are child lines `- /url: ...` and `- /placeholder: ...`.
Names longer than 900 characters are dropped from the key.

Real example **[S `playwright/tests/mcp/iframes.spec.ts`]**:

```yaml
- generic [active] [ref=e1]:
  - heading "Hello" [level=1] [ref=e2]
  - iframe [ref=e3]:
    - generic [ref=f1e1]:
      - button "World" [ref=f1e2]
      - main [ref=f1e3]:
        - iframe [ref=f1e4]:
          - paragraph [ref=f3e2]: Nested
```

Clicking `f1e2` reports the code
`await page.locator('iframe').first().contentFrame().getByRole('button', { name: 'World' }).click();`.

Rules of the "ai" mode **[S `PW/injected/src/ariaSnapshot.ts` `toInternalOptions`]**: an element is included if
it is in the accessibility tree *or* visible; elements with no role are shown as `generic`; a reference is
given only to elements that are visible and receive pointer events (`refs: 'interactable'`); the focused
element is marked `[active]`; a `generic` that only wraps one text node is folded away.

**How references are made and resolved.**

- Made: a page-wide counter. `ref = (refPrefix) + 'e' + (++lastRef)`; the reference is stored on the DOM
  element as `_ariaRef = {role, name, ref}` and **reused on later snapshots as long as role and name are
  unchanged** **[S `PW/injected/src/ariaSnapshot.ts` `computeAriaRef`]**. So a reference survives across
  snapshots of the same document; it is not a per-snapshot handle.
- Frames: the prefix is `'f' + frameSeq` for child frames **[S `PW/injected/src/injectedScript.ts` line ~328]**.
  The server snapshots each rendered iframe and splices the child tree under the `iframe` node
  **[S `PW/playwright-core/src/server/page.ts` `ariaSnapshotJSONForFrame`]**.
- Resolved: `page.getByRef(ref)` is `locator('aria-ref=' + ref)` **[S `PW/playwright-core/src/client/page.ts`
  line 790]**. The `aria-ref` engine looks the reference up in the **last snapshot taken in that frame** and
  checks `element.isConnected` **[S `injectedScript.ts` `_createAriaRefEngine`]**. If it is gone the tool
  fails with `Ref <x> not found in the current page snapshot. Try capturing new snapshot.`
  **[S `backend/tab.ts` `targetLocators`]**.
- A `target` that does not look like `(f\d+)?e\d+` is treated as a selector or a locator expression in any
  language and must match an element **[S `backend/tab.ts` `targetAsSelector`]**.
- After resolving, the tool calls `locator.normalize()` to turn the reference into a real role/text locator;
  that is what appears under "Ran Playwright code" **[S `backend/tab.ts`]**.

**After-action settling** **[S `backend/utils.ts` `waitForCompletion`]**: record requests started by the
action; wait `timeouts.settle` (default 500 ms); if a navigation was requested wait for `load` (10 s cap);
otherwise wait for the recorded document/script/xhr/fetch responses to finish (5 s cap), then settle again.

**Modal state** **[S `backend/tool.ts` `defineTabTool`]**: while a dialog or file chooser is open every
other tool returns `Error: Tool "x" does not handle the modal state.` Only `browser_handle_dialog` or
`browser_file_upload` clears it.

#### (c) What is stored

- Output directory `.playwright-mcp/` (git-ignored automatically): `page-<timestamp>.yml` snapshots,
  `console-<timestamp>.log`, screenshots, downloads **[S `playwright/tests/mcp/core.spec.ts`]**.
- With `saveSession`, a session log **[S `backend/sessionLog.ts`]**.
- Trace on request: zip with `trace.trace`, `trace.network`, `resources/<sha1>` **[S
  `PW/playwright-core/src/server/trace/recorder/tracing.ts`]**; contents in 2.3.

#### (d) Loop and token controls

Playwright MCP has no loop of its own; the client's model drives it. Its controls over output size
**[S `backend/response.ts`, `backend/find.ts`, `PW/playwright-core/src/tools/mcp/config.d.ts`]**:

1. **Snapshots after actions go to a file, not into the reply.** In `_build`,
   `snapshotToFile = includeSnapshot !== 'explicit' || !!filename`. Only an explicit `browser_snapshot` without
   `filename` returns the tree inline; after `browser_click`, `browser_navigate` and the like the reply
   contains `- [Snapshot](.playwright-mcp/page-....yml)`. (Read at this commit; not observed running.)
2. `snapshot.mode: 'full' | 'none'`. The older "incremental" mode is not in this version.
3. `browser_snapshot` `depth` and `target` (scope to one element).
4. `browser_find`: case-insensitive substring or regex over snapshot lines; returns each match with 3 lines
   of context and the chain of ancestor lines, `...` for gaps, header `Found N matches for "x" (showing
   first M):`.
5. Console goes to a log file; the reply carries only counts and a link.
6. `imageResponses: allow | omit | only`.
7. `outputMaxSize` is a **disk** budget: oldest output files are deleted when the directory exceeds it. It
   does not truncate text. There is no character cap on an inline snapshot.
8. Secrets: `config.secrets` (name to value). Every reply and every written file passes through
   `redactSecrets`, which replaces each value with `<secret>NAME</secret>`; `redactUrlParams` blanks named
   URL parameters **[S `backend/context.ts` line 534]**. `browser_type` and `browser_fill_form` accept a
   secret *name* as text and type the real value (`lookupSecret`). The source comment says this is "a
   convenience and not a security feature".

Other options: `capabilities`, `testIdAttribute`, `timeouts.action` 5 s, `.navigation` 60 s, `.expect` 5 s,
`.settle` 500 ms, `.idle` 1 h; `network.allowedOrigins/blockedOrigins`; `codegen` language or `none`;
`browser.isolated`, `userDataDir`, `initScript`, `initPage`, `--storage-state`
**[S `mcp/config.d.ts`, `mcp/program.ts`]**.

#### (e) Paths

`PW/playwright-core/src/tools/backend/{tools,tool,response,tab,utils,snapshot,find,verify,context}.ts`;
`PW/playwright-core/src/tools/mcp/{config.d.ts,program.ts}`; `PW/injected/src/ariaSnapshot.ts`;
`PW/isomorphic/ariaSnapshotRenderer.ts`; tests in `playwright/tests/mcp/`.

### 2.2 Playwright test agents (planner, generator, healer)

Definitions: **[S `PW/playwright/src/agents/playwright-test-{planner,generator,healer}.agent.md`]**. Each is a
markdown file with front matter (`name`, `description`, `model: sonnet`, `tools:`) and a prompt.
`init-agents` writes them for Claude Code (`.claude/agents/*.md` + `.mcp.json`), Copilot
(`.github/agents/*.agent.md`), Codex, OpenCode, and creates `specs/README.md` and a seed test
**[S `agents/generateAgents.ts`]**. Their extra tools come from a second MCP server, `playwright-test`
**[S `PW/playwright/src/mcp/test/`]**.

| Agent | Tools allowed (exact) | Writes |
|---|---|---|
| planner | `search`, `browser_click`, `browser_close`, `browser_console_messages`, `browser_drag`, `browser_evaluate`, `browser_file_upload`, `browser_handle_dialog`, `browser_hover`, `browser_navigate`, `browser_navigate_back`, `browser_network_request`, `browser_network_requests`, `browser_press_key`, `browser_run_code_unsafe`, `browser_select_option`, `browser_snapshot`, `browser_take_screenshot`, `browser_type`, `browser_wait_for`, `planner_setup_page`, `planner_save_plan` | `specs/<name>.plan.md` |
| generator | `search`, `browser_click`, `browser_drag`, `browser_evaluate`, `browser_file_upload`, `browser_handle_dialog`, `browser_hover`, `browser_navigate`, `browser_press_key`, `browser_select_option`, `browser_snapshot`, `browser_type`, `browser_verify_element_visible`, `browser_verify_list_visible`, `browser_verify_text_visible`, `browser_verify_value`, `browser_wait_for`, `generator_read_log`, `generator_setup_page`, `generator_write_test` | one `*.spec.ts` per scenario |
| healer | `search`, `edit`, `browser_console_messages`, `browser_evaluate`, `browser_generate_locator`, `browser_network_request`, `browser_network_requests`, `browser_snapshot`, `test_debug`, `test_list`, `test_run` | edits to spec files |

Test-server tools **[S `mcp/test/plannerTools.ts`, `generatorTools.ts`, `testTools.ts`]**:

| Tool | Parameters | Returns / effect |
|---|---|---|
| `planner_setup_page` | `project?`, `seedFile?` | Runs the seed test and **pauses at its end**, leaving a live page; error unless status is `paused` |
| `planner_save_plan` | `name`, `fileName`, `overview`, `suites[]` of {`name`, `seedFile`, `tests[]` of {`name`, `file`, `steps[]` of {`perform?`, `expect[]`}}} | Renders markdown and writes it inside the workspace |
| `planner_submit_plan` | same without name/file | Echoes JSON |
| `generator_setup_page` | `plan`, `project?`, `seedFile?` | Starts a journal, runs the seed, pauses |
| `generator_read_log` | none | The journal: `# Plan`, `# Seed file`, `# Steps` (each step title with the Playwright code that ran), `# Best practices` |
| `generator_write_test` | `fileName`, `code` | Writes the file; refuses if outside every project's `testDir` |
| `test_list` | none | Test list with ids |
| `test_run` | `locations?[]`, `projects?[]` | Runs; text report |
| `test_debug` | `test: {id, title}` | Runs one test with `pauseOnError: true`, `workers: 1`, `timeout: 0`, `actionTimeout: 5000`; returns when paused on the error with the browser live |

Files written. Plan format **[S `plannerTools.ts` `saveTestPlan`]**:

```markdown
# <name>
## Application Overview
## Test Scenarios
### 1. <suite>
**Seed:** `tests/seed.spec.ts`
#### 1.1. <test>
**File:** `tests/<suite>/<test>.spec.ts`
**Steps:**
  1. <perform>
    - expect: <expectation>
```

Seed default **[S `mcp/test/seed.ts`]**: `seed.spec.ts` with one empty test named `seed`; any test file whose
name contains `seed` is used. The seed is where sign-in and fixtures live. Generated tests start with
`// spec: specs/plan.md` and `// seed: tests/seed.spec.ts`, one `test` per file, a comment with the step text
before each step.

Generator best practices appended to the log **[S `mcp/test/testContext.ts` `bestPracticesMarkdown`]**: "Do not
improvise", "Use reliable locators from this log", never `page.waitForLoadState()`, `waitForNavigation()`,
`waitForTimeout()`, `page.evaluate()`.

**Healer procedure** **[S `playwright-test-healer.agent.md`]**: (1) `test_run` all; (2) `test_debug` each
failure; (3) when paused, read the error, take a snapshot, check selectors, timing, assertions; (4) decide
the root cause; (5) edit the test code (update selectors, fix assertions, "for inherently dynamic data,
utilize regular expressions"); (6) rerun; (7) repeat until it passes. If it still fails and the healer is
confident the test is right, mark it `test.fixme()` with a comment saying what happens instead. "Do not ask
user questions." "Never wait for networkidle."

Orchestration prompt **[S `agents/playwright-test-coverage.prompt.md`]**: planner once, then the generator once
per test case "one after another, not in parallel", then the healer.

Note for us: the healer edits the test. It has no stored element model; it re-derives a locator from a live
snapshot with `browser_generate_locator`.

### 2.3 Playwright core pieces to reuse

**Aria snapshot generator** **[S `PW/injected/src/ariaSnapshot.ts`, `PW/isomorphic/ariaSnapshot.ts`]**. Four
modes: `ai`, `default` (matching), `codegen` (same tree, strings turned into regex when written), and
`autoexpect`. Public API in 1.66: `page.ariaSnapshot({mode, depth, boxes})`, `ariaSnapshotJSON(...)`,
`locator.ariaSnapshot(...)`, `page.getByRef()` **[S `PW/playwright-core/types/types.d.ts` lines 2119, 2149,
3178]**. Template matching: `containerMode` `contain` (default; ordered subsequence), `equal`, `deep-equal`;
names and text may be `/regex/`; matched attributes are `checked, disabled, expanded, invalid, level, pressed,
required, selected` and `/url` **[S `ariaSnapshot.ts` `matchesNode`, `containsList`]**.

**Noise-to-regex for baselines** **[S `PW/isomorphic/ariaSnapshotRenderer.ts` `convertToBestGuessRegex`,
`textContributesInfo`]**: replaces UUIDs, sizes (`2mb`), durations (`20s`), and any number of two or more
digits with regex; drops a node's text when it adds under 10% beyond the name. This is a ready-made
"strip dates, counters, ids" step for our state identity and assertion templates.

**Locator selection (codegen)** **[S `PW/injected/src/selectorGenerator.ts`]**. Lower score wins:

| Candidate | Score |
|---|---|
| Test id (configured attribute) | 1 |
| Other `data-test*` attribute | 2 |
| iframe by attribute | 10 |
| Role with name | 100 (exact 105) |
| Placeholder | 120 (125) |
| Label | 140 (145) |
| Alt text | 160 (165) |
| Text | 180 (185); regex 250 |
| Title | 200 (205) |
| CSS id | 500 |
| Role without name | 510 |
| CSS input type/name | 520 |
| CSS tag | 530 |
| `nth` | 10000 |
| CSS path fallback | 10000000 |

Algorithm: build candidates, sort, test each against the document. A candidate matching exactly one element
wins outright. Otherwise add `nth=i` (never beyond index 5) and try chaining to a parent: (best selector for
parent) `>>` (candidate), limited to two levels, no text in the parent if the target uses text. Combined
score is `sum(score_i * (n - i))`, so earlier parts weigh more. Ids that look like GUIDs are rejected
(`isGuidLike`). Text is shortened to 80 or 30 characters at a word boundary, and leading or trailing numbers
are cut off for a small bonus. The target is first moved up to the nearest button/link/input ancestor.
`generateSelector` returns **only the single best selector** and is internal, not public API.

**Recorded action model** **[S `PW/isomorphic/codegen/actions.d.ts`]**: `ActionName` = `check, click, hover,
closePage, fill, navigate, openPage, press, select, uncheck, setInputFiles, assertText, assertValue,
assertChecked, assertVisible, assertSnapshot`; each has `selector`, optional `ref`, optional `ariaSnapshot`.
Code is rendered per language from this (`backend/codegen.ts`). This is the same idea as our "step list is
the source of truth, code is generated".

**Trace** **[S `PW/isomorphic/trace/versions/traceV10.ts`]**, version 10. Event types and key fields:
`context-options` (browserName, platform, playwrightVersion, viewport, testIdAttributeName); `before`
(`callId`, `startTime`, `class`, `method`, `params`, `stack`, `parentId`, `title`); `input` (`point`, `box`);
`after` (`endTime`, `error`, `attachments`, `result`, `point`); `log`; `event`; `console` (`messageType`,
`text`, `location`); `screencast-frame`; `screenshot` and **`aria-snapshot`** (`callId`, `phase`
before/action/after, `file`); `frame-snapshot` (compact DOM as nested arrays, `resourceOverrides`,
`viewport`); `resource-snapshot` (a HAR entry). A command-line reader exists: `trace open|actions|action
<id>|requests|request <id>|console|errors|summary|snapshot <id>|screenshot <id>|attachments`
**[S `PW/playwright-core/src/tools/trace/traceCli.ts`]** — useful for failure triage without a viewer.

**storageState** **[S `PW/protocol/src/structs.d.ts`]**: `{cookies[], origins[]}` with
`OriginStorage = {origin, localStorage[{name,value}], indexedDB?[], opfs?[]}`. IndexedDB is included (needed
for some single sign-on libraries).

### 2.4 Stagehand

#### (a) Calls

v4 public methods **[S `SH4/sdk-ts/src/stagehand.ts`; schemas `SH4/protocol/schemas.ts`]**:

| Call | Parameters | Returns |
|---|---|---|
| `act(instruction \| Action, options?)` | options: `model?`, `variables?`, `timeout?`, `locator?`, `ignoreLocators?`, `cache?` | `{data: {success, message, actionDescription, actions[]}, metadata: {cache: {status HIT/MISS, count, threshold, missReason, tokensSaved}}}` |
| `observe(instruction?, options?)` | same family | `{data: Action[], metadata}` |
| `extract(instruction?, schema?, options?)` | `timeout?`, `locator?`, `ignoreLocators?`, `screenshot?` | data matching the schema; default `{extraction: string}` |

`Action = {selector, description, method?, arguments?[]}` **[S `protocol/schemas.ts` line 1075]**. Methods the
model may choose **[S `SH4/extension/types/private/handlers.ts`]**: `click, fill, type, press, scrollTo,
nextChunk, prevChunk, selectOptionFromDropdown, hover, doubleClick, dragAndDrop`.

v4 has **no `agent()`** in the TypeScript SDK; an "operator" prompt remains in `extension/prompt.ts` but
nothing calls it **[S grep]**.

v3 agent tools **[S `SH3/agent/tools/index.js` and siblings]**: `act(action)`, `ariaTree()`,
`extract(instruction, schema)`, `fillForm(fields[{action}])`, `goto(url)`, `keys(method press|type, value,
repeat?)`, `navback(reasoningText)`, `screenshot()`, `scroll(direction, percentage?)`, `wait(timeMs)`,
`think`, `done`, optional `search`; in "hybrid" mode also coordinate tools `click`, `type`, `dragAndDrop`,
`clickAndHold`, `fillFormVision`.

#### (b) What the model is shown

A text outline, one line per node: `[frameOrdinal-backendNodeId] role: name [selected] [checked]`
**[S `SH4/extension/understudy/a11y/snapshot/treeFormatUtils.ts`]**. Example from tests
**[S `SH4/integrations/claude-cua-sdk/tests/executor.test.ts`]**:

```
[0-1] RootWebArea: Example
  [0-9] button: Upload
  [0-12] textbox: Search
```

Built from Chrome's accessibility tree joined with the DOM: `generic`/`none` wrappers are collapsed, redundant
`StaticText` children removed, scrollable containers labelled `scrollable, <tag>`
**[S `a11y/snapshot/a11yTree.ts`]**. Child frame outlines are spliced under their iframe line
(`injectSubtrees`). Alongside the text the engine keeps `combinedXpathMap`: id to absolute XPath. The model
answers with an id; the engine turns it into an XPath selector. Shadow roots are walked through CDP's pierce
flag **[S `a11y/snapshot/domTree.ts`]**; iframes are crossed by resolving the XPath frame by frame
**[S `understudy/deepLocator.ts`, `frameChainResolver.ts`]**.

Prompts **[S `SH4/extension/prompt.ts`]**: `act` = system ("Return the element that matches the instruction
if it exists… set `action` to null. Do not fabricate") + user (instruction, supported actions, tree).
Dropdowns that are not `<select>` are done in two model calls (`twoStep: true`, then `buildStepTwoPrompt`).
Variables: the model sees only names as `%name%` and must return the placeholder; values are substituted
at execution.

#### (c) Storage

v3 local cache **[S `SH3/cache/ActCache.js`, `SH3/types/private/cache.d.ts`]**. One JSON file per key in
`cacheDir`; key = `sha256(JSON.stringify({instruction, url, variableKeys}))` with a normalised URL.

```
CachedActEntry   { version: 1, instruction, url, variableKeys[], actions: Action[], actionDescription?, message? }
CachedAgentEntry { version: 1, instruction, startUrl, options{maxSteps?,highlightCursor?}, configSignature,
                   steps: AgentReplayStep[], result, timestamp }
AgentReplayStep  = {type:'act', instruction, actions[]} | {type:'fillForm', fields, observeResults, actions}
                 | {type:'goto', url, waitUntil?} | {type:'scroll', deltaX?, deltaY?, anchor?}
                 | {type:'wait', timeMs} | {type:'navback'} | {type:'keys', playwrightArguments{method,text?,keys?,times?}}
```

v4 cache **[S `SH4/extension/services/cacheService.ts`, `clients/cacheClient.ts`]**: server-side only
(needs a Browserbase session). Request = `{method: act|observe|extract, sessionId, url, cdpTree: {rootFrameId,
frames[{frameId, axNodes[]}], focusBackendNodeId}, data}`. The key includes the **whole accessibility tree**,
so a hit means "same instruction on the same page structure". A `threshold` can require N identical results
before a key is served. Miss reasons are an enum: `not_found, threshold, empty_array, timeout, error, bypass,
screenshot, not_enabled, no_cache_key, read_failed, payload_too_large, replay_failed`. A scoped call
(`locator`, `ignoreLocators`) bypasses the cache.

#### (d) Loop, replay, self-heal

- `act` with a string: snapshot, one model call, `takeDeterministicAction`. `act` with an `Action`: no model
  call **[S `SH4/extension/services/actService.ts`]**.
- Self-heal **[S `actService.ts` `selfHealAction`]**: if the action throws and `selfHeal` is on, take a new
  snapshot, ask the model again with instruction `"<method> <description>"`, run the same method with the
  new selector. One attempt. Timeouts are not healed.
- Replay from cache runs with `selfHeal: false` in v4; a failed replay counts as a miss
  (`replay_failed`) and falls through to a normal model run, which rewrites the entry.
- v3 replay **[S `SH3/cache/ActCache.js`]**: wait for the cached selector, run each action; if the run
  succeeded but the actions differ from the stored ones (`haveActionsChanged`: selector, description,
  method, arguments), **overwrite the cache file** ("act cache entry updated after self-heal"). No review
  step, no confidence.
- v3 agent loop **[S `SH3/handlers/v3AgentHandler.js`]**: AI SDK tool loop; `maxSteps` default 20; stops on a
  `done` tool call or the step count; if the model never called `done`, one forced final call asks for it.
  Per-tool timeout wrapper returns `{success:false, error:"TimeoutError…"}` with a hint.
- Token controls **[S `SH3/agent/utils/messageProcessing.js`, `agent/tools/ariaTree.js`]**: keep only the 2
  newest screenshots and the 1 newest aria tree in history (older ones replaced by a stub); the aria tree
  tool caps at about 70,000 tokens (4 characters per token).
- v3 also ships a rubric verifier with an error taxonomy and step evidence (`SH3/verifier/`); not read in
  depth.

#### (e) Paths

`SH4/extension/{prompt.ts, services/{actService,observeService,extractService,cacheService}.ts,
clients/cacheClient.ts, understudy/a11y/snapshot/*, understudy/deepLocator.ts}`, `SH4/protocol/schemas.ts`,
`SH3/{cache,agent,handlers,verifier}/`.

### 2.5 browser-use

#### 1.0 (current)

- **Tools: three.** `python(code)`, `finish`, `finish_from_repl`, plus any function registered with
  `@tools.action('description')` **[S `BU1/tools.py`, `BU1/agent/loop.py` `python`]**.
- **What the model is shown:** nothing by default. The system prompt lists Python helpers and tells the
  model to read the accessibility tree itself:
  `cdp('Accessibility.getFullAXTree')['nodes']`, then act on a `backendDOMNodeId` with
  `DOM.scrollIntoViewIfNeeded`, `DOM.getBoxModel`, `click_at_xy`. Helpers: `new_tab, goto_url, wait_for_load,
  page_info, js, cdp, click_at_xy, type_text, press_key, scroll, screenshot, wait_for_element,
  wait_for_network_idle, upload_file, http_get, checkpoint, show_image` **[S `BU1/agent/prompt.py`]**. An
  optional "ultrafast" mode adds `bu.state()`, `bu.click(id)`, `bu.type(id, text)` over the accessibility
  tree with a 3000-character default print **[S `BU1/ax.py`]**.
- **Loop** **[S `BU1/agent/loop.py`]**: Pydantic AI loop; `max_steps` default 1000; one "delivery-only" turn is
  reserved when steps or time run out; cell output cut at 12,000 characters with a path to the full text
  (`MAX_OUTPUT_CHARS`, `BU1/repl/session.py`); only the last 2 screenshots kept, pruning starts at 20
  (`KEEP_IMAGE_RESULTS`, `PRUNE_IMAGES_AT`); history is compacted server-side or into a summary checkpoint at
  75% of the character budget; transient provider errors are retried; a tool error is returned to the model
  and never ends the run.
- **Secrets** **[S `BU1/agent/prompt.py` `secrets_prompt`]**: the model gets names only; `type_secret('name',
  id)` types the value; values appear as `<secret:name>` in output; a secret can be bound to a domain.
- **Storage:** none of the old kind. `history`, `save_history`, `rerun_history`, `load_and_rerun`,
  `save_as_playwright_script` are listed as removed, with the advice "run the task again"
  **[S `BU1/agent/views.py`, `BU1/agent/service.py`]**.

Consequence: browser-use 1.0 is a task agent, not a test tool. It has no element identity and no replay.

#### 0.13.14 (the design the plan borrowed from)

Action registry **[S `BU0/tools/service.py`, `BU0/tools/views.py`]**:

| Action | Parameters |
|---|---|
| `search` | `query`, `engine` |
| `navigate` | `url`, `new_tab=False` |
| `go_back` | none |
| `wait` | `seconds=3` |
| `click` | `index?` (>=1), `coordinate_x?`, `coordinate_y?` |
| `input` | `index`, `text`, `clear=True` |
| `upload_file` | `index`, `path` |
| `switch` / `close` | `tab_id` (4 characters) |
| `extract` | `query`, `extract_links`, `extract_images`, `start_from_char`, `already_collected[]` |
| `search_page` | `pattern`, `regex`, `case_sensitive`, `context_chars=150`, `css_scope?`, `max_results=25` |
| `find_elements` | `selector`, `attributes?[]`, `max_results=50`, `include_text=True` |
| `scroll` | `down=True`, `pages=1.0`, `index?` |
| `send_keys` | `keys` |
| `find_text` | `text` (scroll to it) |
| `screenshot` | `file_name?` |
| `save_as_pdf` | `file_name?`, print options |
| `dropdown_options` / `select_dropdown` | `index` / `index`, `text` |
| `write_file`, `replace_file`, `read_file` | file name and content |
| `evaluate` | `code` |
| `done` | `text`, `success=True`, `files_to_display[]` (or structured `data`) |

Page format **[S `BU0/agent/system_prompts/system_prompt.md`]**:

```
[33]<div />
	*[38]<button aria-label=Submit form />
```

Tab indentation = child. `*[` marks elements that are new since the previous step. `|SCROLL|` and
`|SHADOW(open)|` prefixes mark scroll containers and shadow roots. Cap: `max_clickable_elements_length =
40000` characters.

Stored history **[S `BU0/agent/views.py`, `BU0/browser/views.py`, `BU0/dom/views.py`]**:

```
AgentHistoryList { history: AgentHistory[], usage }
AgentHistory     { model_output: AgentOutput, result: ActionResult[], state: BrowserStateHistory, metadata, state_message }
AgentOutput      { thinking, evaluation_previous_goal, memory, next_goal, current_plan_item, plan_update, action[] }
BrowserStateHistory { url, title, tabs[], interacted_element[], screenshot_path }
DOMInteractedElement { node_id, backend_node_id, frame_id, node_type, node_value, node_name, attributes,
                       bounds, x_path, element_hash, stable_hash, ax_name }
```

Replay (`rerun_history(max_retries=3, skip_failures, wait_for_elements, summary_llm, ai_step_llm)`)
re-finds each element by falling through five levels **[S `BU0/dom/views.py` `MatchLevel`]**:
`EXACT` (hash of parent path + static attributes + accessible name), `STABLE` (same with dynamic CSS classes
filtered out), `XPATH`, `AX_NAME`, `ATTRIBUTE` (unique `name`, `id`, `aria-label`). `STATIC_ATTRIBUTES` lists
which attributes count (`class, id, name, type, placeholder, aria-label, title, role, data-testid, data-test,
data-cy, data-selenium, for, required, disabled, readonly, checked, selected, multiple, accept, href, target,
rel, aria-describedby, aria-labelledby, …`).

Loop settings **[S `BU0/agent/views.py` `AgentSettings`]**: `max_failures=5`, `max_actions_per_step=5`,
`llm_timeout=60`, `step_timeout=180`, `final_response_after_failure=True`, loop detection over a window of 20
actions, history compaction every 25 steps.

### 2.6 Midscene.js (vision locate with a cache)

- Locate is by screenshot: the model returns coordinates. After a successful locate Midscene asks the page for
  the XPaths at that point and stores them **[S `MS/core/src/agent/task-builder.ts` lines 650-720,
  `MS/web-integration/src/puppeteer/base-page.ts` `cacheFeatureForPoint`]**.
- Cache file `<cacheId>.cache.yaml` in `midscene_run/cache` **[S `MS/core/src/agent/task-cache.ts`]**:

```
CacheFileContent { midsceneVersion, cacheId, caches: (PlanningCache | LocateCache)[] }
PlanningCache    { type: 'plan',   prompt, yamlWorkflow }
LocateCache      { type: 'locate', prompt, cache?: { xpaths: string[] } }
```

- Replay: try each stored XPath; if one resolves to an element with a rectangle, use its centre with no model
  call; if none do, call the model again and update the record (`rectMatchesCacheFeature`,
  `matchElementFromCache`).
- Strategies: `read-write` (default), `read-only`, `write-only` **[S `MS/core/src/agent/cache-config.ts`]**.
  `read-only` is the right mode for a pipeline run: use the map, never change it.
- What we lack that it has: a way to target **canvas and other elements with no accessibility node**, by
  vision, yet still replay without a model.

### 2.7 Skyvern (workflow to cached code)

- After a workflow block finishes through the agent, Skyvern generates Python for that block and stores it.
  Next run uses the code (`run_with: code`), falling back to the agent (`ai_fallback: True`) **[S
  `SK/core/script_generations/CLAUDE.md`, `SK/forge/sdk/workflow/models/workflow.py` lines 294-297]**.
- Generated calls look like `page.click(selector=..., ai='fallback', prompt=...)`. `ai='fallback'` = try the
  selector, then the model; `ai='proactive'` = always ask the model (used when the value must be produced at
  run time) **[S `SK/core/script_generations/skyvern_page.py` lines 427-615, 664-810]**.
- Storage **[S `SK/schemas/scripts.py`]**: `Script {script_id, script_revision_id, version, run_id}`,
  `ScriptFile {file_path, content_hash, artifact_id}`, `ScriptBlock {script_block_label, run_signature,
  workflow_run_block_id, input_fields[]}`. Versioned: every regeneration is a new revision.
- **Progressive caching**: only blocks that actually executed are cached; branches of a conditional fill in
  over several runs; conditionals themselves are never cached. Regeneration is decided from "blocks that ran
  uncached" plus "labels in the definition with no cached block".
- Action types **[S `SK/webeye/actions/action_types.py`]**: `click, input_text, paste_text, upload_file,
  download_file, select_option, checkbox, wait, hover, null_action, solve_captcha, terminate, complete,
  reload_page, close_page, new_tab, switch_tab, extract, verification_code, goto_url, go_back, go_forward,
  scroll, keypress, move, drag, left_mouse`.
- Licence is AGPL-3.0: read for ideas only; do not copy code into the platform.

---

## 3. Commercial tools (public docs only)

### Momentic (the "Memento" in the request)

- **Storage:** YAML in the repository. `*.test.yaml` (`fileType: momentic/test/v2`, `id`, `url?`, `before?`,
  `steps`, `after?`) and `*.module.yaml` (`parameters` with `name`, `default`, `enum`). Ids are stable
  kebab-case slugs kept across renames. [D https://momentic.ai/docs/core-concepts/file-format.md]
  Example: `- click: Checkout`, `- type: {text: ..., into: Email input}`, `- assert: An order confirmation is visible`.
- **Step types (web):** AI `act, assert, assertVisually, extract`; mouse `click, doubleClick, rightClick,
  hover, dragAndDrop, mouseDrag, focus, blur`; keyboard `type, press, keyDown, keyUp, copy, paste, select`;
  `fileUpload`; scroll four ways; navigation `navigate, goBack, goForward, refresh, newTab, switchTab,
  closeTab`; `dialog`; waits `wait, waitForUrl, waitForUrlNotToMatch`; checks `checkPageContains,
  checkPageDoesNotContain, checkElement, checkElementAttribute, checkElementContent, checkElementName,
  checkElementStyle` with `soft…` variants; network `request, graphqlRequest, mock, removeRouteMock, header,
  recordRequests, getRecordedRequests, registerRequestListener, awaitListener`; `cookie, localStorage`;
  `authSave, authLoad`; `visualDiff`; `offline, online`; `javascript`; `if, while, module`.
  [D https://momentic.ai/docs/reference/commands/index.md]
- **Element identity / step cache:** elements are written as natural-language descriptions. After a passing
  run the cache stores, per step, "on-screen position, visual appearance, text content, and nearby
  accessibility and structural attributes"; which signals matter is inferred from the description. Key =
  step + description + variable values. Saved only when the run passes; expires 14 days after last save;
  `main` keeps per-commit caches, a branch starts from its merge base and merges back; optional isolation
  per environment (`advanced.isolateCachesByEnvironment`); `cache: false` per step; `--disable-cache`.
  AI actions cache the resolved steps, including `If <condition>` branches. The run viewer shows hit / miss /
  busted with the reason. Exact field names are not published.
  [D https://momentic.ai/docs/reliability/step-cache.md]
- **Healing, four layers:** (1) locator auto-heal re-finds from the description, for this run only, never
  editing the test; (2) failure recovery generates temporary steps (for example dismiss a cookie banner), at
  most 3 per run, CI only, excluded for regressions, 5xx, crashes; (3) permanent healing edits the test file
  and delivers it as a pull request (default), draft, direct commit except main, patch or nothing; (4)
  quarantine keeps a flaky test running without blocking, with automatic rules on pass rate, failure count,
  flake rate, recovery usage. Circuit breaker: at least 20 failures and at least 50% failed skips triage.
  [D https://momentic.ai/docs/reliability/auto-maintenance.md]
- **Triage:** each failure is classified and routed to heal / warn / fail; categories are managed in the
  dashboard (only `BUG` is named); `ai.classification.overrideExitCode` lets "warn" exit 0.
  [D https://momentic.ai/docs/reliability/failure-classification.md]
- **Visual:** `visualDiff` against a golden file (viewport or element; goldens may live in the repository);
  `assertVisually` is a model judgement on a screenshot. [D same commands index]
- **Auth and test data:** login in a module with `autoAuth`, `defaultCacheKey`, `defaultCacheTtl`: at module
  end cookies, localStorage and IndexedDB are captured and restored on later runs within the TTL; one key
  per role. Email and SMS one-time codes via provisioned inboxes and numbers (`email.fetchLatest`,
  `sms.fetchLatest`, `sms.lease()` for parallel runs); TOTP through `otpauth` with the secret in an
  environment variable. [D https://momentic.ai/docs/guides/auth/login-methods.md]
- **CI / schedule:** command line with sharding, GitHub and GitLab recipes; results as JUnit, Allure or
  Playwright JSON. Scheduling is documented only for "Mo" sessions. [D https://momentic.ai/docs/llms.txt]

### mabl

- **Element identity / healing:** "over 30 attributes" plus landmarks per element; on a miss, best partial
  match; the model is updated only when the test passes as part of a plan run; "Configure Find" pins which
  attributes must match and can fail instead of healing; semantic text matching ("Confirm" to "Approve").
  [U — search snippets of help.mabl.com/docs/how-auto-heal-works; the help centre returned 403/404 to direct
  fetches]
- **Triage:** "Auto TFA" writes a `failure_analysis` object (`headline`, `summary`, `failure_category_id`,
  `evidence_details`) into run summaries, also in BigQuery export and its MCP server; it considers
  deployment events; manual categories win. [U — search snippets of help.mabl.com articles 48811842065684
  and 50902973104916]
- Storage format, visual baseline, schedules, credentials: not obtained (section 6).

### QA Wolf

[D https://docs.qawolf.com/llms-full.txt — first 100,000 of 843,863 characters read]

- **Storage:** TypeScript files in the customer's repository: `flow(name, {target, launch}, callback)` from
  `@qawolf/flows/web`, Playwright `page` inside, named `test()` sub-steps. Run order in `rules.yaml`
  (`version: 1`; keys `run-after`, `run-before`, `run-with`, `run-without`, `fail-if-priors-fail`,
  `fail-together`).
- **Runs:** up to three attempts: all flows in parallel, then failures in batches of five, then one at a
  time. Statuses: Completed, Needs investigation, Canceled.
- **Triage:** after retries the agent **compares the failed trace, logs and screenshots with the last
  passing run**, then repairs the flow, files or updates a bug, flags a flake, reports an environment
  blocker, or asks a question. A "maintenance report" keeps a flow out of runs until fixed.
- **Triggers ("loops"):** deploy, schedule, pull request, or bug/blocker/request events.
- **Data and auth:** environment variables per environment; `setOutput()` / `inputs` pass values between
  flows; `mail.inbox({new: true})` with `waitForMessage`.
- **Other:** accessibility with axe-core and Lighthouse thresholds; bug trackers and test-management sync;
  Slack/Teams.

### testRigor

[D https://testrigor.com/docs/language/ — first 100,000 of 230,025 characters read]

- **Storage:** plain-English steps; reusable rules with parameters.
- **Element identity:** visible text plus type, index and relative position: `click on button "Delete" below
  "Actions"`, `click on exactly "Delete"`, `check that second "peter" color is "#ffaabb"`; AI fallback with
  `click "cart icon" using AI`.
- **Assertions:** `check that page contains …`, `check that button "Add to Cart" is disabled`,
  `check that page "contains a positive message" using ai`, `check page for UI errors reporting major errors or higher`.
- **Test data:** `generate from regex "…" … and save as "x"`, `enter stored value "username" into …`.
- **Auth:** `login`, `login with email OTP`, `generate totp code using "mysecret" and save it as "code"`,
  email and SMS checks.
- **Visual:** `compare screen to previous version with allowance of "5%" treating error as "minor"`,
  `check that page didn't change`.
- **API:** `call api post "…" with headers … and body … and get "$.data.name" and save it as …`,
  `mock api call`.
- Self-healing details, scheduling and CI: not read (truncated).

### Datadog Synthetic browser tests

- **Element identity:** a set of locators (XPath, text, classes, nearby elements), "each of which uniquely
  define the element"; broken ones are recomputed **only when the test runs successfully**. A user-specified
  CSS/XPath locator can replace it, with "If user specified locator fails, fail test" on by default.
  Advice: add assertions so a heal does not hide an unintended change.
  [D https://docs.datadoghq.com/synthetics/guide/browser-test-self-maintenance/]
- **Steps:** recorded click, type, select, upload, drag; assertions on element content, attribute, presence,
  checkbox state, page text present/absent, URL, email received, custom JavaScript, downloaded file (name,
  size, MD5), HTTP request count; HTTP request step with up to 25 assertions; variables from pattern,
  element, email body, JavaScript, global, global MFA (TOTP); a fresh mailbox per run; subtests nested two
  levels; default step timeout 60 s, wait up to 300 s.
  [D https://docs.datadoghq.com/synthetics/browser_tests/test_steps/]
- **Schedule / alert:** every minute to weekly; managed and private locations; fast retry (X times after Y
  ms); alert when at least N locations failed within the last X minutes; renotify; Markdown messages with
  `{{#is_alert}}` / `{{#is_recovery}}`. Auth options: headers, cookies, Basic/Digest/NTLM, client
  certificates, proxy. Secrets: variables marked secret are obfuscated in results and payloads. Results:
  screenshots per step, resources, HAR export. Managed through Terraform.
  [D https://docs.datadoghq.com/synthetics/browser_tests/]

### Checkly

- **Storage:** code. `new PlaywrightCheck("id", {name, playwrightConfigPath, pwProjects, pwTags, include,
  installCommand, testCommand, frequency, locations, privateLocations, alertChannels, alertEscalationPolicy,
  environmentVariables, group, activated, muted, runParallel, triggerIncident})`; the tests are ordinary
  Playwright tests. Frequency `EVERY_1M` to `EVERY_24H`. Trace on every run; video on first retry;
  screenshot on failure. [D https://www.checklyhq.com/docs/constructs/playwright-check.md]
- **Retries:** `noRetries, singleRetry, fixedStrategy, linearStrategy, exponentialStrategy`; fields
  `baseBackoffSeconds` 60, `maxRetries` 2 (1-10), `maxDurationSeconds` 600, `sameRegion` true (false retries
  from another region to separate network from service faults).
  [D https://www.checklyhq.com/docs/constructs/retry-strategy.md]
- **CI / triage:** `checkly trigger`, `checkly pw-test`, checks deployed through pull requests; `checkly rca`
  gives AI root-cause analysis for error groups; maintenance windows; escalation policies.
  [D https://www.checklyhq.com/docs/llms.txt — index only; pages not opened]
- No element identity or healing: it runs your Playwright code as is.

### Reflect (SmartBear)

- Recorded steps keep selectors and a generated plain-language description of each step; when a selector is
  stale it falls back to the description with a model; visual validations are images of an element or
  region; AI prompt steps; email/SMS testing; CI integrations. [U — search snippets of reflect.run and
  smartbear.com; the docs page redirected to a 404]

### Octomind

- Generates standard Playwright code; "source-level healing" computes a permanent selector fix and updates
  the test definition, synced with `octomind pull`. [U — search snippet of octomind.dev]
- A competitor page says Octomind ended cloud runs in May 2026. [U — not confirmed; octomind.dev is outside
  this session's allowed network]

---

## 4. Union feature checklist against our plan

Plan = an earlier version of the plan, now `HANDOFF.md` section 7; "18.1" below is its capability table. "Add" in 18.1 is
counted as "partly" (named, not designed). I did not re-read architecture section 5 (check object,
scheduling); rows that depend on it say so.

| Group | Capability | Plan | Best example |
|---|---|---|---|
| Observe | Accessibility snapshot with references | have | Playwright `ariaSnapshot({mode:'ai'})` |
| Observe | Scope, depth, find-in-snapshot with ancestor path | have | Playwright `browser_snapshot`, `browser_find` |
| Observe | Hard cap with "shown X of Y" | have (80 elements) | ours is stricter than any tool read; Playwright has no cap |
| Observe | Large output spilled to a file with a link | missing | Playwright (snapshot and console to files), browser-use 1.0 (12,000 characters then a path) |
| Observe | Mark what is new since the last observation | missing | browser-use 0.x `*[index]` |
| Observe | Focused element, cursor-pointer, bounding boxes | missing | Playwright `[active]`, `[cursor=pointer]`, `[box=]` |
| Observe | Page header: URL, title, HTTP status, console error count | partly (landing verdict only) | Playwright `### Page` |
| Observe | Console and network read, one request in detail | partly ("Add") | Playwright `browser_console_messages`, `browser_network_requests`, `browser_network_request` |
| Observe | Tables as header + rows + count | have | ours; none of the tools do this |
| Observe | Structured extraction to a schema | missing | Stagehand `extract` |
| Observe | Vision fallback for canvas / no accessibility node | missing (out of scope by choice) | Midscene |
| Act | Act by reference with strictness and actionability | have | Playwright |
| Act | Reject a stale reference | have (stricter) | Playwright rejects only if the element is gone |
| Act | Settle after action (requests, navigation) | missing (not specified) | Playwright `waitForCompletion` |
| Act | Dialogs (alert/confirm/prompt) as a blocking state | missing | Playwright modal state + `browser_handle_dialog` |
| Act | File upload through the chooser; download reported | have | Playwright `browser_file_upload`, `### Events` |
| Act | Batch form fill in one call | missing | Playwright `browser_fill_form` |
| Act | Key press, hover, select, check/uncheck | partly (verbs not listed) | Playwright |
| Act | Custom dropdown in two steps | missing | Stagehand `twoStep` |
| Act | Tabs and a second isolated context | partly (single popup; 2 sessions) | Playwright `browser_tabs` `isolatedContext` |
| Act | iframes; shadow DOM | partly (same-origin frames; shadow not mentioned) | Playwright `f1e2` references; the snapshot walks `element.shadowRoot` [S `PW/injected/src/ariaSnapshot.ts` line 185] |
| Act | Network mock, offline | missing | Playwright `browser_route`, Momentic `mock` |
| Act | Escape hatch: run code | deliberately out | Playwright `browser_run_code_unsafe` |
| Assert | Platform-computed check with evidence | have | ours |
| Assert | Role+name visible, text visible, value, list | partly (types not listed) | Playwright `browser_verify_*` |
| Assert | Aria-snapshot template with regex | have | Playwright `toMatchAriaSnapshot`, `convertToBestGuessRegex` |
| Assert | Soft assertions (record, continue) | missing | Momentic `softCheckElement…` |
| Assert | URL, attribute, style, download (name/size/hash), request count | missing | Datadog, Momentic |
| Assert | Model-judged assertion | deliberately out | Momentic `assert`, testRigor `using ai` |
| Auth | Recorded sign-in recipe, per role | have | Playwright seed test; Momentic auth module |
| Auth | Saved session with a lifetime, per role, incl. IndexedDB | partly (no lifetime or store named) | Momentic `defaultCacheTtl`; Playwright storageState |
| Auth | TOTP | have | Datadog global MFA variable |
| Auth | Email / SMS inbox for codes and links | deliberately out | Momentic, QA Wolf, Datadog |
| Auth | Client certificate, NTLM, proxy, header injection | missing | Datadog |
| Test data | Named setup recipe with cleanup | have | ours; Momentic `before`/`after` |
| Test data | Generated values (pattern, date, uuid), saved and reused | missing | Datadog variables, testRigor |
| Test data | Values passed between tests | missing | QA Wolf `setOutput` / `inputs` |
| Test data | Parameterised reusable modules | partly (flows) | Momentic modules |
| Record | Journal of executed steps with generated code | have | Playwright `GeneratorJournal` |
| Record | A person's clicks recorded as steps | missing | Playwright recorder, Datadog |
| Record | Plan document before tests | missing | Playwright planner `specs/*.plan.md` |
| Replay | Kept test runs with no model | have | Playwright, Stagehand cache |
| Replay | Model fallback per step, opt-in | partly (heal by locators only) | Skyvern `ai='fallback'`, Midscene |
| Replay | Read-only replay mode for pipelines | missing (implied) | Midscene `read-only` |
| Replay | Cached branches of a conditional flow | missing | Skyvern progressive caching, Momentic `If` caches |
| Heal | Several locators, fallback only if unique, reported | have | Datadog, mabl |
| Heal | Update element model only after a passing run | have | Datadog, mabl, Momentic |
| Heal | Ladder of match levels | partly | browser-use 0.x `MatchLevel` |
| Heal | Pin attributes that must match | missing | mabl Configure Find, Datadog user locator |
| Heal | Temporary recovery steps (banner, popup) | missing | Momentic failure recovery (max 3) |
| Heal | Permanent fix proposed as a reviewable change | partly ("never edited silently") | Momentic pull request, Playwright healer |
| Heal | Heal store isolated per branch / environment, with expiry | missing | Momentic |
| Heal | Mark unfixable test as known-broken with a note | missing | Playwright healer `test.fixme()` |
| Map | Screens, states, transitions | have | ours; no tool read has a real map |
| Map | Noise stripping for state identity | have | Playwright `convertToBestGuessRegex` is reusable |
| Diff | Elements added/removed/renamed, tests affected | have | ours |
| Diff | Failed run compared with last passing run | missing | QA Wolf |
| Visual | Pixel comparison with masks, fixed environment | partly ("Add") | Playwright `toHaveScreenshot`, Momentic `visualDiff`, testRigor allowance % |
| Schedule | Frequency, locations, maintenance windows | partly (arch. section 5, not reviewed) | Datadog, Checkly |
| Schedule | Alert rule (N of M, for X minutes), renotify, recovery | partly (same) | Datadog |
| Triage | passed / flaky / failed, one retry in a fresh context | have | Playwright |
| Triage | Tiered retry (all, batches, one by one; other region) | missing | QA Wolf, Checkly |
| Triage | Failure category with routing and exit code | partly ("first sorting") | Momentic, mabl Auto TFA |
| Triage | Quarantine with automatic rules; circuit breaker | missing | Momentic |
| Triage | Run ordering and dependency rules | missing | QA Wolf `rules.yaml` |
| Report | Finding with expected, actual, steps, evidence | have | ours; QA Wolf bug reports |
| Report | Trace per failure; aria snapshot per step | have | Playwright trace v10 has `aria-snapshot` events |
| Report | Trace read by command line for triage | missing | Playwright `trace actions|errors|requests` |
| Report | Video with chapters and action overlay | missing | Playwright `browser_video_chapter` |
| Report | JUnit / test-management sync | missing | Momentic, QA Wolf |
| Report | Pass rate and flakiness over time | partly ("Add") | mabl, Momentic |
| CI | Hook on release | partly ("Add") | Checkly `trigger`, QA Wolf loops, Datadog CI |
| CI | Sharding | missing | Momentic |
| Parallelism | Browser pool | partly ("Add") | QA Wolf |
| Parallelism | Leased unique data per parallel run | missing | Momentic `sms.lease()`, Datadog mailbox per run |
| Secrets | Model sees names, platform types values | partly (model never writes a sign-in) | browser-use 1.0 `type_secret`, Stagehand `%var%` |
| Secrets | Redact secret values from every output and file | missing | Playwright `redactSecrets`, `redactUrlParams` |
| Secrets | Secret bound to a domain | missing | browser-use 1.0 |
| Secrets | Origin allow/block list for the browser | missing | Playwright `network.allowedOrigins` |
| Other | Accessibility scan | partly ("Add") | QA Wolf (axe-core) |
| Other | API checks beside screen checks | partly ("Add") | Datadog HTTP step, testRigor `call api` |
| Loop | Step budget, forced final answer, loop detection | missing (not specified for this bot) | Stagehand v3 `done`, browser-use 0.x |
| Loop | Keep only the newest observation in history | missing (not specified) | Stagehand v3 (1 tree, 2 screenshots) |

---

## 5. To replicate: build list

### 5.1 Tool calls to expose

Names follow the plan; changes from the plan are in bold.

| Tool | Parameters | Returns |
|---|---|---|
| `session.start` | `role`, `environment`, **`second_role?`** | `session_id`, `build`, `landing` (ok / sign_in / error), first observation, **`page` header (url, title, http_status, console_errors)** |
| `page.observe` | `scope?` (handle), `depth?`, `find?` (text or regex), **`since_last?`** | `screen`, `state`, `elements[]` up to 80 of `{handle, role, name, value, enabled, **states[], new**}`, `shown`, `total`, tables, **`modal`** (dialog or file chooser, if open), **`snapshot_id`** (full snapshot stored, not sent) |
| `page.act` | `handle`, `verb` (**click, double_click, fill, type_slowly, press, select, check, uncheck, hover, upload, drag_to**), `value?`, **`secret?`** (name; platform types the value) | `changed` (added/removed/renamed), `state`, `locator_used`, `healed`, **`settled`** (navigation / requests / timeout), **`downloads[]`**, **`modal`** |
| **`page.fill_form`** | `fields[]` of `{handle, value \| secret}` | per-field result; one settle at the end |
| **`page.dialog`** | `accept`, `text?` | resulting state |
| `page.wait` | `text?`, `text_gone?`, `state?`, `seconds?` (max 30) | `met`, `waited_ms` |
| `page.check` | `kind` (**visible, text, value, list, url, attribute, download, snapshot_template**), `handle?`, `expected`, **`soft?`** | `pass`, `actual`, `evidence_id` |
| **`page.logs`** | `kind` (console / network), `level?`, `filter?`, `index?` | rows capped with "shown X of Y"; one request in full by index |
| `nav.goto` | `state` or `flow` | where it stopped, per-step results |
| `site.outline`, `site.get` | as planned | as planned |
| `data.setup` | recipe name, **`generate?`** (pattern/date/uuid specs) | named values; cleanup registered |
| `flow.save`, `test.save` | as planned | draft |
| `test.run` | `tests`, `environment`, `role`, **`mode` (strict / heal)**, **`shard?`** | per-test `passed / flaky / failed / quarantined`, `category`, `heals[]`, trace ids |
| `diff.get` | `since` (date / build / baseline), **`run_a?`, `run_b?`** (failed versus last passing) | element and state differences; tests affected; **first diverging step** |
| `finding.report` | expected, actual, steps, evidence ids | draft |
| **`visual.check`** | `state`, `masks?` | `pass`, diff ratio, image ids (pixels never go to the model) |

Rules to copy into the tool layer:

- **Handles.** Use `aria-ref` under the hood but keep our own per-observation handle on top. Playwright keeps
  a reference alive across snapshots while role and name are unchanged; our "valid for one observation" rule
  is stricter and should stay, implemented as (observation id, ref).
- **Settle.** Port `waitForCompletion` as written (500 ms, navigation load up to 10 s, pending fetches up to
  5 s). Report which branch ended the wait.
- **Modal state.** While a dialog or chooser is open, every tool except `page.dialog` / upload returns a
  fixed error naming the tool to call.
- **Redaction.** Pass every tool result and every stored text artefact through a redactor keyed by the
  role's secret values and by named URL parameters. Note that traces and screenshots are *not* covered by
  Playwright's redactor; mask password fields before screenshots and exclude secret-typing calls' `params`
  from stored traces.
- **Loop limits** (ours to set): step budget per run; a reserved final turn that must call `finding.report`
  or `test.save`; keep only the newest observation in model history, older ones replaced by a one-line stub;
  repeat-action detection over the last 20 actions.

### 5.2 Tables and files

| Store | Fields |
|---|---|
| `element` | `element_id`, `app_id`, `screen_id`, `role`, `name`, `label`, `placeholder`, `test_id`, `text`, `landmark_path`, `nearby_text`, `css`, `xpath`, `static_attributes` (the browser-use 0.x list), `stable_hash`, `frame_path`, `pinned_attributes[]`, `last_seen_build` |
| `element_locator` | `element_id`, `kind` (testid / role_name / placeholder / label / alt / text / title / css_id / css / xpath), `selector`, `score` (Playwright's numbers), `hits`, `misses`, `last_ok_run` |
| `heal_event` | `run_id`, `step_id`, `element_id`, `failed_locator`, `used_locator`, `match_level` (exact / stable / xpath / name / attribute), `unique` (bool), `accepted_at`, `accepted_by` |
| `screen`, `state`, `transition` | as planned; add `skeleton_template` (aria YAML with regex), `noise_rules[]` |
| `test`, `test_step` | stable slug id; `fingerprint_ref`, `verb`, `value_ref` (variable or secret name), `assertion`, `soft`, `before[]` / `after[]` module refs; generated Playwright code stored beside it with the step text as a comment |
| `run`, `run_step` | `status`, `attempt`, `category`, `locator_used`, `settled`, `aria_snapshot_file`, `trace_file`, `console_errors`, `failed_requests` |
| `auth_state` | `role`, `environment`, `storage_state` (cookies, origins, IndexedDB), `captured_at`, `ttl`, encrypted |
| `quarantine` | `test_id`, `reason`, `rule`, `since`, `review_by` |
| `baseline_image` | `state_id`, `browser`, `viewport`, `os`, `masks[]`, `sha` |
| Files per run | Playwright trace zip (`trace.trace`, `trace.network`, `resources/`); one aria YAML per step; console log; downloads |

Element-model updates are written to a **pending** set during the run and promoted only if the whole run
passes (Datadog, mabl, Momentic all do this). Keep the model per environment and per release branch, with an
expiry, as Momentic does, so a feature branch cannot rewrite what production monitoring relies on.

### 5.3 The loop

1. **Explore (model in the loop).** `session.start` → observe → act → observe. The platform journals each act
   as `{title, fingerprint, verb, value, code}` (the Playwright `GeneratorJournal` idea) and updates the map.
2. **Plan (optional, model).** A plan document in the Playwright planner shape: suites, tests, steps with
   `perform` and `expect[]`, the seed (sign-in recipe) named per suite. A person can read and edit it.
3. **Keep.** `test.save` builds the step list from the journal, never from the model's memory; checks come
   only from `page.check`. Generate Playwright code from the step list.
4. **Run (no model).** Per step: try locators in score order; a fallback must match exactly one element and
   respect `pinned_attributes`; record a `heal_event`. `strict` mode (pipelines) fails instead of healing.
5. **Retry.** Failed tests once in a fresh context; still-failing ones alone, serially (QA Wolf's third
   tier), to separate load and ordering effects.
6. **Triage (model, bounded).** Inputs: the failed trace read through a trace reader, the last passing run
   of the same test, the build diff. Output one category: product change, test out of date, flaky,
   environment, test data. Route: finding / proposed test change for review / flaky list / environment
   alert. Skip triage when at least 20 tests and half the run failed (circuit breaker).
7. **Promote.** Only after a full pass: element-model updates, locator hit counts, new baselines.

### 5.4 Code to reuse instead of writing

| Need | Reuse | Licence | Note |
|---|---|---|---|
| Page text for the model, references, frames | `page.ariaSnapshot({mode:'ai', depth, boxes})`, `ariaSnapshotJSON`, `page.getByRef` | Apache-2.0 | Public API in Playwright 1.66. Use the JSON form to build our 80-element list. Check that the Python binding has the same options if the platform is Python |
| Reference to a real locator | `locator.normalize()` as used in `backend/tab.ts` | Apache-2.0 | Seen in source; not confirmed in public types at this commit |
| Whole tool backend | `playwright-core/src/tools/backend` (`BrowserBackend`) | Apache-2.0 | Could be embedded and wrapped: gives settle, modal state, redaction, code generation. Internal module, may change between releases |
| Locator candidates and scores | `injected/src/selectorGenerator.ts` | Apache-2.0 | Returns only the best selector. To get **all** candidates for a fingerprint we must copy and adapt `buildTextCandidates` / `buildNoTextCandidates` (keep the licence header) |
| Assertion templates and noise stripping | `toMatchAriaSnapshot`; `convertToBestGuessRegex` | Apache-2.0 | The regex converter is internal; small enough to port |
| Step model and code generation | `isomorphic/codegen/actions.d.ts`, `backend/codegen.ts` | Apache-2.0 | Our step list can mirror `ActionName` |
| Evidence | Playwright tracing; trace reader in `tools/trace/` | Apache-2.0 | v10 traces already hold an aria snapshot per action phase |
| Sessions | `storageState` (with IndexedDB) | Apache-2.0 | |
| Pixel comparison | `expect(page).toHaveScreenshot` with `mask` | Apache-2.0 | |
| Planner / generator / healer prompts | `playwright/src/agents/*.agent.md` | Apache-2.0 | Good starting text; our healer must propose, not edit |
| Replay match ladder, static-attribute list | browser-use 0.13 `dom/views.py` | MIT | Port the idea and the list; the code is tied to its own DOM classes |
| Variable placeholders, two-step dropdown prompt | Stagehand `extension/prompt.ts` | MIT | Prompt text reusable |
| Vision locate with XPath cache | Midscene | MIT | Only if canvas support is ever needed |
| Run-to-code caching | Skyvern | **AGPL-3.0** | Ideas only; do not copy |

---

## 6. Not obtained or not verified

- **Nothing was executed.** Every statement about behaviour is from reading code. In particular "snapshots
  after actions are written to a file and only linked in the reply" (2.1 d) should be confirmed by running
  Playwright MCP 0.0.86 once.
- **`@playwright/mcp` 0.0.86 pins `playwright-core 1.66.0-alpha-2026-11-18`**; I read `main` at `2cfa0bc`
  (2026-12-04). Tool names or parameters may differ slightly between the two.
- **Playwright Python binding**: not checked for `mode='ai'`, `get_by_ref`, `aria_snapshot_json`.
- **Stagehand v3** was read as compiled JavaScript from npm, not TypeScript source. The v3 `verifier/`
  directory and both `extractService`/`observeService` in v4 were only skimmed. The v4 server-side cache key
  algorithm is on Browserbase's servers and is not in the repository.
- **browser-use 0.13.14**: the message manager, the DOM serializer internals and the 6,800-line `beta/`
  service were not read; the element-matching ladder is from the enum and hash functions, not from a full
  read of `rerun_history`.
- **Midscene and Skyvern** were read only for caching. Their prompts, planners and action lists were not
  reviewed. Skyvern line numbers quoted from its own `CLAUDE.md` were not checked against the code.
- **Magnitude, Shortest, LaVague**: not read.
- **mabl**: help centre returned 403 and 404; everything in its entry is from search snippets. Storage
  format, visual baselines, schedules, credentials and test data were not obtained.
- **Reflect**: docs URL redirected to a 404; search snippets only.
- **Octomind**: `octomind.dev` is outside this session's allowed network; its status (active or wound down
  in May 2026) is unconfirmed.
- **QA Wolf and testRigor**: only the first 100,000 characters of each long page were read. QA Wolf secrets
  handling and visual assertions, and testRigor self-healing, scheduling and CI, are not covered.
- **Momentic**: the step cache's stored field names are not published; scheduling of repository tests is
  not documented in the pages read; failure categories other than `BUG` are set in its dashboard.
- **Checkly**: alerting, traces and root-cause pages were listed from the index but not opened.
- **Our plan**: only architecture section 2 and toolkit sections 5 and 18.1 were read. Checklist rows on
  scheduling and alerting may already be answered in architecture section 5.
