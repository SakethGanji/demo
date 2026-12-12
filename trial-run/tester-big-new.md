# tester-big-new

## Reply
The 5,000 limit does not work on domestic payments as a maker. I assumed the limit is per payment, in EUR, with 5,000 itself allowed.

- 4,999.99 and 5,000: accepted ("Payment submitted for approval"). This is correct.
- 5,000.01 and 5,001: also accepted and queued as "Pending approval". I expected a rejection.
- Other amounts that should probably be refused were also accepted: 0, -1, "5,000" and 1.234.
- Empty and "abc" are refused with proper messages.

I did not press Approve as the checker, so I don't know if the limit is enforced at that stage. I also did not look for a limit setting elsewhere, for example in Admin. I created 8 test payments (IDs 1-8) and found no way to delete them. They are sitting in the approvals queue.

## Debrief
Debrief
Steps: about 7 tool calls (read brief, 4 observe calls, one Playwright script of 10 cases, notes).
Finding the screen: Home -> Payments -> Domestic -> New payment; first try, no search needed (notebook was empty).
Easy: small text outline, obvious menu names, form with two fields.
Struggles: my script had a stray fill line (harmless, swallowed by catch). Submit stays on the same address, so I read the message text; a saved value was read back via the list page.
Unsure: the actual business rule (per payment, EUR, inclusive of 5,000, maker only); whether the limit lives at the approve step or in Admin. I assumed the sensible reading and reported it unconfirmed. No cleanup possible; no delete control seen. I did not press Approve (it would change state and is outside the request).
Playbook: "under, at and over a limit" and "say what you will press" helped. Missing: guidance on cleanup when no delete exists, and whether to press the checker's Approve to follow a payment through.
Saved to context/big_site: 5 screen notes, 1 module note, 1 test note.

## Steps
```
1 | Bash | read brief, start | => ok
1 | Bash | observe home as maker
2 | observe | payments module => 
3 | observe | domestic => 
4 | observe | new payment form => 
5 | playwright | submit 10 amounts (4999.99,5000,5000.01,0,-1,abc,empty,5,000) as maker; ~9 payments pressed => 
6 | observe | approvals queue as checker, and maker => 
7 | Bash | write notes, reply, debrief =>
```
