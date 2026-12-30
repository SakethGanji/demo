# 93 - P3 trial 1 preparation (Tryton accounting slice)

Subject: Tryton 8.2 from PyPI sdists/wheels only (trytond 8.2.6, account 8.2.3, account_invoice 8.2.0, currency 8.2.0, company 8.2.1, party 8.2.3, account_product 8.2.0). Downloads: 2.1 MB; venv + DB 66 MB. No GitHub access used.

Layout (outside repo): /home/user/eval/trial1/{dl,src,orig,cases,BRIEF.md}.
- Original: orig/venv (Python 3.13), orig/db/trial.sqlite (modules installed with trytond-admin, SQLite, no network), orig/driver.py (128 lines, JSONL stdin to JSONL stdout; each request runs in a rolled-back transaction with synthetic currencies, company, accounts and taxes created on the fly).
- Source size (all 7 packages): about 105.6K Python lines incl. tests, 23.9K XML, 5.5K .rst scenarios; non-test Python about 62.8K.
- Slice (2,725 lines): currency.py 455, payment_term.py 324, tax.py 1946 (only Tax compute methods and TaxableMixin are in scope; tax codes/rules/templates are not).
- Operations: currency.round/is_zero/compute, payment_term.compute, tax.compute/reverse_compute, invoice.totals (tax rounding per document or line with remainder compensation).
- Cases: cases/cases.jsonl, 241 cases {id, request, expected, flaky} from cases/gen_cases.py (seeded). Groups: round 68, pterm 53, tax 50, inv 34, conv 21, rtax 10, iszero 5. Boundaries: half cases across modes, 0.05/0.5/1/100 increments, negatives, zero, leap/month-end dates, multi-currency, fixed/percent/percent_on_total/remainder terms, tax validity edges, tax-included reverse compute, nested taxes, update_unit_price. 5 error cases (RateError, PaymentTermComputeError).
- Determinism: each case run twice: 0 flaky.

Problems / notes
- Driver patches Transaction.lock_table (sqlite single writer) and creates DB rows only as scaffolding; month/weekday relativedelta fields need DB lookups.
- Coverage of the original by cases not measured yet (coverage.py run pending). The invoice.totals op exercises TaxableMixin only, not the Invoice model (invoice.py not in slice).
- Disk is tight: 8.4 GB free on /home.
- Admin password file orig/passfile contains a synthetic local value, outside the repo.
