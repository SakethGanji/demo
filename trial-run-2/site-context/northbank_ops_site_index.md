Northbank Ops test site: index of modules and screens (start here)
[noticed]
App: http://127.0.0.1:8102/ (banner says TEST environment). Sign in = cookie `role` = maker or checker (or link /role?set=maker|checker). No login page.
Top menu (same on every page): Accounts, Cards, Loans, Customers, Reports, Compliance, Admin, Treasury, Payments. Each module page /<module> is just a list of links to its screens.
Screens (all reachable by both roles; 10 module pages + 27 screens, 91 pages counting new/settings):
- Accounts /accounts: current-accounts, savings, statements
- Cards /cards: debit-cards, credit-cards, disputes (disputes has a filter bug, see screen_disputes_open_filter_bug)
- Loans /loans: applications, repayments, collateral
- Customers /customers: profiles, onboarding, documents
- Reports /reports: statements, regulatory, usage
- Compliance /compliance: screening, alerts, cases
- Admin /admin: users, risk, settings
- Treasury /treasury: positions, rates, deals
- Payments /payments: domestic, international, standing-orders, approvals (special, see screen_payments_special)
Address pattern: /<module>/<screen> = list; /<module>/<screen>/new = new-entry form; /<module>/<screen>/settings = settings form. See screen_generic_list_new_settings.
Helpers: scripts/crawl_all_pages.js (list every page as a role), scripts/filter_all_lists.js (check Status filter on every list), scripts/open_as_role.js (open a page as a role, print outline).
Not reachable / odd: /payments/international/settings and /payments/standing-orders/settings return 404 although the list pages show a "Settings" link.
Not exercised: every form submit (Save, Submit payment). Nothing was created or changed.
Update 2026-12-12 (t2): Save/Submit now exercised. See screen_admin_settings_does_not_save, screen_payments_domestic_limit, scripts_release_tests_how_to_rerun. Kept tests in scripts/: disputes_filter_test.js, settings_save_all.js, domestic_limit_test.js, run_all_release_tests.sh.
Update 2026-12-12 (t3, after release): re-run of all kept tests. Fixed: disputes Open filter, domestic zero/negative. Still broken: admin/settings/settings not saving, domestic limit 5000.01-5001. New: loans/applications Pending = 0 rows. Inventory unchanged (91 pages). New script scripts/release_extra_probes.js. See scripts_release_tests_how_to_rerun.
