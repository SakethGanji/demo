# Lite: final verdict (DRAFT for owner review)

Date 2026-12-29. Evidence: docs/EVIDENCE-SUMMARY.md, KNOWN-LIMITS.md, SECURITY-DESIGN.md, SIZE-AUDIT.md and the validation reports they cite. Nothing here is a certification.

## In one paragraph

Lite is a working, owned tool (79 tools, about 12,700 Python lines) that recovered about 93% of planted facts on two synthetic bank mocks and tied REA on a fresh held-out set (validation/50, 52, 54). It is good enough for a **controlled pilot on approved non-production applications**. It is **not** safe to use on real customer data, because its secret masking is best effort and every tool output goes to the model host.

## Recommendation by scenario

**(a) Pilot on approved non-production apps, inside the bank boundary, with model hosting inside the boundary: GO, with conditions.**
- Model host in the boundary, or a human or gateway reviews everything that leaves it.
- `LITE_ALLOWED_ROOTS` set; `mask_policy=strict` for anything sensitive; `cache_purge` at engagement end; one `LITE_HOME` per engagement on an access-controlled disk (SECURITY-DESIGN 5b, 10).
- Agent host with no shell, network or email in the analysis session; read-only access to the artifacts and one work directory (validation/74 recommendations).
- Linux analysis host. Human review of every specification and every rewrite; golden tests built by hand, since Lite has no verification tool.
- Treat results as 90%-ish recall, not complete: expect manual reads for web, PL/SQL bodies and installers.

**(b) Use with external (public cloud) model hosting: NOT RECOMMENDED** unless the output channel is reviewed. Masking leaked 30 of 90 and 48 of 193 test secrets in standard mode and an owner-relayed strict measurement reached 0 of 90 and 4 of 193 (validation/70, 72, 73; strict figures unverified from the repo and optimistic). Any leak goes straight to the external model.

**(c) Production use on real customer data: NO.** No guarantee on masking, no injection guarantee, no real bank app tested, no audit log, no signed evidence (not requested).

## What I need from you

1. Estate inventory: technologies and rough counts (how much is COBOL/mainframe, Java EE, .NET, native, Oracle/T-SQL, scripts, Inno/InstallShield installers). Mainframe is out of scope today.
2. Two or three pilot applications approved for analysis, with their delivered artifacts only.
3. Analysis host OS (Lite supports Linux only) and where the model runs.
4. Conversion target language (the runs assumed Python 3).
5. Decision on the size target (see below) and whether REA stays as an optional external tool.

## Next steps, in priority order

1. Run Lite on one real approved legacy application and score it with an independent reviewer.
2. Measure strict-mode masking on a corpus not used to design it, and test native decompile masking on real binaries.
3. Reviewed output channel or in-boundary model; enforce host controls from the red team.
4. Close the nested-archive and Inno/InstallShield gaps (Inno file list is not decoded).
5. Windows analysis host support (design note only today).
6. Mainframe / COBOL track (not started).
7. Behavioural verification and process capture (32 parity-matrix tools unbuilt), or adopt REA for those.
8. CI, dependency lockfile, supply-chain checks.

## Honest caveats

- **Synthetic evidence.** Mocks, held-out sets and the corpus are synthetic or public open source; no real bank app was tested.
- **Size over target.** 12,729 Python plus 1,143 Node lines against 9,000 (+41% / +54%); the target is not reachable without dropping core capability (SIZE-AUDIT 4). Smaller than REA's roughly 905,000 lines, but not "lite" by the original number.
- **Masking is not a guarantee.** Each difftest slice found new leak forms; the label on every response says so.
- **Tests mostly agent-written.** Builders, test authors and scorers were separate agents, but all were agents of the same project; no outside party has reviewed Lite. Strict mode was tuned on files later used to measure it.
- **Later rounds not re-run end to end.** No conversion run after fix round 3.
- Some figures (vectors 163/163 and 178/178; strict-mode leak numbers) were relayed by the project owner and are not in the validation reports I read.
