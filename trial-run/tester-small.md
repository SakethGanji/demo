# tester-small

## Reply
The limit does not work. As a maker I could submit 5,000.01 and 5,001, and both were accepted ("Payment submitted for approval") and appear in the Payments list as Pending approval. No error showed.

What I checked on New payment, as maker:
- 4,999.99 and 5,000: accepted (correct).
- 5,000.01 and 5,001: accepted (should be rejected, since the Limits and Help pages both say 5,000 per payment).
- 0 and -5 were also accepted. I assumed those should be refused, but that is my guess, not a stated rule.
- Text and empty amount are rejected with sensible messages.
- A checker sending 20,000 was accepted, which is fine (checker limit is 50,000).

I created 7 test payments (beneficiaries starting "TestBene-") and could not delete them; the app has no delete. I did not test amounts over 50,000 for a checker. I did not test whether the limit is applied later, at approval.

## Debrief
Steps: about 5 tool calls (read brief, observe home, observe five pages in one loop, one test script, write notes).
Finding the screen: the home menu listed everything; /payments/new was obvious on the first try. /limits and /help gave the expected rule, so no guessing needed.
Easy: small app, labels worked with getByLabel, nothing hidden.
Wasted: the first line of t.js had a wrong require path I patched with sed; minor. I batched pages in one loop to save steps, so steps.log is coarser than "one line per tool call".
Unsure: whether 0 and negative amounts should be rejected (guessed yes, reported as unconfirmed); whether the limit is meant to be enforced at submit or later at approval; the checker approvals page was not opened as checker, and I did not run the approval flow.
Playbook: "under, at and over" a limit and "say what you pressed" fit well; "clean up" could not be done (no delete), I said so. Missing: guidance on how many junk records are acceptable to leave behind in a shared test system.
Saved to context/small_site: 6 screen notes (home, payments list, new payment, limits, help, approvals) and 1 test note.

## Steps
```
1 | bash | read brief, playbooks
2 | observe | maker home
3 | script | submit amounts under/at/over limit as maker, then checker 20000
3 => 8 maker cases + 1 checker; limit not enforced, no errors
```
