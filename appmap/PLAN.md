# appmap: end-to-end plan

## 1. Goal

A tool that drives an application's screens, records what each action does underneath, and stores it as a graph:

`screen → action → screen`, with each action tagged with `process / file / network / database effects`.

Two uses, in this order:

1. **Reverse engineering and containerizing** applications: what the app does, what it depends on, and whether the containerized version behaves the same.
2. **Customer service assistance** (later): which flows exist and which ones agents actually use.

It is not a voice assistant, and it does not replace customer service agents by clicking through screens.

## 2. Constraints to accept up front

- **Windows containers do not run GUI apps.** [Microsoft excludes apps that need a desktop](https://learn.microsoft.com/en-us/virtualization/windowscontainers/quick-start/lift-shift-to-containers). A Windows desktop app stays in a VM, has its non-GUI parts split out into containers, or possibly runs under Wine in a Linux container (works per app, so test each one).
- **Linux GUI apps can run in containers** with a virtual X display and VNC/noVNC.
- **The graph is never complete.** It misses flows behind particular data or roles, batch jobs and scheduled tasks.
- **The screen shows only the front end.** Dependencies come from tracing and code analysis, not from the graph of screens.
- **Some apps expose only pixels:** custom-drawn or canvas UIs, Citrix or remote desktop, Java without Access Bridge. These need a vision fallback or are out of scope.
- **Windows UI automation needs an active, unlocked desktop** ([pywinauto notes](https://pywinauto.readthedocs.io/en/latest/remote_execution.html)).
- **You must be allowed** to reverse engineer each target app.

## 3. Architecture

```
 human recorder ─┐
                 ├─> Driver ──> app under test (disposable VM or sandbox)
 crawler ────────┘     │              │
                       │              └─> Tracer (process, file, network)
                       v                        │
                 screen identity                │
                       └────────> Graph <───────┘
                                    │
          dependency report · container advice · replay tests · agent assist
```

| Part | Job | Notes |
|---|---|---|
| Driver | Read the UI tree, click, type, screenshot | One per platform. Nothing above it is OS specific |
| Screen identity | Decide whether a screen is new | Two customer records must be one screen |
| Explorer | Pick untried actions, reset and replay | Ordinary code. A model is optional, for naming and picking inputs |
| Safety | Decide what may be clicked | Runs before every action |
| Tracer | Attribute effects to the action that caused them | Per action, with background noise filtered |
| Graph store | Screens, actions, effects | SQLite first, no graph database |

### Drivers

| Platform | Choice | Status |
|---|---|---|
| Linux | AT-SPI (own driver) | Prototype built in this folder |
| Windows | [cua driver](https://github.com/trycua/cua), or UI Automation via [pywinauto](https://github.com/pywinauto/pywinauto) | **Not built, not tested** |
| macOS | cua driver (Accessibility API) | Not tested |
| Web | [Playwright](https://playwright.dev/) | Not built |

## 4. What we take from each project

"Take" means port the idea unless it says copy or depend. Based on reading selected code, not on running it.

| Project | Take | Skip | Licence |
|---|---|---|---|
| [cua](https://github.com/trycua/cua) | Depend on the driver (pinned); trajectory recording format; stale-element tokens | Spaces, bench, `som`, `cua-perception` | Driver MIT. Some parts FSL-1.1-MIT; `som` and the perception detector AGPL-3.0. **Telemetry on by default**: set `CUA_TELEMETRY=0` |
| [Crawljax](https://github.com/crawljax/crawljax) | Crawl loop, state graph, replay with verification, pluggable screen equality | Java code base, DOM-specific parts | Apache-2.0, but `stateabstractions/dom/RTED` is AGPL and `PerceptualImageDifferencing` carries a GPL notice: do not copy either |
| [Freefall](https://github.com/walidboulanouar/freefall) | Windows and Linux element readers (fallback); numbered elements; re-check target before acting | Voice, brain loop, UI | MIT |
| [pywinauto](https://github.com/pywinauto/pywinauto) | Optional dependency for WPF/Qt where the tree is too thin. It injects into the app, so opt-in only | — | BSD-3 |
| [UFO](https://github.com/microsoft/UFO) | Bulk UI Automation caching; tree diff | The agent framework | MIT |
| [AppAgent](https://github.com/TencentQQGYLab/AppAgent) | Model checks each action's result and writes element notes; learning from demonstrations | Android control; its `shell=True` command building | MIT |
| [browser-use](https://github.com/browser-use/browser-use) | Compact tree summaries; waiting for the UI to settle | As a crawler. **Telemetry on by default** | MIT |
| [opensky](https://github.com/saadkamal/opensky) | Risky-button word lists (`app/controls/cost.js`) | Voice, app UI | MIT |

Keep the copyright notice with anything copied. Dependency licences have not been audited.

## 5. Data model

- **Screen:** fingerprint, title, window kind (main or dialog), elements (role, name, state, position in tree), screenshot, first seen.
- **Action:** from screen, element, verb (click or type), input used, to screen, status (`ok`, `blocked`, `failed`, `noop`), source (crawler or human).
- **Effect:** action, kind (`exec`, `file_write`, `file_delete`, `connect`; later `file_read`, `registry`, `db_query`), target.
- **Flow:** a named, ordered list of actions (from recordings or picked from the graph).

Record **observed** facts separately from anything a model **guessed** (names, summaries).

Screen fingerprint, first version: hash of roles, names and structure, ignoring typed values and digits, and collapsing repeated rows in lists and tables. Later, if needed: similarity threshold on the tree or the screenshot.

## 6. Safety

- Run the app in a disposable VM or sandbox with **fake data and test accounts**.
- **Block outside network** except an explicit allow list.
The items below are the target. The prototype only skips risky names (no approval step, no dialog cancelling, no network blocking).

- **Deny by default** on risky labels (delete, remove, pay, send, buy, sign out, quit). Log them as `blocked` edges so a person can approve specific ones.
- **Cancel** unexpected dialogs; never auto-accept them.
- Cap screens, actions and run time.
- Reset from a clean state before replaying a path; verify each step lands on the expected screen.
- Label lists are a guard, not a guarantee. An icon-only or oddly named button can still do damage, which is why the VM is the real protection.
- Traces and screenshots can hold secrets and customer data. Mask them, restrict access, and do not send them to a hosted model without approval.

## 7. Phases

Each phase has an exit test and a stop rule. The thresholds are suggestions.

Status: phase 0 is done. Parts of phases 2, 3 and 5 exist in basic form (guided
recording, merged maps, flow replay, draft container), tried on the test app
only. Phase 1, on a real app of yours, has not happened.

| Phase | Work | Done when | Stop or change course if |
|---|---|---|---|
| 0. Core prototype | Linux driver, explorer, graph, tracer against a small demo app | It finds the demo app's known screens, never presses the blocked ones, and links effects to the right actions | The same screen keeps splitting into many nodes |
| 1. Feasibility on a real app | Run the driver on your app; inventory what could be containerized | Most controls you use are readable by role and name | It yields only pixels, or nothing is worth containerizing |
| 2. Recorder | You use the app by hand; capture screens, actions, traces | Five known flows replay from the recording | Effects cannot be attributed to actions |
| 3. Graph and matching | Merge several recordings | The same flow recorded twice merges into one path | Merging needs constant hand-fixing |
| 4. Crawler at scale | Automatic exploration with VM snapshot reset | Finds at least 14 of 20 flows you listed; two runs agree | It finds nothing your recordings did not |
| 5. Outputs | Dependency report, container advice, before-and-after tests | A containerized part passes the replay tests | — |
| 6. Agent assist (optional) | Overlay real agent sessions on the graph | Recorded flows cover a large share of requests | Your APIs, logs and docs already answer it |

If containerization is the only goal, phases 1, 2 and 5 plus code analysis may be enough. The crawler earns its place when you also need the flow knowledge.

## 8. Containerization outputs

Per application:

- **Dependency manifest:** processes started, files and directories written, network endpoints, config files, later registry keys and databases.
- **State to persist:** which written paths need a volume.
- **Classification:**
  1. Headless or service part → container.
  2. Linux GUI → container with X11 and noVNC.
  3. Simple Win32 → try Wine.
  4. Otherwise → Windows VM, or refactor.
- **Parity tests:** replay recorded flows on the original and the containerized version and compare screens and effects.

Capture tools: `strace` or eBPF on Linux (inside Docker the [default seccomp profile blocks tracing](https://docs.docker.com/engine/security/seccomp/), so trace from the host or a VM); [Procmon](https://learn.microsoft.com/en-us/sysinternals/downloads/procmon) or ETW on Windows; [mitmproxy](https://docs.mitmproxy.org/stable/concepts/modes/) for HTTP traffic (certificate pinning and other protocols limit it).

Static analysis complements tracing: tracing sees only the paths that ran. [Konveyor](https://github.com/konveyor/analyzer-lsp) covers some languages. [Azure app containerization](https://learn.microsoft.com/en-us/azure/migrate/tutorial-app-containerization-aspnet-app-service) covers ASP.NET and Java web apps only. [AWS App2Container](https://docs.aws.amazon.com/app2container/latest/UserGuide/supported-applications.html) is closed to new customers. None of these turns a desktop GUI app into a container.

## 9. Customer service use (later)

- Crawling shows what agents **can** do. Recordings of real sessions show what they **do**.
- Start with suggestions and reply drafts; a person approves anything involving money or accounts.
- Automate through the backend APIs, not by clicking.
- Recording staff needs notice and possibly consent; mask customer data.

## 10. Risks

| Risk | Effect | Response |
|---|---|---|
| Screen matching is wrong | Graph is useless | Test early (phase 0 and 3); keep equality pluggable |
| App exposes a poor UI tree | Crawler is blind | Phase 1 check; vision fallback; else drop that app |
| Effects attributed to the wrong action | Wrong dependency report | Settle before marking; re-run and compare |
| Crawler does damage | Data loss or real transactions | VM, fake data, no network, deny list |
| Target state persists between runs | Replay fails | Snapshot restore, not just restart |
| Privacy | Leaked customer data | Masking, local storage, approval for hosted models |

## 11. Open questions for you

1. Which OS do the target apps run on: Windows, Linux, macOS?
2. What are they built with (.NET WinForms or WPF, Java, Qt, Electron, something older)?
3. Do you have the source code?
4. Can one app run in a VM with fake data?
5. Is containerization or customer service the first priority?
