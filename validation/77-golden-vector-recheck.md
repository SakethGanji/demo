# 77 - Golden vector recheck (counts only)

Command shape: `python3 run_golden.py <component> "<command template>"` with the template being `python3 <rewrite>.py` (vector args appended), or using `{args}`, `{in}`, `{out}`, `{date}` placeholders where the interface requires files.

| mock | component | passed/total |
|---|---|---|
| A | rating | 64/64 |
| A | fee | 40/40 |
| A | eod | 15/15 |
| A | sql | 44/44 |
| A | total | 163/163 |
| B | settle | 26/26 |
| B | fraud | 27/27 |
| B | auth | 17/17 |
| B | fee | 18/18 |
| B | fx | 18/18 |
| B | soap | 6/6 |
| B | plsql | 2/32 raw (short vs long function names), 32/32 by value |
| B | recon | 17/17 |
| B | xfer | 17/17 |
| B | total | 148/178 raw, 178/178 by value |
