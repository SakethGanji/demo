# Trial run: Sonnet agents playing the two bots

Seven agents each played one bot for one request, with only `PLAYBOOKS.md` and stand-ins for the
tools (a read-only query tool, Python, a page-outline tool, browser scripts, a notes folder as the
attached context). The databases and websites were made up for the trial, with problems planted in
them. One run per case; a feel for the thinking loop, not a measurement.

| Run | Request | Planted problem found | Steps |
|---|---|---|---|
| analyst-small (5 tables, new) | How many payments failed yesterday, is that normal | Yes, but the reply led with the literal reading ("normal") | 8 |
| analyst-big-new (160 tables, new) | Why did failed payments jump this week, is it still going on | Yes: one batch, over | 7 |
| analyst-big-attached (notes attached) | Failed value by segment this week; who was hit hardest by "that batch thing" | Yes; used the notes, converted currencies, showed both readings | 7 |
| tester-small (5 screens, new) | Check the payment limit of 5,000 | Yes, plus zero and negative amounts | 5 |
| tester-big-new (about 90 pages, new) | Same, for domestic payments | Yes | 8 |
| tester-big-attached (map attached) | Re-check the limit; confirm the disputes filter | Both, exactly | 10 |
| tester-big-explore (long job, new) | Health check of every module, both roles | 2 of the 3 reachable planted problems, plus 2 that were not planted | 15 |

What went wrong: one literal reading; one number added by hand; no tester reproduced a failure
before calling it a defect; the long job did not test the payment limit; test data could not be
cleaned up (the application has no delete).

Where the practice ground was too easy: the right table and the right screen were found on the
first try each time, so size was not really tested.

Each file here holds one run's reply, its own debrief and its step log.
