# 81 - Power evaluation: Lite vs REA (repo-safe summary)

Date 2026-12-29. Independent audit, read-only: no code changed, no analysis run. Full text: `docs/POWER-EVALUATION.md`. Data: `docs/parity-matrix-final.tsv` (293 REA tools, status, evidence level, citation, bank relevance; plus Lite-only tools). No corpus or answer-key content was read.

## Findings

1. REA production code: 904,940 lines (`src/**/*.ts|tsx` excluding tests and fixtures). Relevant to a non-mainframe bank estate: about 330,000 lines (range 250,000-420,000), about 36%. The rest is Apple, Android, firmware, games, other disassembler adapters, exotic formats, multi-client setup. 153 of 293 REA tools (52%) are not applicable to a bank.
2. Lite is 13,872 lines (1.5% by lines, 2.9% by bytes), about 4% of REA's relevant core. This is not a like-for-like comparison: Lite is narrower, leans on external engines (Ghidra, ilspycmd, Vineflower, 7-Zip) as REA does, and has fewer tests per line.
3. Of the 148 non-dropped REA tools, 72 have a Lite equivalent, 67 are not built, 1 is only partly covered. Of 35 high-relevance tools, 32 are covered; the three not built are process capture, process comparison and reconstruction verification.
4. Measured parity or Lite-ahead on static comprehension: strings (0.999 vs 0.984), PE header facts (.948 vs .21), sections, ELF facts after round 4, .NET types/methods (1.00 vs 1.00 after round 4), installers MSI/NSIS (1,253/1,253 vs 0/1,368), config/SQL/scripts/scheduler where REA has no tool (validation/60-72).
5. REA ahead or Lite not built: behavioural verification, process capture, evidence ledger, live browser capture, debugger/Frida, certificate chain, disassembly, Windows host and scale. Neither tool decodes Inno or InstallShield installers; neither has symbolic execution or obfuscation handling.
6. Verdict: "just as powerful" is not supported in general. Supported: measured parity or better on the static slice a bank conversion uses, on synthetic and public corpora only, with defects found by the comparison fixed by the same project afterwards.

## Costed plan

About 3,750-6,800 added lines (Lite would reach 17-21K), in six steps led by a differential verification harness (1,500-2,500 lines), each validated with the same difftest method. Details in `docs/POWER-EVALUATION.md` section 5.
