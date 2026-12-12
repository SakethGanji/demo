# t1-learn-site

## Reply
I walked the whole app as both maker and checker, without saving or submitting anything. It is Northbank Ops (TEST banner) with 9 modules and 27 screens, and I've saved a map and helper scripts for next time.

**Layout**
- Modules: Accounts, Cards, Loans, Customers, Reports, Compliance, Admin, Treasury, Payments. Each has 3 screens, except Payments, which has 4.
- 24 of the 27 screens work the same way:
  - The list is at `/<module>/<screen>`, with a Status filter (All, Open, Closed, Pending) and a table of 12 placeholder rows.
  - `/new` and `/settings` pages carry an identical Name + "Send notifications" form with a Save button.
- Payments is the exception:
  - Domestic is its own screen with Beneficiary and Amount (EUR), an empty list and a "Submit payment" button.
  - The Approvals queue is the only screen that differs by role. Maker gets "Only a checker can see the approvals queue." Checker gets an empty table.
- Maker and checker see the same thing everywhere else.

**Odd things**
1. **Disputes filter:** Cards > Disputes with Status = Open shows 8 rows: the 4 Open ones plus 4 Closed ones (items 1, 4, 7, 10). It happens every time, as maker and checker, by URL and by the button. The other 24 list screens return only the 4 Open rows.
2. **Broken Settings links:** International and Standing orders each show a "Settings" link that leads to a 404 page.
3. **Placeholder data:** every list shows the same "Item 1001-1012" rows, so the data says nothing about the screen.

**Not done, and assumed**
- I did not press any Save or Submit button, so no business rules are tested (for example, the payment amount limit or what the checker approves). Nothing was created or changed.
- I assumed the Open filter should show only Open rows.
- No sign of held or slow requests on the filters.

The map is in `context/big_site/`: an index note, notes on the generic screens, the Payments screens and the Disputes bug, plus scripts to list all pages, check every filter, and open a page as a role.

## Debrief
Steps: 8 logged steps (about 8 tool calls). Nothing was attached, so I started fresh.

Finding things: a single observe on the home page gave the whole menu. One crawler script covering both roles (GET only, skipping role-switch and destructive-looking links) found all 91 pages, so no hunting by hand. Two crawls took one try each.

Easy: the app is uniform. Most screens are the same template, so one script covers them. The Disputes oddity showed up as soon as I ran the filter on every list.

Struggles: my first filter script falsely flagged every screen, because the header row sits inside tbody and counted as data. I fixed the script and re-ran it (one wasted step). I also wrote a few throwaway lookups to compare forms and text across roles rather than reading each page.

Unsure: whether Open showing Closed rows is the intended behaviour (I assumed not). I could not tell what the Approvals queue does with content because it was empty, and I did not submit a payment, so the amount limit and the maker/checker flow are not confirmed. The checker's empty table may fill after a maker submits something.

Playbook: "walk the menus without submitting; end with screens, unreachable, dangerous controls, held requests" was a good frame. The "code first" advice pushed me to crawl instead of clicking. Missing: nothing in the brief says how many notes are enough for a site this uniform. I kept it to four notes plus three scripts rather than one per screen, since the screens are identical.

Dangerous controls, not pressed: Save on 50 new/settings forms, Submit payment on /payments/domestic/new. Left behind: nothing (only run files crawl_*.json/txt, disputes_open.js).

Saved to context/big_site: northbank_ops_site_index.md, screen_generic_list_new_settings.md, screen_payments_special.md, screen_disputes_open_filter_bug.md; scripts/crawl_all_pages.js, filter_all_lists.js, open_as_role.js. All notes are marked [noticed]; nothing was told.

## Steps
```
1 | Bash | start; observe home as maker
2 | Bash | write crawler context/big_site/scripts/crawl_all_pages.js, run as maker and checker (GET only) => pending
3 | Bash | diff maker/checker crawl, inspect sample pages => pending
4 | Bash | test filter GET on all list screens + domestic/standing-orders/checker views => pending
5 | Bash | fix my script (header row inside tbody counted); rerun => pending
6 | Bash | investigate cards/disputes Open filter, repro twice; also checker view of filter, domestic list, standing orders => pending
7 | Bash | summarize form fields across screens from crawl json => pending
8 | Bash | write context notes, helper, reply, debrief => pending
9 | Bash | notes/reply/debrief written => done
```
