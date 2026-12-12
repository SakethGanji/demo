# Second trial: flexible, efficient, learns

Six more Sonnet agents played the bots with the updated playbook. Same practice ground as the first
trial (made-up data, problems planted, one run per case). Two chains, each notebook starting from
what the last one left in the attached context.

## Data analyst (hostile 162-table database)

| Notebook | Request | Result | Steps |
|---|---|---|---|
| a1-flexible | A quick picture of customers for a slide, with a chart | Short, pasteable answer and a chart; found the customer table from earlier notes | 6 |
| a2-taught | "Was Friday worse than a normal Friday?" then, mid-job, the team's standing rule for "failed" | Changed course, said "Noted", saved the rule as told, kept its query | 5 |
| a3-remembers | "how many failed on thursday?" in a new notebook | Applied the team's rule untold, re-ran the kept script unchanged, checked a second way | 4 |

## UI tester (91-page application)

| Notebook | Request | Result | Steps |
|---|---|---|---|
| t1-learn-site | Get to know the application, do not test everything | Crawled all pages by script as both roles, pressed nothing, wrote 4 notes and 3 helpers, flagged 3 oddities | 8 |
| t2-use-map | Check a reported settings bug everywhere; set up re-runnable release tests; a standing rule for the payment limit | Found every screen from the map, reused the helper, built 3 kept tests with one command to run them, pinned the limit bug to the exact boundary | 10 |
| t3-rerun-after-release | After a new build (2 bugs fixed, 2 left, 1 new, none announced): what changed? | Re-ran every kept script unchanged; reported all five correctly: 2 fixed, 2 still broken, 1 new | 9 |

What was weak: tests leave test data behind and do not restore what they change; one analyst did
not keep its code; all bot-written notes stay unapproved because nobody was there to approve them;
step logs were patchy.

`site-context/` and `bank-context/` are the notes and kept scripts the bots wrote, as they stood at
the end.
