# Process analyst: tools and standards read at source

Research round 2, 2026-12-07. Compared against an earlier version of the plan; its content is now in `HANDOFF.md` section 9.

**How to read the marks.** Every finding carries one of:

- **[S]** from source. The path is given relative to the repository named in the inventory, at the commit listed there.
- **[D]** from public documentation, with the URL.
- **[U]** unverified: not read at source or docs, or an inference of mine.

Nothing downloaded was run, installed or imported. All examples that show result values are **worked by hand from the source, not executed**; they are marked so.

---

## 1. Inventory

| Tool / standard | Licence | Where the code is | Version / commit read | What it is |
|---|---|---|---|---|
| pm4py | **AGPL-3.0** (commercial licence sold separately) [S] `LICENSE`, `README.md` l.24-27 | github.com/pm4py/pm4py-core | 2.7.23.16, `22ca309` | Process mining library: discovery, conformance, OCEL |
| bpmn-moddle | MIT [S] `package.json` | github.com/bpmn-io/bpmn-moddle | 10.4.0, `edbaef7` | BPMN 2.0 meta-model as JSON, XML read/write |
| dmn-moddle | MIT [S] | github.com/bpmn-io/dmn-moddle | 12.3.0, `cb1afcc` | DMN 1.3 meta-model as JSON |
| feelin | MIT [S] | github.com/nikku/feelin | 8.3.0, `dc1e5ce` | FEEL parser and interpreter (JS) |
| Aider | Apache-2.0 [S] `LICENSE.txt` | github.com/Aider-AI/aider | `5dc9490` | Coding agent; `repomap.py` ranks a repository map |
| grep-ast | [U] licence not read | PyPI wheel `grep_ast-0.9.0` | 0.9.0 | File extension to tree-sitter language table used by Aider |
| tree-sitter-java / -python / -typescript | [U] licence not read | github.com/tree-sitter/* | `e10607b` / `26855ea` / `75b3874` | Grammars with `queries/tags.scm` |
| SCIP | Apache-2.0 [S] `LICENSE` | github.com/sourcegraph/scip | `33ef15c` | Code index format (protobuf) |
| OpenHands agent SDK | MIT [S] `LICENSE` | github.com/OpenHands/software-agent-sdk | `02dd2e7` | Agent tool definitions (the old OpenHands repo `1e2037a` now holds mostly the front end) |
| SWE-agent | MIT [S] | github.com/SWE-agent/SWE-agent | `3ea751c` | Agent with tool bundles in YAML |
| docling-core | MIT [S] | github.com/docling-project/docling-core | 2.109.0, `24ee022` | `DoclingDocument` schema and chunkers |
| docling | MIT [S] | github.com/docling-project/docling | 2.156.0, `a0bd015` | The converter (only version and licence read) |
| Unstructured | Apache-2.0 [S] `LICENSE.md` | github.com/Unstructured-IO/unstructured | 0.27.40-dev, `f8753d0` | Document partitioning into typed elements, chunking |
| LlamaIndex core | MIT [S] | github.com/run-llama/llama_index | 0.14.27, `abf5e30` | `CitationQueryEngine` |
| LangExtract | Apache-2.0 [S] | github.com/google/langextract | 1.7.2, `e086340` | Extraction with character-span alignment |
| RAGFlow | Apache-2.0 [S] | github.com/infiniflow/ragflow | `35b616e` | RAG product; citation insertion after generation |
| Onyx | MIT outside `ee` directories [S] `LICENSE` | github.com/onyx-dot-app/onyx | `3e50568` | Enterprise search assistant; streaming citation processor |
| Doorstop | **LGPL-3.0** [S] `LICENSE.md` | github.com/doorstop-dev/doorstop | 3.2, `a1d0d38` | Requirements as YAML files with fingerprinted links |
| OPA / Rego | Apache-2.0 [S] | github.com/open-policy-agent/opa | 1.24.0-dev, `3bf3ea0` | Policy engine and language |
| diff-match-patch | Apache-2.0 [S] | github.com/google/diff-match-patch | `62f2e68` | Character diff, fuzzy match, patch |
| Semgrep rule format | n/a (format only) | docs | [D] | Pattern rules over code, with comparisons on captured values |
| OCEL 2.0 | standard | ocel-standard.org | [D] | Object-centric event log model |

---

## 2. Open source and standards

### 2.1 pm4py

**(a) Functions** — all [S] `pm4py/conformance.py`, `pm4py/discovery.py`, `pm4py/convert.py`, `pm4py/utils.py`.

Shared parameters on almost every function: `activity_key="concept:name"`, `timestamp_key="time:timestamp"`, `case_id_key="case:concept:name"`, `return_diagnostics_dataframe`.

| Function | Model argument | Returns (per case unless noted) |
|---|---|---|
| `format_dataframe(df, case_id, activity_key, timestamp_key, start_timestamp_key, timest_format)` | — | Dataframe with the standard column names |
| `conformance_diagnostics_token_based_replay(log, petri_net, initial_marking, final_marking, …, opt_parameters)` | Petri net | `trace_is_fit`, `trace_fitness`, `activated_transitions`, `reached_marking`, `enabled_transitions_in_marking`, `transitions_with_problems`, `missing_tokens`, `consumed_tokens`, `remaining_tokens`, `produced_tokens` (`algo/conformance/tokenreplay/variants/token_replay.py` l.1257-1266). As a dataframe: `case_id`, `is_fit`, `trace_fitness`, `missing`, `remaining`, `produced`, `consumed` (l.1758-1766) |
| `conformance_diagnostics_alignments(log, *args, multi_processing, variant_str, …)` | 3 args: Petri net + markings, **or a DFG dict + start activities + end activities**; 1 arg: process tree | Petri net: `alignment`, `cost`, `visited_states`, `queued_states`, `traversed_arcs`, `lp_solved` (`objects/petri_net/utils/align_utils.py` l.252-257) plus `fitness`, `bwc` (`algo/conformance/alignments/petri_net/algorithm.py` l.251-253). DFG: `alignment`, `cost`, `visited_states`, `closed`, `internal_cost` plus `fitness`, `bwc` (`algo/conformance/alignments/dfg/variants/classic.py` l.48-53, 194-197) |
| `conformance_diagnostics_footprints(*args)` | Log, then model or its footprints | Whole log: `footprints` (pairs in the log not allowed by the model), `start_activities`, `end_activities`, `min_length_fit`, `is_footprints_fit` (`algo/conformance/footprints/variants/log_extensive.py` l.39-44) |
| `conformance_declare(log, declare_model, …)` | Nested dict: template, then activity or pair | `no_constr_total`, `deviations` (list of `[template, activity-or-pair]`), `no_dev_total`, `dev_fitness`, `is_fit` (`algo/conformance/declare/variants/classic.py` l.447-466) |
| `conformance_log_skeleton(log, log_skeleton, …)` | Dict of six constraint sets | `deviations`, `no_dev_total`, `no_constr_total`, `dev_fitness`, `is_fit` (`algo/conformance/log_skeleton/variants/classic.py` l.77-82) |
| `conformance_temporal_profile(log, temporal_profile, zeta=1.0, …)` | `Dict[(a, b)] -> (mean, std)` in seconds | List per case of tuples `(act_i, act_j, this_diff, this_zeta)`; a pair deviates when the gap is outside `mean ± zeta*std` (`algo/conformance/temporal_profile/variants/log.py` l.141-154) |
| `fitness_*`, `precision_*`, `generalization_tbr` | as above | Aggregate scores |
| `conformance_ocdfg`, `conformance_otg`, `conformance_etot` | Object-centric models | `Dict[str, Any]`; inner fields **[U]** not read |
| `convert_to_petri_net(*args)` | BPMN, process tree, POWL, heuristics net, or DFG dict + start + end | `(PetriNet, Marking, Marking)` |
| `convert_to_bpmn`, `convert_to_process_tree`, `convert_to_powl`, `convert_to_reachability_graph`, `convert_log_to_ocel`, `convert_ocel_to_networkx` | | |
| `discover_dfg(log, …)` | | `(dfg, start_activities, end_activities)`; `dfg` is `{(a, b): count}` |
| `discover_footprints`, `discover_log_skeleton(noise_threshold)`, `discover_declare(allowed_templates, considered_activities, min_support_ratio, min_confidence_ratio)`, `discover_temporal_profile` | | Model objects of the shapes above |

Declare template names [S] `algo/discovery/declare/templates.py`: `existence`, `exactly_one`, `init`, `responded_existence`, `response`, `precedence`, `succession`, `altresponse`, `altprecedence`, `altsuccession`, `chainresponse`, `chainprecedence`, `chainsuccession`, `absence`, `coexistence`, `noncoexistence`, `nonsuccession`, `nonchainsuccession`.

Log skeleton constraint names [S] `conformance.py` docstring l.1348 ff.: `directly_follows`, `always_before`, `always_after`, `equivalence`, `never_together`, `activ_occurrences`.

**(b) Data model.**

- Event log columns [S] `util/xes_constants.py` l.51-58, `util/constants.py` l.77: case `case:concept:name`, activity `concept:name`, time `time:timestamp`, optional `start_timestamp`, `org:resource`, `org:group`, `lifecycle:transition`. This confirms the plan's "case id, activity, timestamp".
- Petri net [S] `objects/petri_net/obj.py`: `PetriNet(name, places, transitions, arcs, properties)`; `Place(name, in_arcs, out_arcs, properties)`; `Transition(name, label, in_arcs, out_arcs, properties)` where `label=None` is a silent step; `Arc(source, target, weight=1, properties)`; `Marking` is a `Counter` of places.
- Process tree [S] `objects/process_tree/obj.py`: `ProcessTree(operator, parent, children, label)`; operators `->` sequence, `X` exclusive choice, `+` parallel, `*` loop, `O` or, `<>` interleaving.
- BPMN [S] `objects/bpmn/obj.py`: node classes `StartEvent`, `EndEvent`, `IntermediateCatchEvent`, `BoundaryEvent`, `Task`, `UserTask`, `SendTask`, `SubProcess`, `ExclusiveGateway`, `ParallelGateway`, `InclusiveGateway`, `EventBasedGateway`, `TextAnnotation`, `Participant`; `Flow(source, target, id, name)`; `Gateway.Direction`.
- OCEL [S] `objects/ocel/obj.py`, `objects/ocel/constants.py`: dataframes `events`, `objects`, `relations`, `o2o`, `e2e`, `object_changes`; columns `ocel:eid`, `ocel:activity`, `ocel:timestamp`, `ocel:oid`, `ocel:type`, `ocel:qualifier`, `ocel:field`. `ocel_flattening(ocel, object_type)` turns it into a classic one-case log.

**(c) Use for "check cases against a small process graph".** Three functions cover our case:

1. `conformance_diagnostics_alignments(log, dfg, start_activities, end_activities)` — takes exactly the shape of our graph when it has no parallel branch (arrows, start set, end set) and returns, per case, the list of moves. This is the best fit: the moves are the explanation.
2. `conformance_declare` — for what an arrows-only graph cannot say: "Approve must come before Pay" (`precedence`), "every Receive is eventually Closed" (`response`), "exactly one Decision" (`exactly_one`), "never Pay after Reject" (`nonsuccession`). These hold across parallel branches and loops.
3. `conformance_temporal_profile` — for waits and time limits.

For graphs with a parallel split: build a `ProcessTree` or BPMN object, `convert_to_petri_net`, then alignments on the Petri net.

Worked example (**by hand from source, not executed**). Graph: Receive → Check → (Approve | Reject) → Close. Start {Receive}, end {Close}.

| case:concept:name | concept:name | time:timestamp |
|---|---|---|
| 1 | Receive | 09:00 |
| 1 | Check | 09:05 |
| 1 | Approve | 09:10 |
| 1 | Close | 09:20 |
| 2 | Receive | 10:00 |
| 2 | Approve | 10:01 |

- Alignment, case 1: every move is `(X, X)`; `fitness` 1.0. Case 2: `[(Receive, Receive), (">>", Check), (Approve, Approve), (">>", Close)]` — two "move on model" entries: Check was skipped and the case never closed. The skip symbol is `">>"` [S] `align_utils.py` l.33 (the docstring prints it as `»`). Exact `cost` values depend on the DFG cost function, which I did not read [U].
- Declare with `{"precedence": {("Check", "Approve"): …}, "existence": {"Close": …}}`: case 2 returns `deviations = [["existence", "Close"], ["precedence", ("Check", "Approve")]]`, `no_dev_total = 2`, `no_constr_total = 2`, `dev_fitness = 0.0`, `is_fit = False`. The inner dict keys of a Declare rule (signature says `Dict[str, int]`) were not read [U].
- Footprints: `footprints = {("Receive", "Approve")}`, `end_activities = {"Approve"}`, `is_footprints_fit = False`.

**(d) Limits.**

- **Licence.** AGPL-3.0. Importing it into a bank platform that people use over a network is the case AGPL targets. Treat pm4py as a design reference and, at most, as an offline test oracle on a separate machine, unless the bank buys the commercial licence. This is a judgement for the bank's legal team; I am not giving legal advice.
- Token-based replay needs "unique visible transitions" (docstring, `conformance.py` l.56) and gives token counts, which are poor explanations for a business reader.
- Footprints are log-level, not per case, unless given trace-by-trace footprints.
- The temporal profile is statistical (mean and deviation), not a hard limit such as "within 2 days".
- `check_is_fitting` is marked internal and deprecated [S] l.1136.

### 2.2 BPMN and DMN as data, FEEL

**(a)/(b) Data model** — [S] `bpmn-moddle/resources/bpmn/json/bpmn.json` (137 types), `dmn-moddle/resources/dmn/json/dmn13.json` (46 types). `@` marks an XML attribute, `&` a reference.

BPMN subset that is enough:

| Type | Fields we need |
|---|---|
| `BaseElement` | `id@`, `documentation[]` |
| `FlowElement` | `name@` |
| `FlowNode` | `incoming[]&`, `outgoing[]&`, `lanes[]&` |
| `SequenceFlow` | `sourceRef@&`, `targetRef@&`, `conditionExpression` (an `Expression` with `body`; `FormalExpression` adds `language@`) |
| `StartEvent`, `EndEvent` | — |
| `Task`, `UserTask`, `ServiceTask`, `BusinessRuleTask` | `implementation@` on the last three |
| `ExclusiveGateway` | `default@&` (the "otherwise" arrow), `gatewayDirection@` = `Unspecified`, `Converging`, `Diverging`, `Mixed` |
| `ParallelGateway` | `gatewayDirection@` |
| `IntermediateCatchEvent` + `TimerEventDefinition` | `timeDate`, `timeCycle`, `timeDuration` |
| `SubProcess`, `CallActivity` | `flowElements[]`; `calledElement@` |
| `Lane` | `name@`, `flowNodeRef[]&` — **who does the step** |
| `BoundaryEvent` | `attachedToRef@&`, `cancelActivity@` — a deadline on a task |

DMN decision table:

| Type | Fields |
|---|---|
| `DecisionTable` | `input[]`, `output[]`, `annotation[]`, `rule[]`, `hitPolicy@` (default `UNIQUE`), `aggregation@`, `preferredOrientation@`, `outputLabel@` |
| `InputClause` | `inputExpression` (`LiteralExpression`: `text`, `typeRef@`), `inputValues` (allowed values) |
| `OutputClause` | `name@`, `typeRef@`, `outputValues`, `defaultOutputEntry` |
| `DecisionRule` | `inputEntry[]` (`UnaryTests.text`), `outputEntry[]` (`LiteralExpression.text`), `annotationEntry[]` |
| Enums | `HitPolicy`: `UNIQUE`, `FIRST`, `PRIORITY`, `ANY`, `COLLECT`, `RULE ORDER`, `OUTPUT ORDER`. `BuiltinAggregator`: `SUM`, `COUNT`, `MIN`, `MAX` |

FEEL [S] `feelin/src/interpreter.ts` l.267-300, `README.md`: `unaryTest(expression, evalContext = {}, dialect?)` and `evaluate(expression, evalContext = {}, dialect?)` both return `{ value, warnings }`; a warning is `{ type, message, position: {from, to}, details }`. In a unary test the tested value is passed as `'?'`: `unaryTest('[1..end]', { '?': 1, end: 10 })` gives `{ value: true, warnings: [] }`.

**(c) Use.** "Refund over 500 needs approval" is one `DecisionRule`: `inputEntry = ["> 500"]` on input `amount`, `outputEntry = ["\"approval required\""]`. A unary test (`> 500`, `[100..500]`, `"gold","silver"`, `-` for any) is a good canonical form for our rule `condition`, because two sources can then be compared by evaluating both on boundary values (499.99, 500, 500.01) instead of comparing text.

**(d) Limits.** feelin is JavaScript; our platform language decides whether we call it or write a small unary-test evaluator for comparison operators, ranges and lists. feelin does not claim full DMN TCK compliance (`README.md`). The plan's "no BPMN file format" still stands, but two things it leaves out are in the standard and matter in a bank: **lanes** (who performs the step) and the **default arrow** of a decision.

### 2.3 Code structure

**Aider repo map** — [S] `aider/repomap.py`.

| Step | What the code does |
|---|---|
| Tags | `Tag = namedtuple("Tag", "rel_fname fname line name kind")` (l.29). `get_tags_raw` parses a file with tree-sitter, runs `<lang>-tags.scm`, keeps captures named `name.definition.*` as `kind="def"` and `name.reference.*` as `kind="ref"` (l.318-336). If a language's query yields definitions but no references, it backfills references from every Pygments `Token.Name` in the file (l.338-362) |
| Graph | `networkx.MultiDiGraph`; an edge from each referencing file to each defining file, `weight = mul * sqrt(num_refs)`. `mul` is ×10 for identifiers the user mentioned, ×10 for snake/kebab/camel names of 8+ characters, ×0.1 for names starting with `_`, ×0.1 when more than 5 files define the name, ×50 when the referencing file is in the chat (l.441-466) |
| Rank | `nx.pagerank(G, weight="weight", personalization=…)`; each file's rank is then shared across its out-edges and summed per `(file, identifier)` (l.476-500) |
| Budget | `RepoMap(map_tokens=1024, …, map_mul_no_files=8)`. Binary search on how many ranked tags to render; first guess `max_map_tokens // 25`; accepts a tree within 15% of the budget (`ok_err = 0.15`) (l.665-694). `token_count` samples about 100 lines for long text (l.89-101) |
| Cache | Tags cached on disk by file modification time (`TAGS_CACHE_DIR`, `get_mtime`) |

Tag queries [S] `aider/queries/tree-sitter-language-pack/java-tags.scm`, `python-tags.scm`, `aider/queries/tree-sitter-languages/typescript-tags.scm`; upstream originals in `tree-sitter-java/queries/tags.scm` etc. (upstream captures `@name`; Aider renames to `@name.definition.class`):

- Java: definitions for `class_declaration`, `method_declaration`, `interface_declaration`; references for `method_invocation`, `object_creation_expression`, `superclass`, implemented interfaces. **No field or constant definitions.**
- Python: module-level assignments as `definition.constant`, classes, functions; calls as references.
- TypeScript: functions, methods, classes, interfaces, type aliases, enums, modules; type annotations and `new` as references.
- **SQL: no tags query in Aider.** grep-ast 0.9.0 maps `.sql` to a parser (`grep_ast/parsers.py` l.51) but there is no `sql-tags.scm`. **COBOL: absent** from grep-ast's table and from Aider's queries.

**SCIP** — [S] `scip/scip.proto`.

- `Index { metadata, documents[], external_symbols[] }`; `Document { language, relative_path, occurrences[], symbols[], text, position_encoding }`.
- `Occurrence { symbol, symbol_roles, override_documentation[], syntax_kind, diagnostics[] }` plus a range. At this commit the `repeated int32 range` and `enclosing_range` fields are **deprecated** in favour of `single_line_range` / `multi_line_range` and `single_line_enclosing_range` / `multi_line_enclosing_range`.
- `SymbolRole` bits: `Definition=0x1`, `Import=0x2`, `WriteAccess=0x4`, `ReadAccess=0x8`, `Generated=0x10`, `Test=0x20`, `ForwardDefinition=0x40`.
- `SymbolInformation { symbol, documentation[], relationships[], kind, display_name, signature_documentation, enclosing_symbol }`; `Relationship { symbol, is_reference, is_implementation, is_type_definition, is_definition }`. `Kind` includes `Constant`, `Field`, `StaticField`, `EnumMember`, `Method`, `Class`.
- Symbol string grammar (l.153-180): `<scheme> ' ' <manager> ' ' <package-name> ' ' <version> ' ' <descriptor>+` or `local <id>`. Descriptor suffixes: namespace `/`, type `#`, term `.`, method `(<disambiguator>).`, type parameter `[x]`, parameter `(x)`, meta `:`, macro `!`.

**Agent code tools.**

| Agent | Tools (exact names) | Source |
|---|---|---|
| OpenHands SDK | `grep` (`pattern`, `path`, `include` → `matches` list of file paths, `truncated`; cap 100 files), `glob` (`pattern`, `path` → `files`, `truncated`), file editor (`command` in `view`, `create`, `str_replace`, `insert`, `undo_edit`; `path`; `view_range`), terminal, task tracker. Default preset registers terminal, file editor, task tracker | [S] `openhands-tools/openhands/tools/grep/definition.py`, `grep/impl.py` l.37, `glob/definition.py`, `file_editor/definition.py` l.26-59, `preset/default.py` l.56-58 |
| SWE-agent | `find_file <file_name> [<dir>]`, `search_dir <search_term> [<dir>]`, `search_file <search_term> [<file>]`, `open "<path>" [<line_number>]`, `goto <line_number>`, `scroll_up`, `scroll_down`, `create <filename>`, `filemap <file_path>` (prints a Python file with long bodies elided) | [S] `tools/search/config.yaml`, `tools/windowed/config.yaml`, `tools/filemap/config.yaml` |

Neither agent has a symbol search or "find references" tool. Both rely on text search plus windowed reading.

**(c) Use.** Our `find` and `code.refs` need more than both agents offer. Take the tree-sitter tag approach for definitions and references, and the SCIP symbol string and role bits as the format of our code-unit identity. `WriteAccess` / `ReadAccess` is exactly the "who reads it, who sets it" that `code.refs` promises; tree-sitter tag queries cannot tell read from write, a SCIP indexer can.

**(d) Limits.** Stock tag queries miss Java constants and fields, which is where limits such as `MAX_REFUND = 500` live; we must extend the Java query (field declarations with `static final`). Aider's reference matching is by bare name, so two unrelated `limit` identifiers are merged. No SQL or COBOL tags. SCIP indexers themselves (scip-java, scip-typescript, scip-python) were not read [U].

### 2.4 Document parsing

**Docling** — [S] `docling_core/types/doc/document.py`, `common/reference.py`, `items/*.py`, `base.py`, `labels.py`, `transforms/chunker/*.py`.

- `DoclingDocument`: `schema_name`, `version`, `name`, `origin` (`DocumentOrigin`: `mimetype`, `binary_hash`, `filename`, `uri`), `body`, `groups[]`, `texts[]`, `pictures[]`, `tables[]`, `key_value_items[]`, `form_items[]`, `pages{}`. `furniture` is deprecated.
- Every item: `self_ref`, `parent`, `children[]`, `content_layer` (`body`, `furniture`, `background`, `invisible`, `notes`), `label`, `prov[]`.
- `ProvenanceItem`: `page_no`, `bbox` (`l`, `t`, `r`, `b`, `coord_origin` = `TOPLEFT` or `BOTTOMLEFT`), `charspan` (0-indexed tuple).
- `TextItem`: `orig`, `text`, `formatting`, `hyperlink`. `SectionHeaderItem` adds `level`. `ListItem` adds `enumerated`, `marker`.
- `TableItem.data` = `TableData { table_cells[], num_rows, num_cols }`; `TableCell { bbox, row_span, col_span, start_row_offset_idx, end_row_offset_idx, start_col_offset_idx, end_col_offset_idx, text, column_header, row_header, row_section, fillable }`.
- Labels: `caption`, `footnote`, `formula`, `list_item`, `page_footer`, `page_header`, `picture`, `section_header`, `table`, `text`, `title`, `document_index`, `code`, `checkbox_selected`, `checkbox_unselected`, `form`, `key_value_region`, `paragraph`, `reference`, and others.
- Chunkers: `HierarchicalChunker` (fields `serializer_provider`, `always_emit_headings`) and `HybridChunker` (`tokenizer`, `repeat_table_header`, `merge_peers`, `omit_header_on_overflow`, `always_emit_headings`; splits along item boundaries to stay within `max_tokens`, then plain-text splitting with `semchunk`). Each `DocChunk` has `text` and `meta: DocMeta { doc_items[], headings[], captions[], origin }`. Because `doc_items` are full items, **each chunk carries page and bounding box through `prov`**.
- Tables in chunks are serialised by `TripletTableSerializer` as "row, column = value" (`hierarchical_chunker.py` l.68-85), so each value keeps its headers.

**Unstructured** — [S] `unstructured/documents/elements.py`, `chunking/title.py`, `chunking/basic.py`.

- Element classes: `Title`, `NarrativeText`, `ListItem`, `Table`, `TableChunk`, `Header`, `Footer`, `FigureCaption`, `Image`, `Formula`, `Address`, `EmailAddress`, `PageBreak`, `CodeSnippet`, `PageNumber`, `FormKeysValues`, `CheckBox`, `CompositeElement`, `Text`.
- `ElementMetadata` fields (selection): `page_number`, `parent_id`, `category_depth`, `coordinates` (`points`, `system`, `layout_width`, `layout_height`), `text_as_html` (the table as HTML), `filename`, `filetype`, `last_modified`, `languages`, `links`, `orig_elements`, `is_continuation`, `detection_class_prob`, `emphasized_text_contents`, `key_value_pairs`.
- `chunk_by_title(elements, *, combine_text_under_n_chars, include_orig_elements, max_characters, max_tokens, multipage_sections, new_after_n_chars, new_after_n_tokens, overlap, overlap_all, tokenizer, repeat_table_headers, skip_table_chunking, isolate_table)` returns `list[Element]`.

**(c) Use.** Docling's model matches our "section = heading path" and "table with headers" needs directly: walk `body`, keep the stack of `SectionHeaderItem.level`, store each `TextItem` with `prov[0].page_no`, `bbox`, `charspan`; store each table cell with its `column_header` / `row_header` flags so a limit reads as "Gold, Daily limit = 5,000". Docling and docling-core are MIT, so they can be used directly.

**(d) Limits.** The Docling converter itself (layout models, table model, OCR) was not read; accuracy on bank PDFs is untested [U]. Unstructured has no character offsets into the source, only page and coordinates.

### 2.5 Grounded extraction

| Library | How it grounds | Verification after the model answers | Source |
|---|---|---|---|
| **LangExtract** | The model returns `extraction_text`; the library then **aligns that text back onto the source** and fills `char_interval` (`start_pos`, `end_pos`) and `alignment_status` | Yes. `AlignmentStatus`: `match_exact`, `match_greater`, `match_lesser`, `match_fuzzy`; unaligned extractions get no interval. Fuzzy acceptance: at least 75% of extraction tokens found (`_FUZZY_ALIGNMENT_MIN_THRESHOLD = 0.75`) and matched tokens at least 1/3 of the span (`_FUZZY_ALIGNMENT_MIN_DENSITY`). Tokens are lower-cased and a trailing "s" is dropped (`_normalize_token`). Exact matching uses an order-preserving pass so repeated mentions map to successive occurrences | [S] `langextract/core/data.py`; `langextract/resolver.py` l.58-69, 359-374, 830-880, 1317-1322, 1418-1436 |
| **LlamaIndex `CitationQueryEngine`** | Splits retrieved nodes into chunks (`citation_chunk_size=512`, `citation_chunk_overlap=20`), prefixes each with `Source N:`, asks the model to cite numbers | **None found**: the class has `_create_citation_nodes`, `retrieve`, `synthesize`, `_query`; no step checks the answer against the source text | [S] `llama-index-core/llama_index/core/query_engine/citation_query_engine.py` l.154-155, 322-350 |
| **RAGFlow** | Citations are added **after** generation: split the answer into sentences, embed each, compare with chunk vectors, and insert `[ID:n]` where similarity is highest, lowering the threshold from 0.63 to 0.3 (×0.8 per round), up to 4 chunks per sentence | It is a similarity guess, not a quote check | [S] `internal/service/citation.go` header comment l.93-105 (the algorithm body was not read line by line) |
| **Onyx** | The model emits `[n]`; `DynamicCitationProcessor` maps numbers to documents while streaming, skipping code blocks | Checks only that the number maps to a known document. `CitationInfo { citation_number, document_id }` — document level, no span | [S] `backend/onyx/chat/citation_processor.py`; `backend/onyx/server/query_and_chat/streaming_models.py` l.202-209 |

**(c) Use.** LangExtract is the only one that does what our `claim.add` promises. Its data shape (`extraction_class`, `extraction_text`, `char_interval`, `alignment_status`, `attributes`, `group_index`) is a good template for our claim. For our rule "word for word", accept only `match_exact`; treat `match_fuzzy` and `match_lesser` as rejected with a reason, since the fuzzy mode would accept a quote with a quarter of its words wrong.

**(d) Limits.** LangExtract aligns on tokens, so it does not by itself guarantee that the *value* (500) is inside the matched span; our "value must appear inside the quote" check remains ours. No open-source contract or policy analysis project was examined at source [U].

### 2.6 Traceability: Doorstop

**(b) Data model** — [S] `doorstop/core/item.py` l.143-153, `reqs/REQ001.yml`, `reqs/tutorial/TUT001.yml`. One YAML file per item:

```yaml
active: true
derived: false
header: ''
level: 2.3
links:
- REQ003: 9TcFUzsQWUHhoh5wsqnhL7VRtSqMaIhrCXg7mfIkxKM=
normative: true
ref: ''
references: null        # list of {path, type, keyword, sha}
reviewed: avwblqPimDJ2OgTrRCXxRPN8FQhUBWqPIXm7kSR95C4=
text: |
  Doorstop **shall** support the storage of external requirements assets.
```

**(a) Functions.**

| Function | What it does | Source |
|---|---|---|
| `Item.stamp(links=False)` | `Stamp(uid, text, ref, [references], [links], extended_reviewed attributes)` | `item.py` l.874-887 |
| `Stamp.digest(*values)` | SHA-256 over the string of each value, URL-safe base64 | `types.py` l.590-595 |
| `Item.review()` | `reviewed = stamp(links=True)`; optionally stores a SHA-256 of each referenced file | `item.py` l.897-925 |
| `Item.clear(parents=None)` | For each parent link, stores the parent's current stamp on the link | `item.py` l.889-895 |
| Validator | "suspect link: X" when the stamp stored on the link differs from the parent's current stamp; "unreviewed changes" when `reviewed` differs from the current stamp; "no links to parent document"; "no links from child document" | `validators/item_validator.py` l.99-108, 132-135, 176-183, 205-213 |
| `Item.find_ref()` | Finds the `ref` text in project files, returns path and line | `item.py` l.725-745 |

**(c) Use.** This confirms the plan's "suspect when either end changes" and gives the mechanism: **the link stores the fingerprint of the far end as it was when a person last looked**. Add a second fingerprint per object for "reviewed". Two more ideas worth taking: the fingerprint covers only meaning-bearing fields (not layout), and coverage is reported in both directions (a rule with no parent sentence; a sentence with no child rule).

**(d) Limits.** Links are untyped and point one way (child to parent). One fingerprint per link, so only a parent change makes a link suspect; our plan (both ends) is stricter. LGPL-3.0, and file-based: reuse the design, not the code. No open traceability schema (for example OSLC or ReqIF) was read [U].

### 2.7 Policy as code

**Rego.** Test conventions [S] `opa/docs/docs/policy-testing.md` l.42-73: tests are rules named `test_*`, inputs are supplied with `with input as {...}`, run with `opa test . -v`, output `data.<package>.<test>: PASS`. Our rule written that way (**my example, syntax per that file, not run**):

```rego
package refunds
default needs_approval := false
needs_approval if input.amount > 500

# refunds_test.rego
test_over_limit if needs_approval with input as {"amount": 500.01}
test_at_limit   if not needs_approval with input as {"amount": 500}
```

The lesson for us is the test shape: a rule is only pinned down by **boundary cases** (at the limit, just over). "Over 500" versus "500 or more" is the most common document-versus-code difference, and comparing text will not find it.

**Semgrep rule format** [D] https://docs.semgrep.dev/writing-rules/rule-syntax. Required: `id`, `message`, `severity`, `languages`, and one of `pattern`, `patterns`, `pattern-either`, `pattern-regex`. Under `patterns`: `metavariable-comparison` with `metavariable` and `comparison` (a Python-style expression), `metavariable-regex`, `metavariable-pattern`, `pattern-inside`, `pattern-not`. `options.constant_propagation` is on by default and is "intraprocedural flow-sensitive"; when a metavariable binds to a constant variable, the constant's value is used in the comparison.

```yaml
rules:
  - id: amount-compared-to-number
    languages: [java]
    severity: INFO
    message: amount compared with $LIMIT
    patterns:
      - pattern-either:
          - pattern: $X > $LIMIT
          - pattern: $X >= $LIMIT
      - metavariable-regex: { metavariable: $X, regex: (?i).*(amount|refund).* }
```

**Limits of static extraction.** [U, reasoning] A pattern finds comparisons and, within one function, resolves a named constant. It does not follow a value that comes from configuration, a database row, a feature switch or another repository; it cannot tell that 50000 is cents. This matches the plan's `code.refs` origin field (code, config, database, switch, unknown) — the honest output for the last four is "found where it is read, value not known". Semgrep's engine licence and its cross-file abilities were not checked [U].

### 2.8 Document change tracking

- **diff-match-patch** [S] `python3/diff_match_patch.py`: `diff_main(text1, text2, checklines=True, deadline=None)` returns a list of `(op, text)` with `DIFF_DELETE=-1`, `DIFF_INSERT=1`, `DIFF_EQUAL=0`; `diff_cleanupSemantic(diffs)` merges to human-sized edits; `diff_levenshtein(diffs)`; `diff_xIndex(diffs, loc)` maps a position in the old text to the new text; `match_main(text, pattern, loc)` fuzzy-finds a pattern near an expected position (`Match_Threshold=0.5`, `Match_Distance=1000`); `patch_make`, `patch_apply`. Default `Diff_Timeout=1.0` second.
- **Docling ids are positional**: `self_ref` is `#/texts/{index}` [S] `document.py` l.1026-1103. Insert one paragraph and every later id shifts.
- **Unstructured ids are a hash of position**: `sha256(filename + text + page_number + sequence_number)[:32]` [S] `elements.py` l.816-828. A paragraph that moves to the next page, or a renamed file, gets a new id.

**Conclusion.** Neither parser's id survives a new version. The plan's own identity (heading path plus a hash of normalised text) is the right call. `diff_xIndex` and `match_main` are the two functions that let us **carry a claim's quote position from the old version to the new one** and decide "quote still present, moved" versus "quote changed". Tree diff algorithms (for example GumTree) were not read [U].

---

## 3. Commercial tools (public documentation only)

**Celonis.** Most of docs.celonis.com now redirects to sign-in; the object-centric model and Process Intelligence Graph pages could not be read.
- [D] https://help.celonis.com/pql47/en/conformance — `CONFORMANCE(activity_table.string_column, [places], [transitions], [edges], [mapping], [start_places], [end_places])`: the model is given as a **Petri net**, with a mapping from activity names to transitions. Returns an integer per event row: 0 conforms; negative means the activity is not mapped; positive encodes the violating step (source activity in the upper 32 bits, target in the rest); `2147483647` means the case ended before an end place; `2147483646` means too complex. `READABLE(conformance_query)` turns these into "Conforms", "X is an undesired activity", "X is followed by Y", "X is executed as start activity", "Incomplete", "Too complex". A NULL activity conforms with any model.
- [D, search summary only] `BPMN_CONFORMS` accepts `ALLOW(...)` entries, with shorthands such as `BPMN_MATCH_EXCESSIVE` and `BPMN_MATCH_MISSING`; an allow-listed violation is counted as conforming in the overview (docs.celonis.com/en/bpmn_conforms.html, sign-in gated).

**UiPath Process Mining.** [D] https://docs.uipath.com/process-mining/automation-cloud/latest/user-guide/conformance-checking — reference model is discovered or an imported BPMN file. Deviation types: activity retry, exclusive choice violation, skip, incomplete parallel block, invalid activity, invalid start, invalid end, loop back, unknown. "Conformance rate is the percentage of objects that conform to the reference model"; a case with one deviation is non-conforming. Deviations can be marked as conforming, which removes them from the rate [D, search summary] https://docs.uipath.com/process-mining/automation-cloud/latest/user-guide/managing-deviations.

**SAP Signavio.** [D, search summary only] https://learning.sap.com/courses/analyzing-business-processes-with-sap-signavio-solutions/analyzing-process-conformance_edfc8858-28cc-4c50-8dbd-5f35ad337e03 — the conformance widget compares variants against a BPMN model; event names must first be **mapped** to model steps. IBM and ARIS: not read [U].

**OCEL 2.0.** [D] https://www.ocel-standard.org/ — events, objects, event types, object types, event-to-object and object-to-object relationships with qualifiers, attribute values that change over time. Storage formats were not on the page read.

**DeepWiki / Devin Wiki.** [D] https://docs.devin.ai/work-with-devin/deepwiki — indexes repositories and produces wikis with architecture diagrams and links to sources. `.devin/wiki.json`: `repo_notes[]` (`content`, `author`) and `pages[]` (`title`, `purpose`, `parent`, `page_notes`). Limits: 30 pages (80 for enterprise), 100 notes, 10,000 characters per note. When the file is present the default "cluster-based planning" is skipped. How the index is built is not documented.

**Sourcegraph Deep Search.** [D] https://sourcegraph.com/docs/deep-search.md — an agent loop over Code Search and Code Navigation; "Every response includes a list of sources" showing the searches run and files read; for exhaustive analysis it "runs small Lua scripts" in a sandbox with no network; can produce CSV, JSON and SVG files; requests stay open up to 5 minutes.

**Glean.** [D] https://docs.glean.com/security/knowledge-graph and https://docs.glean.com/security/security-principles (search summary) — answers are generated only from content the user may access; citations link to the source documents; permissions are applied at query time. Sentence-level citation is a marketing claim, not confirmed in the docs [U].

**GRC and regulatory change.**
- ServiceNow [D, search summary; the article itself returned 403] https://www.servicenow.com/community/grc-articles/irm-policy-and-compliance-management-architecture-and-data-model/ta-p/3605503 — control objectives (`sn_compliance_policy_statement`) are the centre, where external requirements and internal policies meet; control objective requirements (`sn_compliance_policy_stmt_requirement`) are the testable layer; controls (`sn_compliance_control`, extends `sn_grc_item`); supported by test plans, indicators, issues and response tasks.
- Regology [D, search summary] https://regology.com/platform/regulatory-change-management — a law library with change monitoring; generates obligations, risks, controls and policies and maps controls to authoritative documents.
- Archer, Ascent: nothing obtained [U].
- Confluence / SharePoint version comparison: not researched [U].

Common entity chain across these: source text → **obligation** (one testable sentence) → **control** (what the organisation does) → **test** (how it is checked) → **evidence** (the result), many-to-many at each step. Our chain (sentence → rule → code → data check → screen test → evidence) is the same chain; our "rule" is their obligation, and we have no separate "control".

---

## 4. Union feature checklist against our plan

| Group | Capability | Our plan | Best example |
|---|---|---|---|
| Ingest documents | PDF, Word, HTML into one model | partly ("layout-aware parser", none named) | Docling |
| | Scans / OCR | missing (declared out) | Docling |
| | Content layers: skip headers, footers | missing | Docling `content_layer` |
| Parse structure and tables | Heading tree with levels | have | Docling `SectionHeaderItem.level` |
| | Table cells with row and column header flags, spans | partly (intent only) | Docling `TableCell` |
| | Page and bounding box per item | partly ("or page") | Docling `ProvenanceItem` |
| | List items with markers (numbered steps) | missing | Docling `ListItem` |
| Index code | Definitions and references by parser | have | Aider tag queries |
| | Constants and fields as definitions | missing (stock Java query lacks them) | SCIP `Kind.Constant`, `Field` |
| | Read versus write of a value | partly (`code.refs` promises it; tag queries cannot) | SCIP `ReadAccess`, `WriteAccess` |
| | Stable symbol string | have | SCIP grammar |
| | SQL, stored procedures, COBOL | missing | none found |
| Search / navigate | Text search with total and cut-off flag | have | OpenHands `truncated` |
| | Ranked repository outline within a size budget | partly (`outline` has size, no ranking) | Aider |
| | Windowed read | have | SWE-agent `open` / `goto` |
| | Exhaustive scripted pass | have (fixed job) | Sourcegraph Deep Search |
| Extract claims | Quote first, fields second | have | — |
| | Extraction classes and grouped attributes | partly | LangExtract |
| Verify quotes | Re-match the quote on stored text | have | LangExtract |
| | Match status with reason | partly (accept / reject) | LangExtract `alignment_status` |
| | Repeated quote maps to the right occurrence | missing | LangExtract exact pass |
| Model rules | Decision-table row | have | DMN `DecisionRule` |
| | Condition in a formal, evaluable form | missing (free text) | FEEL unary test |
| | Hit policy when several rules match | missing | DMN `hitPolicy` |
| | Allowed values per input | missing | DMN `inputValues` |
| Model processes | Start, end, task, decision, parallel, timer, sub-process | have | bpmn-moddle |
| | Who performs a step | missing | BPMN `Lane` |
| | "Otherwise" arrow | missing | `ExclusiveGateway.default` |
| | Deadline attached to a step | missing | `BoundaryEvent` + timer |
| | Order rules that are not arrows | missing | Declare templates |
| Compare document vs code | Field-by-field difference written by the platform | have | — |
| | Boundary-value comparison | missing | Rego tests, FEEL |
| | Unit normalisation (cents, "five hundred") | have | — |
| Compare versions | Section added / removed / changed | have | — |
| | Word-level change inside a section | missing | diff-match-patch |
| | Carry a quote's position to the new version | missing | `diff_xIndex`, `match_main` |
| Conformance against events | Wrong order, missing step, wrong start or end | have | pm4py DFG alignment |
| | Per-case explanation as moves | partly (counts and one example) | pm4py `alignment` |
| | Parallel branches and loops | missing (declared) | pm4py Petri net alignment |
| | Repeats, exclusive-choice violations | missing | UiPath deviation types |
| | Time between steps | missing | pm4py temporal profile |
| | Mapping of event values to steps, unmapped reported | have (mapping), partly (unmapped) | Celonis negative result |
| | Accept a deviation as fine | partly (rulings exist for rule differences) | Celonis `ALLOW`, UiPath |
| | Several objects per event | missing | OCEL, `ocel_flattening` |
| Impact of a change | What cites a changed section or code unit | have | Doorstop |
| Traceability | Typed links pinned to versions | have | (Doorstop links are untyped) |
| | Suspect on change, cleared by a person | have | Doorstop `clear` |
| | Separate "reviewed" fingerprint per object | missing | Doorstop `reviewed` |
| Coverage | Read / unread per source | have | — |
| | Both directions: sentence with no rule, rule with no code | partly | Doorstop validator |
| Export | BPMN / DMN XML out | missing (by decision) | bpmn-moddle |
| | Obligation → control → test → evidence report | partly | ServiceNow |

---

## 5. To replicate

### 5.1 Final tool calls

Changes to the plan's eleven tools are marked **new** or **changed**.

| Tool | Parameters | Returns |
|---|---|---|
| `source.list` | `kind?`, `changed_since?` | `[{source_id, kind, title, rank, version, status, changed}]` |
| `source.changes` | `source_id`, `from_version`, `to_version` | `{sections: [{section_id, change: added/removed/changed/moved/renamed, edits: [{op, text}], similarity}], code_units: […], affected: [{object_type, object_id, link_type, quote_status: present/moved/changed/gone}]}` (**changed**: word-level `edits` and `quote_status`) |
| `outline` | `source_id`, `parent?`, `budget?` | `[{id, title, level, size, kind: section/table/list/file/symbol, read, rank?}]`, `not_shown` (**changed**: tables and lists are first-class children) |
| `find` | `query`, `mode: ranked/exhaustive`, `scope?`, `kinds?` | `{hits: [{id, source_id, position, snippet, match_kind: text/number/alias/symbol}], total, cut_off}` |
| `read` | `ids[]`, `max_size` | `[{id, text, version, page?, bbox?, char_start, char_end, heading_path}]`; a table returns `cells: [{row_headers[], column_headers[], text}]` |
| `code.refs` | `symbol` or `value` | `{definitions: [{symbol, path, line, kind}], occurrences: [{symbol, path, line, role: definition/read/write/import/test}], origin: code/config/database/switch/unknown}` (**changed**: roles as in SCIP) |
| `claim.add` | up to 20 × `{source_id, section_id, quote, class, fields{}}` | per claim `{claim_id, status: match_exact/rejected, reason, char_start, char_end, occurrence_index}` (**changed**: status and occurrence) |
| `claim.search` | `rule_id?`, `source_id?`, `text?` | claims with quotes and positions |
| `rule.compare` | `rule_ids[]` or `scope` | `{differences: [{rule_id, field, values_by_source, boundary_cases: [{input, outcome_by_source}], ruling?}], unmatched_claims[]}` (**changed**: boundary cases) |
| `process.get` / `process.save` | `process_id` / graph | graph; on save: dangling steps, one-exit decisions, steps with no claim, decision with no "otherwise", step with no performer |
| `process.constraints` (**new**) | `process_id` | Order rules derived from the graph: `[{template, a, b?}]` using the Declare names |
| `process.check` (**new**, runs through the Data analyst) | `process_id`, `mapping{step: event value}`, `case_id_column`, `activity_column`, `time_column`, `filters?` | `{cases, conforming, by_deviation: [{kind, a, b?, count, example_case}], unmapped_values: [{value, count}], not_checked: […]}` |
| `coverage.report` | `scope` | read / unread per source; tables and images skipped; sentences with no rule; rules with one source only; rules with no test |

### 5.2 Tables

| Table | Fields |
|---|---|
| `sources` | `source_id`, `kind` (document / repository / config), `title`, `rank`, `owner`, `status` |
| `source_versions` | `source_id`, `version`, `binary_hash`, `received_at`, `parser`, `parser_version` |
| `sections` | `section_id`, `source_id`, `version`, `heading_path[]`, `level`, `kind` (text / table / list), `text_normalised_hash`, `page_from`, `page_to`, `char_start`, `char_end`, `previous_section_id`, `match` (same / changed / moved / renamed) |
| `table_cells` | `section_id`, `row`, `col`, `row_span`, `col_span`, `text`, `column_header`, `row_header`, `row_headers[]`, `column_headers[]`, `bbox` |
| `code_units` | `symbol` (SCIP-style string), `repository`, `path`, `kind`, `line_from`, `line_to`, `body_hash`, `version` |
| `code_occurrences` | `symbol`, `path`, `line`, `role_bits`, `enclosing_symbol` |
| `claims` | `claim_id`, `source_id`, `version`, `section_id` or `symbol`, `quote`, `char_start`, `char_end`, `occurrence_index`, `page`, `bbox`, `match_status`, `class`, `fields{}`, `rule_id` |
| `rules` | `rule_id`, `name`, `inputs[] {name, type, allowed_values}`, `condition` (unary-test text), `unit`, `applies_to`, `outcome`, `modality` (must / may), `hit_policy`, `group_id` |
| `rule_values` | `rule_id`, `source_id`, `claim_id`, `condition`, `outcome` — one row per source, which is what is compared |
| `process_graphs` | `process_id`, `version`, `nodes[] {id, type, name, performer, claim_id, timer?}`, `flows[] {id, source, target, condition, is_default}`, `constraints[] {template, a, b}` |
| `differences` | `difference_id`, `rule_id`, `field`, `values_by_source{}`, `boundary_cases[]`, `kind` (value / operator / unit / missing counterpart), `status` |
| `rulings` | `ruling_id`, `difference_id` or `deviation_key`, `decision`, `by`, `at`, `reason`, `valid_for_versions` |
| `trace_links` | `link_id`, `type` (derived from / implemented by / checked by / tested by / evidenced by), `from_id`, `from_version`, `from_stamp`, `to_id`, `to_version`, `to_stamp`, `suspect`, `cleared_by`, `cleared_at` |
| `object_reviews` | `object_id`, `reviewed_stamp`, `by`, `at` |
| `coverage` | `source_id`, `version`, `section_id`, `read`, `read_at`, `skipped_reason`, `claims_count` |
| `conformance_runs` | `run_id`, `process_id`, `mapping{}`, `cases`, `conforming`, `by_deviation[]`, `unmapped_values[]`, `not_checked[]`, `query_ref` |

### 5.3 Pipelines

**Extraction (per source version, a fixed job).**
1. Parse to a `DoclingDocument`; keep only `content_layer = body`.
2. Walk the tree; build sections from the heading stack; store text with page, box and character span; store tables cell by cell with header paths; list tables and pictures that could not be read in `coverage`.
3. Match each section to the previous version: same hash → same; same heading path, different hash → changed (store `diff_main` + `diff_cleanupSemantic` edits); different path, same hash → moved; else title similarity → renamed, flagged for a person.
4. One model call per section: return quotes with a class. Second call: fill rule fields for each accepted quote.
5. Platform check per quote: normalise spaces and case; find all exact occurrences; record `occurrence_index`; reject anything not exact; require the value inside the quote.
6. Canonicalise the condition to a unary test and a unit; attach to an existing rule or propose a new one.
7. For claims from the previous version: map the old position with `diff_xIndex`, confirm with exact match; set `quote_status`; mark links suspect when the far-end stamp changed.

**Code side.**
1. tree-sitter parse; run tag queries extended with constant and field definitions; write `code_units` and `code_occurrences`.
2. Run comparison patterns (Semgrep-style) to list every comparison of an amount-like value against a literal or constant; resolve constants within the file; record `origin`.
3. Each hit becomes a claim whose quote is the source line and whose fields come from the parsed comparison (operator, value), not from the model.

**Comparison.**
1. Group `rule_values` by rule.
2. Compare field by field after unit normalisation.
3. For conditions, generate boundary inputs from every number that appears (n − step, n, n + step), evaluate each source's condition, and store rows where outcomes differ. This is what separates "over 500" from "500 or more".
4. Apply rulings; report claims with no counterpart; report "one source only" explicitly instead of "no differences".

**Conformance (with the Data analyst).**
1. `process.constraints` derives from the graph: start set, end set, allowed arrows, and Declare-style rules (`existence` for mandatory steps, `precedence` and `response` across parallel branches, `exactly_one`, `nonsuccession` after a rejecting branch).
2. The Data analyst runs SQL: order events per case, compute directly-follows pairs, check arrows, start, end and each constraint; count unmapped event values.
3. Return counts per deviation kind with one example case each, in the vocabulary: skipped step, wrong order, repeat, invalid start, invalid end, unknown step, exclusive-choice violation, incomplete parallel block.
4. `not_checked` lists what the method cannot decide (for example exact interleaving inside a parallel block).

### 5.4 What to reuse

| Use directly | Licence | Note |
|---|---|---|
| docling, docling-core | MIT | Parser and document model |
| tree-sitter grammars + Aider's tag queries | Apache-2.0 (Aider); grammar licences to confirm | Extend Java; write SQL |
| SCIP proto | Apache-2.0 | As the format of symbols and occurrences; indexers optional |
| LangExtract resolver | Apache-2.0 | Quote alignment; exact mode only |
| diff-match-patch | Apache-2.0 | Version diff and position carry-over |
| bpmn-moddle / dmn-moddle JSON | MIT | As the vocabulary; and for XML export later |
| feelin | MIT | If a JavaScript runtime is available; else a small evaluator |
| OPA | Apache-2.0 | Only if rules should become executable tests |

| Use as design only | Why |
|---|---|
| **pm4py** | **AGPL-3.0.** Do not link into the platform without a commercial licence or legal sign-off. Re-implement the small checks (arrows, start/end, Declare templates) in SQL or our own code; the result field names above are a good model. It may still serve as a test oracle run separately. |
| Doorstop | LGPL-3.0 and file-based. Take the stamp-on-link mechanism. |
| RAGFlow, Onyx, LlamaIndex citation code | Their citations are similarity- or number-based, weaker than our quote check. |

---

## 6. Not obtained or not verified

- **Nothing was executed.** Every example result in 2.1 is derived by reading the code. The cost values of DFG alignments and the inner keys of a Declare rule dict were not read.
- pm4py: `conformance_ocdfg` / `otg` / `etot` result fields; BPMN-to-Petri-net conversion details; how alignments behave on large logs.
- Docling converter internals and its accuracy on real bank PDFs and scans; only the schema and chunkers were read.
- SCIP indexers (scip-java, scip-typescript, scip-python): not read; whether they emit read/write roles for every language is unknown.
- SQL and COBOL: no tag queries found in what was read; tree-sitter-language-pack's own list was not checked.
- Claude-Code-style tool definitions: only OpenHands SDK and SWE-agent were read.
- RAGFlow: only the header comment of `citation.go`; the thresholds are as the comment states them.
- Semgrep: docs only; engine licence and cross-file analysis not checked.
- OPA: version and the testing doc only; my Rego example was not run.
- Open requirements-traceability schemas (OSLC, ReqIF), tree diff algorithms, contract/policy analysis projects: not researched.
- Celonis object-centric model and Process Intelligence Graph, `BPMN_CONFORMS` details: docs are behind sign-in; only the older PQL `CONFORMANCE` page was read.
- Signavio, Glean, ServiceNow, Regology: search-result summaries only (ServiceNow article returned 403). Archer, Ascent, IBM, ARIS, Confluence, SharePoint: nothing.
- Licences of grep-ast and the tree-sitter grammars were not read.
- The AGPL assessment is a caution, not legal advice.
