# tester-big-explore

## Reply
Not release-clean: I found 4 real defects; everything else I checked passed.

Checked: all 9 modules, 91 pages, both roles (maker and checker). Every screen loads, with no console errors, except as listed below.

Broken:
1. Every "New entry" form (all 26 list screens, both roles) says "Saved." but the entry never shows up in the list. Also: an empty name is accepted, and "Back" after saving leads back to the form, not the list.
2. Cards > Disputes: filter "Open" also returns Closed rows (8 rows instead of 4). Closed and Pending are right.
3. Admin > Settings: the settings form says "Saved." but reloads empty. Same form works on every other screen.
4. Payments > International and Standing orders: the "Settings" link goes to a 404 page.

Worked: all other filters (each status, counts match, selection kept), settings forms on the other screens (keep text with quotes, tags, accents, and checkbox on/off), domestic payment form (empty beneficiary and a non-number are refused; a valid one saves and appears as Pending approval), and the maker/checker split on the approvals queue.

Unsure: a payment of -5 is accepted. I don't know your rule, so I didn't call it a defect. Please confirm.
Not done: I did not press Approve. My test data stays (no delete in the app): about 78 settings saves, 52 new entries, and 2 payments (ids 13, 14, "QA Bene ...").

## Debrief
Debrief (out of character)
Steps: about 14 logged tool calls. No notebook attached, started fresh; no searching needed.
Finding the screens: home menu showed the 9 modules; one BFS crawl script (GET only) found all 91 pages per role in one run. All screens were built from one template (list with status filter, /new, /settings), so one mass script covered 26 screens x 2 roles.
Easy: the uniform template; scripting.
Wasted: first crawl failed on a Playwright module path; first probe used the wrong submit selector; my mass script counted the header row as a data row, producing a flood of false "count text" findings that I had to recognise as my own script error (the header is a tr in tbody, no thead). Also the Back link check expected the list; the page really links to /new, so I counted that as a defect on the judgement it is a bug.
Unsure: whether new entries are meant to show in the list (maybe stored elsewhere; I found nowhere). Whether negative payment is allowed. Rows 9-12 "Retest Ltd" in domestic payments predate me.
Playbook: "say before pressing" and "clean up" were useful; there is no delete in the app so cleanup was impossible. A hint to count rows carefully was missing. Not tested: approvals Approve, double submit, back button, refresh resubmission, unauthorised direct URLs for maker (admin open to both roles; unknown whether intended).
Saved: 6 module-level notes (9 modules), 5 screen notes, 1 work note in context/.

## Steps
```
1 | Bash | read brief, set up folder => ok
2 | Bash | observe home maker
3 | Bash | write crawl.js: BFS GET links per role, record status/title/errors/forms/filters
4 | Bash | run crawl.js (fixed require)
5 | Bash | summarize crawl.json
6 | Bash | observe domestic, approvals, one generic list, new/settings (maker)
7 | Bash | observe approvals/domestic as checker
8 | Bash | probe one screen: filter, settings save+reload, new save (pressing Save once on accounts/savings settings, New once)
9 | Bash | rerun probe w/ fixed selector
10 | Bash | mass test: filters, settings save/readback (both checkbox states), new save + appears in list, Back link; maker and checker. Presses: ~33 settings saves x2 states, ~33 new submits per role
11 | Bash | summarize mass.out by category
12 | Bash | verify suspects by hand: disputes filter, admin/settings save, new entry in list, Back link, row counting
13 | Bash | summarize remaining categories; payment form tests (4 submits as maker: valid 100, empty, abc, -5) + read back
14 | Bash | write context notes, reply.md, debrief.md, tick plan
```
