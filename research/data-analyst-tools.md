# Data analyst tools: what the source code actually does

Research round 2, 2026-12-07. Round 1 read documentation only; this round read source where source exists.

**How to read the labels.** Every claim carries one of three marks:

- **[S: path]** read in source at the commit listed in section 1. Paths are relative to the repository root.
- **[D: url]** read in public documentation on 2026-12-07.
- **[U]** unverified: recalled or inferred, not read in this round.

Nothing downloaded was run, installed or imported. Source was read with `grep`, `sed` and `python3 -I` with `ast`/`json` only.

---

## 1. Inventory

| Tool | Licence | Where the code is | Version / commit read | What it is |
|---|---|---|---|---|
| Vanna | MIT | github.com/vanna-ai/vanna | 2.0.2, `365d061` (2026-02-02) | Agent with `run_sql`, chart and memory tools; the older RAG trainer lives on under `src/vanna/legacy` |
| WrenAI (current) | Apache-2.0 for `core/`, `sdk/`, `skills/` | github.com/Canner/WrenAI | `wrenai` 0.18.0, `9907739` (2026-12-02) | Semantic engine (MDL) plus CLI and MCP server; the agent is whatever client connects |
| WrenAI v1 (`wren-ai-service`) | AGPL-3.0 | same repo, tag `v1-final` | `e42b8d0` (2026-05-04) | The old fixed pipeline: intent, retrieval, generation, dry run, correction |
| LangChain SQL toolkit | MIT | github.com/langchain-ai/langchain-community | 0.4.2, `f425a3e` | Four SQL tools and a ReAct prompt |
| LlamaIndex NL-to-SQL | MIT [U: licence file not opened] | github.com/run-llama/llama_index | core 0.14.27, `abf5e30` | One-shot text-to-SQL retriever with table, row and column-value retrieval |
| dbt-semantic-interfaces | Apache-2.0 | github.com/dbt-labs/dbt-semantic-interfaces | 0.10.5, `c2ba16a` | The MetricFlow semantic model and metric schema |
| MetricFlow | Apache-2.0 (LICENSE at this commit) | github.com/dbt-labs/metricflow | `4dd212b` | Compiles metric queries to SQL; holds the join rules |
| dbt MCP server | Apache-2.0 | github.com/dbt-labs/dbt-mcp | `866775a` (2026-12-04) | 63 tools in 9 toolsets over dbt Platform and the dbt CLI |
| Dataherald | Apache-2.0 | github.com/Dataherald/dataherald | `f894618` (2024-07-11, last commit) | NL-to-SQL engine with golden SQL, instructions, scanner, fine-tuning. No longer maintained |
| Postgres MCP Pro | MIT | github.com/crystaldba/postgres-mcp | 0.3.0, `03c9b31` | Postgres MCP server with a parse-tree read-only mode |
| Cube | Apache-2.0 (backend), MIT (client) | github.com/cube-js/cube | 1.8.37, `d4af8e8` | Semantic layer with REST, SQL and dry-run APIs |
| sqlglot | MIT | github.com/tobymao/sqlglot | `c8f86a3` (2026-12-04); latest tag v30.38.0 | SQL parser, qualifier, optimiser, lineage |
| Great Expectations | Apache-2.0 | github.com/great-expectations/great_expectations | 1.25.0, `e08d1a8` | Expectations, suites, checkpoints, actions |
| Soda Core | **Elastic License 2.0** | github.com/sodadata/soda-core | 4.33.1rc0, `f779641` | Data contracts in YAML with checks and thresholds |
| Elementary (dbt package) | Apache-2.0 | github.com/elementary-data/dbt-data-reliability | 0.26.1, `09516ff` | Anomaly, freshness, volume and schema-change tests as dbt macros |
| OpenLineage | Apache-2.0 | github.com/OpenLineage/OpenLineage | spec 2-0-2, `eb23133` | Lineage event standard |
| DataHub | Apache-2.0 | github.com/datahub-project/datahub (sparse checkout of the PDL models) | `3e7aa6e` | Metadata catalogue entity model |

Two licence facts matter for reuse. The WrenAI pipeline code is AGPL-3.0 and must not be copied; the current WrenAI engine and CLI are Apache-2.0 and can be. Soda Core 4 is under the Elastic License 2.0, not Apache.

---

## 2. Open-source tools

### 2.1 Vanna 2 (agent)

**(a) Tools** [S: `src/vanna/tools/*.py`, `src/vanna/capabilities/sql_runner/models.py`]

| Name | Parameters | Returns to the model |
|---|---|---|
| `run_sql` | `sql: str` | CSV text cut at 1,000 characters, plus `Results saved to file: query_results_<8 hex>.csv`. Metadata holds `row_count`, `columns`, `query_type`, `results`, `output_file` |
| `visualize_data` | `filename: str`, `title: str?` | A chart; the tool picks the chart type itself |
| `search_saved_correct_tool_uses` | `question`, `limit=10`, `similarity_threshold=0.7`, `tool_name_filter?` | Past (question, tool, args) triples with a score |
| `save_question_tool_args` | `question`, `tool_name`, `args: dict` | "Successfully saved usage pattern for '…' tool" |
| `save_text_memory` | `content: str` | Confirmation |
| `search_files`, `list_files`, `read_file`, `write_file`, `edit_file` | file arguments | File contents or matches |
| `run_python_file`, `pip_install` | `filename`, `arguments`, `timeout_seconds`; `packages`, `upgrade`, `extra_args` | Process output |

Every tool returns a `ToolResult` with `success`, `result_for_llm`, `ui_component`, `error`, `metadata` [S: `src/vanna/core/tool/models.py`]. The split between `result_for_llm` (a short string) and `ui_component` (the full table for the person) is the same split our plan makes.

**(b) Context given to the model.** The system prompt is built from the tool names. When the memory tools are present it adds a mandatory workflow [S: `src/vanna/core/system_prompt/default.py`]:

```
• BEFORE executing any tool (run_sql, visualize_data, or calculator), you MUST first call
  search_saved_correct_tool_uses with the user's question ...
• AFTER successfully executing a tool that produces correct and useful results, you MUST call
  save_question_tool_args to save the successful pattern for future use.
```

A context enhancer then searches text memories with the user's message (`limit=5`) and appends them under `## Relevant Context from Memory` [S: `src/vanna/core/enhancer/default.py`]. No schema is put in the prompt by default: the agent learns the schema from memory or by querying.

**(c) Stored objects** [S: `src/vanna/capabilities/agent_memory/models.py`]

- `ToolMemory`: `memory_id`, `question`, `tool_name`, `args`, `timestamp`, `success`, `metadata`.
- `TextMemory`: `memory_id`, `content`, `timestamp`.
- Search results add `similarity_score` and `rank`.

"Tool memory" is therefore a verified example generalised to any tool: the question plus the exact arguments that worked.

**(d) Loop and controls.** `AgentConfig.max_tool_iterations = 10`, `temperature = 0.7`, `max_tokens = None` [S: `src/vanna/core/agent/config.py`]. Tools carry `access_groups`, and a registry hook `transform_args(tool, args, user, context)` may rewrite arguments or return a `ToolRejection`; its docstring names row-level security as the use [S: `src/vanna/core/registry.py`]. There is an evaluation module with `TestCase` and `ExpectedOutcome` (`tools_called`, `tools_not_called`, `final_answer_contains`, `max_execution_time_ms`) [S: `src/vanna/core/evaluation/base.py`].

**Safety gap.** `run_sql` does not check that the statement is read-only. It only reads the first word to choose how to format the result (`query_type = args.sql.strip().upper().split()[0]`) and has a branch that reports "row(s) affected" [S: `src/vanna/tools/run_sql.py`].

### 2.2 Vanna legacy (RAG trainer)

[S: `src/vanna/legacy/base/base.py`]

- **Three training kinds**: `add_ddl(ddl)`, `add_documentation(documentation)`, `add_question_sql(question, sql)`. Retrieval mirrors them: `get_related_ddl`, `get_related_documentation`, `get_similar_question_sql`.
- **Prompt assembly** (`get_sql_prompt`): a system message `You are a {dialect} expert…`, then DDL, then documentation, each added until an approximate budget of `max_tokens = 14000` is reached. Question-SQL pairs are added as alternating user and assistant messages, not as text in the system prompt.
- **Response guidelines** include: "If the provided context is almost sufficient but requires knowledge of a specific string in a particular column, please generate an intermediate SQL query to find the distinct strings in that column. Prepend the query with a comment saying intermediate_sql". The intermediate query only runs when `allow_llm_to_see_data=True`.
- **Validation**: `is_sql_valid` uses `sqlparse` and returns true if any statement has type `SELECT`. A batch of `SELECT 1; DROP TABLE x` passes.

### 2.3 WrenAI v1 pipeline (AGPL, read for design only)

**(a) Service calls rather than tools.** `AskRequest`: `query`, `mdl_hash`, `histories`, `ignore_sql_generation_reasoning`, `enable_column_pruning`, `use_dry_plan`, `allow_dry_plan_fallback`, `custom_instruction`. The result carries `status`, `rephrased_question`, `intent_reasoning`, `sql_generation_reasoning`, `type`, `retrieved_tables`, `response[{sql, type: "llm"|"view", viewId}]`, `invalid_sql`, `error{code: NO_RELEVANT_DATA | NO_RELEVANT_SQL | OTHERS}` [S: `wren-ai-service/src/web/v1/services/ask.py`].

**(b) Context format.** Schema reaches the model as DDL with JSON comments. A column is rendered as `-- {"alias": …, "description": …}` followed by `name type [PRIMARY KEY]`; a relationship as `-- {"condition": …, "joinType": …}` followed by `FOREIGN KEY (col) REFERENCES table(pk)` [S: `wren-ai-service/src/pipelines/common.py`, `src/pipelines/indexing/utils/helper.py`, `src/pipelines/indexing/db_schema.py`]. The user prompt has fixed sections in this order: `### DATABASE SCHEMA ###`, calculated-field, metric and JSON-field instructions, `### SQL FUNCTIONS ###`, `### SQL SAMPLES ###`, `### USER INSTRUCTIONS ###`, `### QUESTION ###`, `### REASONING PLAN ###` [S: `src/pipelines/generation/sql_generation.py`].

**(c) Stored objects.** `SqlPair`: `id`, `sql`, `question`. `Instruction`: `id`, `instruction`, `questions[]`, `is_default`, `scope: "sql" | "answer" | "chart"` [S: `src/pipelines/indexing/sql_pairs.py`, `src/web/v1/services/instructions.py`]. An instruction is retrieved by matching the question against its `questions`, unless `is_default` makes it always apply.

**(d) Pipeline, in order** [S: `src/web/v1/services/ask.py`, `src/config.py`]

1. `historical_question`: if a stored question matches at similarity 0.9 or more, return its SQL and stop.
2. `sql_pairs_retrieval` and `instructions_retrieval` in parallel (both threshold 0.7).
3. `intent_classification` returns `MISLEADING_QUERY`, `TEXT_TO_SQL`, `GENERAL` or `USER_GUIDE`, a `rephrased_question`, and reasoning of at most 20 words. Three of the four intents end without SQL.
4. `db_schema_retrieval`: top `table_retrieval_size = 10` tables, `table_column_retrieval_size = 100` columns. Columns are pruned by a model call only when the DDL token count exceeds the context window or `enable_column_pruning` is set [S: `src/pipelines/retrieval/db_schema_retrieval.py`]. No documents means error `NO_RELEVANT_DATA`.
5. `sql_generation_reasoning` writes a plan first (a separate variant for follow-ups).
6. `sql_functions` retrieval, then `sql_generation`.
7. Post-processing validates by engine dry run with `limit=1`, or by `dry_plan`, which needs no database [S: `src/pipelines/generation/utils/sql.py`, class `SQLGenPostProcessor`].
8. On failure: up to `max_sql_correction_retries = 3` rounds of `sql_diagnosis` then `sql_correction`. A failure of type `TIME_OUT` is not retried.

Other limits: `max_histories = 5`, `engine_timeout = 30.0`, `query_cache_ttl = 3600`.

### 2.4 WrenAI current (Apache-2.0)

**(a) MCP tools** [S: `core/wren/src/wren/mcp_server.py`]

| Name | Parameters | Returns |
|---|---|---|
| `run_sql` | `sql`, `limit?` | `{columns, rows, row_count, truncated}`. Default 1,000 rows, hard maximum 10,000; truncation is detected by fetching limit + 1 |
| `dry_run` | `sql` | `{ok: true}` or the engine error |
| `dry_plan` | `sql` | The expanded target-dialect SQL, with no database connection |
| `query_cube` | `cube`, `measures[]`, `dimensions[]`, `time_dimension`, `filters[]`, `order_by[]`, `limit`, `offset`, `sql_only` | Rows, or the SQL only |
| `get_mdl`, `list_models`, `describe_model(name)`, `list_cubes`, `describe_cube(name)` | — | Semantic model parts |
| `get_data_source`, `list_functions`, `get_instructions`, `describe_schema`, `list_knowledge` | — | Context |
| `get_context` | `question`, `limit=5`, `item_type?`, `model_name?` | Schema items relevant to the question |
| `recall_queries` | `question`, `limit=3` | Similar stored question-SQL pairs |
| `list_stored_queries` | `source?`, `limit?` | All stored pairs |
| `store_query` | `nl_query`, `sql_query`, `datasource?`, `tags?` | Registered only when the server allows writes |

The server also publishes a `wren_workflow` prompt that lists the order: read the model, `get_instructions`, `recall_queries`, write SQL, `dry_run`, `run_sql`, "For named metrics, prefer `query_cube` over hand-written aggregate SQL", then optionally `store_query`.

**(b) Semantic model (MDL)** [S: `core/wren-mdl/mdl.schema.json`]

- Root: `catalog`, `schema`, `dataSource`, `models`, `relationships`, `cubes`, `views`, `enumDefinitions`.
- `models[]`: `name`, `tableReference{catalog, schema, table}` or `refSql`, `columns`, `primaryKey`, `uniqueKeys`, `rowLevelAccessControls[{name, requiredProperties, condition}]`, `properties`.
- `column`: `name`, `type`, `relationship`, `isCalculated`, `notNull`, `expression`, `isHidden`, `columnLevelAccessControl{name, operator, requiredProperties, threshold}`, `properties`.
- `relationships[]`: `name`, `models`, `joinType` (`ONE_TO_ONE`, `ONE_TO_MANY`, `MANY_TO_ONE`, `MANY_TO_MANY`), `condition`.
- `cubes[]`: `name`, `baseObject`, `measures[{name, expression, type, description}]`, `dimensions`, `timeDimensions`, `hierarchies`.
- `views[]`: `name`, `statement`.
- The v1 schema had `metrics[]` with `baseObject`, `dimension`, `measure`, `timeGrain{name, refColumn, dateParts}` instead of cubes [S: `wren-mdl/mdl.schema.json` at `v1-final`].

**(c) Memory tables** [S: `core/wren/src/wren/memory/store.py`]

- `schema_items`: `text`, `vector`, `item_type`, `model_name`, `item_name`, `data_type`, `expression`, `is_calculated`, `mdl_hash`, `indexed_at`.
- `query_history`: `text`, `vector`, `nl_query`, `sql_query`, `datasource`, `created_at`, `tags`.

The `mdl_hash` on each schema item is how the index knows it is stale.

**(d) How SQL is rewritten.** The model writes SQL against model names. The engine expands it: catalogue and schema resolution, relationship joins inlined as CTEs, policy filters injected, column-level access enforced; a wrong column name fails at plan time and returns the available columns [D: `docs/core/concepts/correctness.md` in the repo]. The Rust planner itself was not read line by line [U for internals].

**(e) Read-only check — the best one found** [S: `core/wren/src/wren/read_only.py`]

```python
statements = parse(sql, dialect=dialect)
if len(statements) != 1: raise NotReadOnlyError(...)
if any(isinstance(n, (exp.DML, exp.DDL, exp.Command, exp.Into, exp.Lock)) for n in statement.walk()): raise ...
if not isinstance(statement, (exp.Select, exp.Union, exp.Intersect, exp.Except)): raise ...
for node in nodes:
    if isinstance(node, exp.Func) and (isinstance(node, exp.Anonymous) or node.key not in _FUNCTIONS): raise ...
```

Four rules: exactly one statement; no write, DDL, command, `SELECT INTO` or lock anywhere in the tree; the root must be a query; every function must be on an allow-list of about 90 names, and unknown or schema-qualified functions are refused. A separate error, `NoSourceTablesError`, refuses a query that reads no table, "so its values cannot come from the data". A small helper, `is_exploratory`, marks a bare `SELECT` with no `WHERE`, `GROUP BY`, `HAVING` or aggregate so it is not offered for saving [S: `core/wren/src/wren/sql_classify.py`].

### 2.5 LangChain SQL toolkit

**(a) Tools** [S: `libs/community/langchain_community/tools/sql_database/tool.py`, `agent_toolkits/sql/toolkit.py`]

| Name | Parameters | Returns |
|---|---|---|
| `sql_db_list_tables` | `tool_input: ""` | Comma-separated table names |
| `sql_db_schema` | `table_names: str` (comma-separated) | `CREATE TABLE` text plus sample rows |
| `sql_db_query_checker` | `query: str` | The query, rewritten by a model if it finds a mistake |
| `sql_db_query` | `query: str` | Rows, or the error message as a string |

**(b) Context.** `sql_db_schema` returns the compiled `CREATE TABLE`, optional `Column Comments: {...}`, optional indexes, and `sample_rows_in_table_info = 3` rows inside a `/* … */` block. Cell values are cut at `max_string_length = 300`. `include_tables`, `ignore_tables` and `custom_table_info` control the surface [S: `utilities/sql_database.py`].

**(d) Loop.** Defaults `top_k = 10`, `max_iterations = 15` [S: `agent_toolkits/sql/base.py`]. The checker is a model reading a fixed list of eight mistakes ("Using NOT IN with NULL values", "Using UNION when UNION ALL should have been used", "Using BETWEEN for exclusive ranges", …) [S: `tools/sql_database/prompt.py`]. Read-only is a sentence in the prompt: "DO NOT make any DML statements" [S: `agent_toolkits/sql/prompt.py`]. Nothing enforces it.

### 2.6 LlamaIndex NL-to-SQL

[S: `llama-index-core/llama_index/core/indices/struct_store/sql_retriever.py`, `objects/table_node_mapping.py`, `utilities/sql_wrapper.py`, `prompts/default_prompts.py`]

- No tools; one model call. `NLSQLRetriever` parameters: `tables`, `context_query_kwargs`, `table_retriever`, `rows_retrievers`, `cols_retrievers`, `context_str_prefix`, `sql_parser_mode`, `handle_sql_errors=True`, `sql_only=False`.
- `SQLTableSchema` holds only `table_name` and `context_str`. The table index is a vector index over these.
- Table text format: `Table '{table_name}' has columns: {columns}, with comment: (…) {foreign_keys}.` then ` The table description is: …`.
- Two retrieval extras worth copying: `rows_retrievers` adds "Here are some relevant example rows", and `cols_retrievers` adds "Here are some relevant values of text columns" — value lookup per column, driven by the question.
- No validation, no correction, no read-only check.

### 2.7 dbt: MetricFlow spec and the MCP server

**Semantic model and metric fields** [S: `dbt_semantic_interfaces/implementations/*.py`, `type_enums/*.py`]

- `SemanticModel`: `name`, `defaults{agg_time_dimension}`, `description`, `node_relation`, `primary_entity`, `entities`, `measures`, `dimensions`, `label`, `config`.
- `Entity`: `name`, `type` (`foreign`, `natural`, `primary`, `unique`), `role`, `expr`.
- `Dimension`: `name`, `type` (`categorical`, `time`), `is_partition`, `type_params{time_granularity, validity_params{is_start, is_end}}`, `expr`.
- `Measure`: `name`, `agg` (`sum`, `min`, `max`, `count_distinct`, `sum_boolean`, `average`, `percentile`, `median`, `count`), `expr`, `agg_params`, `non_additive_dimension{name, window_choice, window_groupings}`, `agg_time_dimension`.
- `Metric`: `name`, `description`, `type` (`simple`, `ratio`, `cumulative`, `derived`, `conversion`), `type_params`, `filter`, `label`, `time_granularity`.
- `MetricTypeParams`: `measure`, `numerator`, `denominator`, `expr`, `window`, `grain_to_date`, `metrics`, `conversion_type_params`, `cumulative_type_params`, `join_to_timespine`, `fill_nulls_with`, `is_private`.
- `MetricInput`: `name`, `filter`, `alias`, `offset_window`, `offset_to_grain`.
- `SavedQuery`: `name`, `query_params{metrics, group_by, order_by, limit, where}`, `exports[{name, config{export_as, schema_name, alias}}]`, `tags`.

**Join rule** [S: `metricflow_semantics/model/semantics/semantic_model_join_evaluator.py`]. Joins are allowed or refused by the entity types on each side. Anything joining *to* a `foreign` entity is refused, and so is `natural` to `natural`. Allowed joins all land on a `primary`, `unique` or `natural` key. `MAX_JOIN_HOPS = 2`. The code comment says: "Valid joins are the non-fanout joins."

**MCP server: complete tool list** [S: `src/dbt_mcp/tools/tool_names.py`, `tools/toolsets.py`, per-area `tools.py`]. Tools that read dbt Platform also take `project_id`.

| Toolset | Tool | Parameters |
|---|---|---|
| semantic_layer | `list_metrics` | `search`, `meta_filter`, `page_num`, `page_size` |
| | `list_saved_queries` | `search`, `page_num`, `page_size` |
| | `get_dimensions` | `metrics[]`, `search`, `page_num`, `page_size` |
| | `get_entities` | `metrics[]`, `search`, `page_num`, `page_size` |
| | `get_dimension_values` | `dimension`, `metrics[]?`, `limit` |
| | `query_metrics` | `metrics[]`, `group_by[{name, type, grain}]`, `order_by[{name, descending, grain}]`, `where`, `limit` |
| | `get_metrics_compiled_sql` | same as `query_metrics`; returns SQL without running it |
| sql | `execute_sql` | `sql` (proxied to dbt Platform; schema not in this repo, argument seen in `tests/integration/proxied_tools`) |
| | `text_to_sql` | `text` (same caveat) |
| discovery | `get_mart_models`, `get_all_models` | `limit`, `after` |
| | `get_node_details` | `resource_type`, `name`, `unique_id` |
| | `get_model_details`, `get_model_parents`, `get_model_children`, `get_model_health` | `name`, `unique_id` |
| | `get_model_performance` | `name`, `unique_id`, `num_runs`, `include_tests` |
| | `get_lineage` | `unique_id`, `types`, `depth`, `direction`, `limit` |
| | `get_all_sources` | `source_names`, `unique_ids`, `limit`, `after` |
| | `get_source_details`, `get_exposure_details`, `get_macro_details`, `get_seed_details`, `get_semantic_model_details`, `get_snapshot_details`, `get_test_details` | `name`, `unique_id` |
| | `get_exposures` | `limit`, `after` |
| | `get_all_macros` | `package_names`, `return_package_names_only`, `include_default_dbt_packages`, `limit`, `after` |
| | `search_public_mesh_models` | `project_ids`, `query`, `relation`, `limit` |
| | `get_related_models`, `search` | proxied; parameters not in repo. `search` is marked "not generally available yet" |
| dbt_cli | `build`, `run`, `clone` | `node_selection`, `yml_selector`, `is_full_refresh`, … |
| | `compile`, `test`, `list` | `node_selection`, `yml_selector` (+ `vars`, `resource_type`) |
| | `show` | `sql_query`, `limit=5` |
| | `docs`, `parse` | none |
| | `get_lineage_dev`, `get_node_details_dev` | not read |
| admin_api | `list_projects`, `list_jobs`, `get_job_details`, `trigger_job_run`, `list_jobs_runs`, `get_job_run_details`, `cancel_job_run`, `retry_job_run`, `list_job_run_artifacts`, `get_job_run_artifacts`, `get_job_run_error` | ids, paging, `jq_filter` on artifacts |
| dbt_codegen | `generate_source`, `generate_model_yaml`, `generate_staging_model` | not read |
| dbt_lsp | `get_column_lineage`, `fusion.compile_sql`, `fusion.get_column_lineage` | not read |
| product_docs | `search_product_docs(query)`, `get_product_doc_pages(paths, query)` | |
| mcp_server_metadata | `get_mcp_server_version`, `get_mcp_server_branch` | |

Return shapes: `MetricToolResponse{name, type, label, description, metadata, dimensions, entities}`; `DimensionToolResponse{name, type, description, label, granularities, metadata}`; `SavedQueryToolResponse{name, label, description, metrics, group_by, where}` [S: `src/dbt_mcp/semantic_layer/types.py`].

Tool descriptions are long prompts with worked examples. `query_metrics` tells the model to reference filters as `{{ Dimension('name') }}` and `{{ TimeDimension('name', 'grain') }}`, to use `yyyy-mm-dd`, to make a small-limit query first, and **not** to call the tool when the question cannot be answered with the listed metrics, but to suggest a nearby answerable question. `get_model_health` tells the model to rate a model healthy, questionable or unhealthy from `lastRunStatus` and source `freshnessStatus` before answering with its data [S: `src/dbt_mcp/prompts/semantic_layer/query_metrics.md`, `prompts/discovery/get_model_health.md`].

**Source freshness config** [D: https://docs.getdbt.com/reference/resource-properties/freshness]: `freshness.warn_after{count, period}`, `freshness.error_after{count, period}`, `freshness.filter`, `loaded_at_field`, `loaded_at_query`; `period` is `minute`, `hour` or `day`. The check selects `max(loaded_at_field)` and the current time; without the field dbt uses warehouse metadata.

### 2.8 Dataherald

**(a) Agent tools** [S: `services/engine/dataherald/sql_generator/dataherald_sqlagent.py`]: `SystemTime`, `SqlDbQuery`, `GetAdminInstructions`, `DbTablesWithRelevanceScores`, `DbColumnEntityChecker`, `DbRelevantTablesSchema`, `DbRelevantColumnsInfo`, `FewshotExamplesRetriever` (input: the number of examples wanted).

**(b) Plan in the prompt** [S: `utils/agent_prompts.py`]: fetch few-shot examples; fetch admin instructions; find tables with scores; read schemas; read column info; get the system time ("Using `current_date()` … is banned"); "For string columns, always use the DbColumnEntityChecker tool to make sure the entity values are present"; write and execute. The prompt also requires in-line SQL comments explaining each clause.

**(c) Stored objects** [S: `dataherald/types.py`, `db_scanner/models/types.py`]

- `GoldenSQL`: `id`, `prompt_text`, `sql`, `db_connection_id`, `created_at`, `metadata`.
- `Instruction`: `id`, `instruction`, `db_connection_id`, `created_at`, `metadata`.
- `TableDescription`: `db_connection_id`, `schema_name`, `table_name`, `description`, `table_schema`, `columns`, `examples`, `last_schema_sync`, `status` (`NOT_SCANNED`, `SYNCHRONIZING`, `DEPRECATED`, `SCANNED`, `FAILED`), `error_message`.
- `ColumnDetail`: `name`, `is_primary_key`, `data_type`, `description`, `low_cardinality`, `categories`, `foreign_key{field_name, reference_table}`.
- `QueryHistory`: `db_connection_id`, `table_name`, `query`, `user`, `occurrences`.
- `SQLGeneration`: `prompt_id`, `finetuning_id`, `low_latency_mode`, `evaluate`, `intermediate_steps[{thought, action, action_input, observation}]`, `sql`, `status` (`VALID`, `INVALID`), `tokens_used`, `confidence_score`, `error`.
- `Finetuning`: `db_connection_id`, `schemas`, `status`, `base_llm`, `finetuning_file_id`, `finetuning_job_id`, `model_id`, `golden_sqls`.

The scanner stores distinct values as `categories` when a column has fewer than 60 of them (`MAX_CATEGORY_VALUE = 60`) and takes 3 sample rows [S: `db_scanner/sqlalchemy.py`]. A second evaluator asks a model for a 0–100 confidence score and subtracts 10 per detected mistake [S: `eval/simple_evaluator.py`].

**Safety.** `parser_to_filter_commands` rejects a statement if a top-level `sqlparse` token is one of `DROP, DELETE, UPDATE, INSERT, GRANT, REVOKE, ALTER, TRUNCATE, MERGE, EXECUTE, CREATE` [S: `sql_database/base.py`]. This is a deny-list on tokens, weaker than a tree allow-list.

### 2.9 Postgres MCP Pro

**(a) Tools** [S: `src/postgres_mcp/server.py`]: `list_schemas()`, `list_objects(schema_name, object_type)`, `get_object_details(schema_name, object_name, object_type)`, `execute_sql(sql)`, `explain_query(sql, analyze, hypothetical_indexes)`, `get_top_queries(sort_by, limit)`, `analyze_workload_indexes(max_index_size_mb, method)`, `analyze_query_indexes(queries, max_index_size_mb, method)`, `analyze_db_health(health_type)`.

**(d) Safety, three layers** [S: `src/postgres_mcp/sql/safe_sql.py`, `sql/sql_driver.py`]

1. Parse with `pglast` (the real Postgres parser). Statement types on an allow-list (`SelectStmt`, `ExplainStmt`, `VariableShowStmt`, …), node types on an allow-list, functions on an allow-list (`ALLOWED_FUNCTIONS`).
2. Run inside `BEGIN TRANSACTION READ ONLY`, then `ROLLBACK`.
3. A 30-second timeout in restricted mode.

It also refuses to run when the connection reports `standard_conforming_strings` off, because then the server would read string literals differently from the parser. The default access mode is `unrestricted`; restricted mode must be chosen.

### 2.10 Cube

[S: `packages/cubejs-schema-compiler/src/compiler/CubeValidator.ts`, `packages/cubejs-api-gateway/src/gateway.ts`]

- Cube keys: `name`, `sql`/`sqlTable`, `sqlAlias`, `dataSource`, `title`, `description`, `public`, `meta`, `joins`, `measures`, `dimensions`, `segments`, `preAggregations`, `accessPolicy`, `hierarchies`, `refreshKey`, `extends`.
- Join: `sql` and `relationship`, one of `one_to_one`, `one_to_many`, `many_to_one` (older names `has_one`, `has_many`, `belongs_to`). There is no many-to-many.
- Dimension: `aliases` ("Other names for this dimension"), `type` (`string`, `number`, `boolean`, `time`, `geo`), `primaryKey` ("Cube uses it to avoid counting measures twice across joins"), `public`, `title`, `description`, `suggestFilterValues`, `mask`, `format`, `meta`, `granularities`.
- Measure: `aliases`, `sql`, `type`, `filters`, `rollingWindow`, `cumulative`, `mask`, `drillMembers`, `format`, `meta`.
- `mask` is the value returned "when an access policy masks it": a constant or `{sql: …}`.
- Endpoints present: `/v1/load`, `/v1/sql`, `/v1/dry-run`, `/v1/meta`.
- Cube's AI API is a hosted product and is not in this repository [U].

### 2.11 sqlglot

[S: `sqlglot/optimizer/qualify.py`, `optimizer/optimizer.py`, `optimizer/qualify_columns.py`, `lineage.py`, `expressions/dml.py`, `expressions/ddl.py`]

**`qualify(expression, dialect, db, catalog, schema, expand_alias_refs=True, expand_stars=True, qualify_columns=True, allow_partial_qualification=False, validate_qualify_columns=True, quote_identifiers=True, identify=True, on_qualify=None, sql=None)`** runs, in order: `normalize_identifiers`, `qualify_tables`, optional `isolate_table_selects`, `qualify_columns` (expands `*` and alias references), `quote_identifiers`, and `validate_qualify_columns`, which raises `OptimizeError` naming the column, table, line and position when a column cannot be resolved. Given our dictionary as `schema`, this is plan step 3. `on_qualify` is called once per table, which is the hook for the allow-list.

**`optimize`** applies 14 rules: `qualify`, `pushdown_projections`, `normalize`, `unnest_subqueries`, `pushdown_predicates`, `optimize_joins`, `eliminate_subqueries`, `merge_subqueries`, `eliminate_joins`, `eliminate_ctes`, `quote_identifiers`, `annotate_types`, `canonicalize`, `simplify`. We need `qualify` and `annotate_types`; the rest rewrite the query and would make the saved SQL differ from what the person saw.

**`lineage(column, sql, schema, sources, dialect, scope, trim_selects, copy, on_node)`** returns a `Node` (`name`, `expression`, `source`, `downstream`, `source_name`, `reference_node_name`, `payload`); with `column=None` it returns every output column. Limits:

- It raises "Cannot build lineage, sql must be SELECT".
- It follows the select expressions only. Columns used in `WHERE`, `JOIN` or `GROUP BY` are not reported, so it gives OpenLineage's "direct" links and none of the "indirect" ones. Indirect links need our own walk over `traverse_scope`.
- It needs a schema to resolve `*` and unqualified columns.

**Statement type and read-only.** `exp.DML` is a trait of `Delete`, `Copy`, `Insert`, `Update`, `Merge`; `exp.DDL` of `Create` and `Insert`. `Drop`, `Alter`, `TruncateTable`, `Grant`, `Set` and `Use` carry neither trait, and anything sqlglot cannot parse fully becomes `exp.Command`. A deny-list built on `DML` and `DDL` therefore leaks. The safe form is the one WrenAI uses: require the root to be a query, then walk for `DML`, `DDL`, `Command`, `Into`, `Lock`, then allow-list functions.

### 2.12 Great Expectations

[S: `great_expectations/expectations/expectation_configuration.py`, `core/expectation_suite.py`, `core/validation_definition.py`, `checkpoint/checkpoint.py`, `core/expectation_validation_result.py`, `validator/validation_statistics.py`, `expectations/window.py`, `checkpoint/actions.py`]

- `ExpectationConfiguration`: `type`, `kwargs`, `meta`, `notes`, `description`, `severity` (`critical`, `warning`, `info`), `success_on_last_run`, `id`.
- `ExpectationSuite`: `name`, `expectations`, `suite_parameters`, `meta`, `notes`, `id`.
- `ValidationDefinition`: `name`, `data` (a batch definition), `suite`, `id`.
- `Checkpoint`: `name`, `validation_definitions`, `actions`, `result_format`, `id`.
- `ExpectationValidationResult`: `success`, `expectation_config`, `result`, `meta`, `exception_info`. `result` keys: `element_count`, `unexpected_count`, `unexpected_percent`, `partial_unexpected_list`, `partial_unexpected_counts`, `unexpected_index_list`, `unexpected_index_query`, `observed_value`.
- Suite result: `success`, `results`, `suite_name`, `suite_parameters`, `statistics{evaluated_expectations, successful_expectations, unsuccessful_expectations, success_percent}`, `meta{run_id, validation_time, checkpoint_name, batch_spec, …}`, `result_url`, `id`.
- `result_format`: `BOOLEAN_ONLY`, `BASIC`, `SUMMARY` (default), `COMPLETE`. This is the dial for how much failing data leaves the database.
- `Window{constraint_fn, parameter_name, range, offset{positive, negative}, strict}` is a threshold learned over the last `range` runs.
- Actions: Slack, PagerDuty, Teams, Opsgenie, Email, SNS, API, data docs.
- 66 files in `expectations/core`.

### 2.13 Soda Core 4

[S: `soda-core/src/soda_core/contracts/soda_data_contract_json_schema_1_0_0.json`, `contracts/contract_verification.py`, `contracts/impl/check_types/`, `README.md`]

Contract root: `dataset`, `description`, `filter`, `variables`, `columns`, `checks`. Check types: `schema`, `row_count`, `missing`, `invalid`, `duplicate`, `freshness`, `aggregate`, `metric`, `failed_rows`. Real syntax:

```yaml
dataset: postgres_ds/db/schema/dataset
checks:
  - schema:
  - row_count:
columns:
  - name: name
    checks:
      - missing:
          threshold:
            metric: percent
            must_be_less_than: 10
  - name: size
    checks:
      - invalid:
          valid_values: ['S', 'M', 'L']
```

Threshold keys: `metric`, `must_be`, `must_not_be`, `must_be_greater_than[_or_equal]`, `must_be_less_than[_or_equal]`, `must_be_between`, `must_be_not_between`, `level` (warn or fail), `additional`. Common check properties: `name`, `qualifier`, `attributes`, `threshold`, `filter`. `CheckOutcome`: `PASSED`, `FAILED`, `WARN`, `NOT_EVALUATED`, `EXCLUDED`. `CheckResult`: `check`, `outcome`, `threshold_value`, `diagnostic_metric_values`.

### 2.14 Elementary

[S: `macros/edr/system/system_utils/get_config_var.sql`, `macros/edr/data_monitoring/anomaly_detection/get_anomaly_scores_query.sql`, `macros/edr/tests/*.sql`, `macros/edr/data_monitoring/monitors/monitors.sql`, `macros/edr/data_monitoring/schema_changes/get_columns_changes_query.sql`]

- **Tests**: `volume_anomalies`, `freshness_anomalies`, `event_freshness_anomalies`, `column_anomalies`, `all_columns_anomalies`, `dimension_anomalies`, `schema_changes`, `schema_changes_from_baseline`, `json_schema`, `volume_threshold`, `data_freshness_sla`, `execution_sla`, `metric_stability`.
- **Monitors**: table `row_count`, `freshness`; any column `null_count`, `null_percent`, `not_null_percent`; string `min_length`, `max_length`, `average_length`, `missing_count`, `missing_percent`; numeric `min`, `max`, `zero_count`, `zero_percent`, and more.
- **Method**: a z-score. `anomaly_score = (metric_value - training_avg) / training_stddev`, flagged when its size passes `anomaly_sensitivity`. The expected band is `training_avg ± anomaly_sensitivity × training_stddev`. A zero standard deviation gives score 0 ("Stationary data").
- **Defaults**: `days_back = 14`, `anomaly_sensitivity = 3`, `backfill_days = 2`, `min_training_set_size = 7`, `anomaly_direction = "both"`, `ignore_small_changes{spike_failure_percent_threshold, drop_failure_percent_threshold} = none`, `fail_on_zero = false`.
- **Per-test parameters**: `timestamp_column`, `where_expression`, `time_bucket`, `seasonality`, `detection_delay`, `detection_period`, `training_period`, `exclude_detection_period_from_training`, `anomaly_exclude_metrics`.
- **Schema changes**: `column_added`, `column_removed`, `type_changed`.
- **Sensitive data**: `pii_tags = ["pii"]` with `disable_samples_on_pii_tags`; `test_sample_row_count = 5`.

### 2.15 OpenLineage and DataHub

**OpenLineage** [S: `spec/OpenLineage.json`, `spec/facets/ColumnLineageDatasetFacet.json`, `DataQualityAssertionsDatasetFacet.json`, `DataQualityMetricsInputDatasetFacet.json`]

- `RunEvent`: `eventType` (`START`, `RUNNING`, `COMPLETE`, `ABORT`, `FAIL`, `OTHER`), `eventTime`, `producer`, `schemaURL`, `run{runId, facets}`, `job{namespace, name, facets}`, `inputs[]`, `outputs[]`. A dataset is `{namespace, name, facets}`.
- Column lineage facet 1-2-0: `fields.<output column>.inputFields[{namespace, name, field, transformations[{type: DIRECT | INDIRECT, subtype, description, masking}]}]`, and a top-level `dataset[]` of input fields for lineage "that affects the whole dataset. This includes filtering, sorting, grouping (aggregates), joining, window functions". `transformationDescription` and `transformationType` are deprecated.
- Quality facets: assertions `{assertion, success, column, severity, name}`; metrics `rowCount`, `bytes`, `lastUpdated`, `columnMetrics.<col>{nullCount, distinctCount, sum, count, min, max, quantiles}`.

**DataHub** [S: `metadata-models/src/main/pegasus/com/linkedin/{schema,dataset,glossary,common}/*.pdl`]

- `SchemaField`: `fieldPath`, `nullable`, `description`, `label`, `type`, `nativeDataType`, `globalTags`, `glossaryTerms`, `isPartOfKey`, `isPartitioningKey`.
- `SchemaMetadata`: `hash`, `fields`, `primaryKeys`, `foreignKeys`.
- `DatasetFieldProfile`: `uniqueCount`, `uniqueProportion`, `nullCount`, `nullProportion`, `min`, `max`, `mean`, `median`, `stdev`, `quantiles`, `distinctValueFrequencies`, `histogram`, `sampleValues`.
- `GlossaryTermInfo`: `name`, `definition`, `parentNode`, `termSource`, `sourceRef`, `sourceUrl`.
- `Owner`: `owner`, `type` (`TECHNICAL_OWNER`, `BUSINESS_OWNER`, `DATA_STEWARD`, …), `source`.
- `FineGrainedLineage`: `upstreamType`, `upstreams`, `downstreamType`, `downstreams`, `transformOperation`, `confidenceScore = 1.0`, `query`.
- `Deprecation`: `deprecated`, `decommissionTime`, `note`, `actor`, `replacement`.

---

## 3. Commercial tools (public documentation only)

**Snowflake Cortex Analyst**

- Model keys [D: https://docs.snowflake.com/en/user-guide/views-semantic/semantic-view-yaml-spec]: top level `name`, `description`, `tables`, `relationships`, `variables`, `metrics`, `verified_queries`, `custom_instructions`, `module_custom_instructions{sql_generation, question_categorization}`, `max_staleness`, `tags`. Table: `base_table`, `primary_key`, `unique_keys`, `dimensions`, `time_dimensions`, `facts`, `metrics`, `filters`. Dimension: `synonyms`, `description`, `expr`, `data_type`, `sample_values`, `is_enum`, `cortex_search_service`. Metric: `access_modifier` (`public_access`, `private_access`), `non_additive_dimensions{table, dimension, sort_direction, null_order}`, `using_relationships`. Relationship: `left_table`, `right_table`, `relationship_columns{left_column, right_column, type: asof | range}`. Verified query: `name`, `question`, `sql`, `verified_at`, `verified_by`, `use_as_onboarding_question`.
- API [D: https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-analyst/rest-api]: `POST /api/v2/cortex/analyst/message` with `messages[]`, one of `semantic_model_file`, `semantic_model`, `semantic_models`, `semantic_view`, and `stream`. The response has `request_id`, `message.content[]` blocks of type `text`, `sql` (`statement`, `confidence.verified_query_used{name, question, sql, verified_at, verified_by}`) or `suggestions`; `warnings[]`; `response_metadata{model_names, cortex_search_retrieval, question_category}`. A SQL block and a suggestions block never appear together: the service either answers or proposes questions it can answer.
- Feedback: `POST /api/v2/cortex/analyst/feedback` with `request_id`, `positive`, `feedback_message`.
- The API returns SQL; the caller runs it.

**Databricks Genie** (the documentation now calls a space an "agent")

- Setup [D: https://docs.databricks.com/aws/en/genie/set-up]: up to 50 tables, views or metric views; a default SQL warehouse; general instructions; example SQL queries; SQL functions; common questions.
- Knowledge store [D: https://docs.databricks.com/aws/en/genie/knowledge-store]: column descriptions and synonyms; hidden columns; join relationships (left table, right table, join condition, type many-to-one, one-to-many or one-to-one); SQL expressions of three kinds (filters, measures, fields), each with name, code, synonyms, instructions. Limits: 200 knowledge snippets, 100 instructions. Entity matching holds up to 120 columns, 1,024 distinct values each, 127 characters per value, string columns only. Tables with a row filter and columns with a mask are excluded from value sampling.
- Benchmarks [D: https://docs.databricks.com/aws/en/genie/benchmarks]: up to 500 questions, each with an optional gold SQL answer. Rated Good when the SQL matches or the result set matches (row order ignored, numbers equal to four significant digits). Rated Bad on empty result, error, extra columns or a different single cell. Otherwise "Manual review needed". Only the first 5,000 rows are compared.
- API [D: https://docs.databricks.com/api/workspace/genie/startconversation]: `POST /api/2.0/genie/spaces/{space_id}/start-conversation`; `POST …/conversations/{id}/messages` with `content`; `GET …/messages/{message_id}`; `GET …/attachments/{attachment_id}/query-result`; `POST …/execute-query`; `POST …/feedback`. Message `status`: `FETCHING_METADATA`, `FILTERING_CONTEXT`, `ASKING_AI`, `PENDING_WAREHOUSE`, `EXECUTING_QUERY`, `COMPLETED`, `FAILED`, `CANCELLED`, `QUERY_RESULT_EXPIRED`. Attachments: `text{content, purpose}`, `query{title, query, description, statement_id, query_result_metadata{row_count, is_truncated}, thoughts}`, `suggested_questions`. Feedback `rating`: `POSITIVE`, `NEGATIVE`, `NONE`.
- Feedback buttons are "Yes", "Fix it", "Request review". "Feedback alone doesn't change agent behavior."

**Hex** [D: https://learn.hex.tech/docs/connect-to-data/semantic-models/semantic-authoring/modeling-specification]. Model: `id`, `base_sql_table` or `base_sql_query`, `measures`, `dimensions`, `relations`, `visibility`. Dimension: `type`, `expr_sql`, `expr_calc`, `unique`. Measure: `func` (`count`, `count_distinct`, `sum`, `avg`, `median`, …), `of`, `filters`, `func_sql`, `func_calc`, `semi_additive`. Relation: `target`, `type` (`many_to_one`, `one_to_many`, `one_to_one`), `join_sql`. Visibility: `public`, `internal`, `private`. Models sync from Cube, dbt MetricFlow and Snowflake semantic views (search result summary of learn.hex.tech). Scheduled runs, app publishing and endorsement were not read [U].

**Metabase**

- Alerts [D: https://www.metabase.com/docs/latest/questions/alerts]: three kinds — results (fires when the question returns any row), goal line, progress bar. Schedule by minute, hour, day, week, month or cron. Sent to email, Slack or webhook. "Only send the alert once" deletes the alert after firing. Deleting the question deletes its alerts.
- Metabot [D: https://www.metabase.com/docs/latest/ai/metabot]: builds charts through the query builder; in the SQL editor it writes SQL and does not run it. Without a named table it checks only the first 100 tables. An admin can restrict search to one collection. The glossary supplies terms. No automated validation is described.

**Monte Carlo** [D: https://docs.getmontecarlo.com/docs/monitors-as-code, https://docs.getmontecarlo.com/docs/metric]. YAML monitor kinds: `table`, `json_schema`, `metric`, `metric_comparison`, `bulk_monitor`, `validation`, `custom_sql`, `job`, `query_performance`, and four `agent_*` kinds. Metric monitor: metrics such as `NULL_RATE`, `UNIQUE_COUNT`, `NUMERIC_MEAN`, `ROW_COUNT_CHANGE`, `TIME_SINCE_LAST_ROW_COUNT_CHANGE`; `alert_conditions` with operators `AUTO`, `AUTO_HIGH`, `AUTO_LOW`, `GT`, `GTE`, `LT`, `LTE`, `EQ`, `NEQ`, `INSIDE_RANGE`, `OUTSIDE_RANGE`, and `NOOP` to collect without alerting; `sensitivity` `low`, `medium`, `high`; `segment_fields` (at most 5); `aggregate_time_field`, `aggregate_by`, `collection_lag`; `schedule` `fixed`, `dynamic` or `manual` with `interval_minutes` of at least 60; `audiences`, `failure_audiences`, `priority` `P1`–`P5`, `alert_grouping.group_into_open_alert`, `data_quality_dimension`. The number of data points needed before `AUTO` thresholds start is not stated on these pages.

**Datadog Data Observability** [D: https://docs.datadoghq.com/data_observability/quality_monitoring/]. Monitors for freshness, row count, column null count and uniqueness, and custom SQL that must return a column aliased `dd_value` and may `GROUP BY` to make one series per group. Thresholds are static or from historical baselines. Sources: Snowflake, Databricks, BigQuery, Redshift, ClickHouse Cloud, Glue, Athena, PostgreSQL.

**ThoughtSpot Spotter** [D: https://docs.thoughtspot.com/cloud/latest/spotter]. Built on the "relational search model"; Spotter 3 picks a data source across models. The coaching pages (reference questions, business terms) returned 404 and were not read [U].

**JetBrains DataGrip AI**. The overview page says database objects can be added to chat as context; which metadata is attached and whether rows are sent was not on the page [U].

**Julius, ChatGPT data analysis** [U]. Not read this round. From general knowledge they run model-written Python over an uploaded file in a sandbox, which is the opposite of our rule that the model never computes numbers.

---

## 4. Union feature checklist against our plan

"Plan" means an earlier version of the plan; its content is now in `HANDOFF.md` sections 8 and 11.

| Group | Capability | Our plan | Best implementation |
|---|---|---|---|
| Connect | Read-only database role | have (step 9) | Postgres MCP Pro |
| | Read-only transaction and server-side timeout as a second layer | partly (timeout only) | Postgres MCP Pro |
| | Refuse to run when parser and server would read the text differently | missing | Postgres MCP Pro |
| Profile / scan | Platform-computed nulls, distinct count, top values, min, max | have (`column.profile`) | DataHub `DatasetFieldProfile` |
| | Store value lists for low-cardinality columns at scan time | partly (enum flag, sample values) | Dataherald (`categories`, under 60 values) |
| | Scan status per table and last schema sync | partly | Dataherald `TableDescription.status` |
| | "Document this dataset" bootstrap | have (planned use case) | Hex modelling agent, Dataherald scanner |
| Define semantics | Metric with expression, filters, time column | have | MetricFlow |
| | Metric types cumulative and conversion; offset windows | missing (simple, ratio, derived only) | MetricFlow |
| | Non-additive: *which* dimension and which window choice | partly ("additive or not" flag only) | MetricFlow `non_additive_dimension`, Snowflake |
| | Column synonyms, description, sample values, enum flag | have | Snowflake semantic view |
| | Join path with relationship type | have, and measured by profiling, which no tool does | WrenAI MDL, Cube |
| | Reusable named filters and row-level expressions | partly (fixed filters inside a metric) | Genie SQL expressions, Snowflake `filters` |
| | Scoped instructions tied to trigger questions | partly (table note) | WrenAI `Instruction{questions, is_default, scope}` |
| | Hidden columns and private metrics | partly (allow-list) | Genie hidden columns, Hex `visibility` |
| Retrieve | Search definitions, examples, columns together | have (`catalog.search`) | WrenAI `get_context` |
| | Domain filter first, cap about seven tables, prune columns | have | WrenAI v1 (10 tables, 100 columns, token-triggered pruning) |
| | Exact-match shortcut: a near-identical past question returns its SQL | missing | WrenAI v1 (threshold 0.9) |
| | Map the user's word to a stored value ("Florida" to `FL`) | partly (`column.profile` top values) | Genie entity matching, dbt `get_dimension_values`, Dataherald `DbColumnEntityChecker` |
| Generate | Classify intent; refuse or ask instead of guessing | missing as a stage | WrenAI v1, Cortex Analyst `suggestions` |
| | Write a plan before SQL | missing (not required) | WrenAI v1 |
| | Structured metric query instead of free SQL | missing (views only) | dbt `query_metrics`, WrenAI `query_cube` |
| | Current date supplied by the platform | not stated | Dataherald `SystemTime` |
| Validate | Parse, single statement, root must be a query | have (steps 1–2) | WrenAI `read_only.py` |
| | Function allow-list | missing | WrenAI, Postgres MCP Pro |
| | Refuse a query that reads no table | missing | WrenAI `NoSourceTablesError` |
| | Resolve every name against the dictionary | have (step 3) | sqlglot `qualify` |
| | Join fan-out check | have (step 5) | MetricFlow join evaluator |
| | Metric used as defined | have (step 6), unique to us | — |
| | Dry run or plan as a tool the model can call without running | partly (inside `query.run` only) | WrenAI `dry_plan` / `dry_run`, dbt `get_metrics_compiled_sql` |
| | Bounded correction loop; no retry on timeout | missing (no cap stated) | WrenAI v1 (3 retries, diagnosis then correction) |
| Run | Row limit with truncation flag | have | WrenAI (limit + 1 probe) |
| | Short result to the model, full result to the person | have | Vanna `result_for_llm` / `ui_component` |
| | Per-user argument rewrite for row-level security | partly | Vanna `transform_args`, WrenAI `rowLevelAccessControls` |
| Explain | Say which verified example the answer used | missing | Cortex Analyst `verified_query_used` |
| | Compare two runs | have (`run.compare`), no open tool has it | — |
| | Health of upstream data before answering | have (warnings on `query.run`) | dbt `get_model_health` |
| Visualise | Chart from a stored result | not in section 4 | Vanna `visualize_data` |
| Save / version | Versioned saved query | have (`query.save`) | dbt `SavedQuery` |
| | Do not offer to save exploratory peeks | missing | WrenAI `is_exploratory` |
| | Export a saved query to a table | have (`run.to_table`) | dbt saved query `exports` |
| Schedule | Interval, offset, active hours, delay | have | Monte Carlo (`collection_lag`, dynamic schedule on table update) |
| | Trigger on table update rather than clock | missing | Monte Carlo `dynamic` |
| Monitor / alert | Warn and alert thresholds, recovery, missing data, mute | have, richer than any data tool read | — |
| | Learned band: training window, sensitivity, minimum points | partly ("minimum number of runs" only) | Elementary |
| | Seasonality, direction, ignore small changes | missing | Elementary |
| | Collect-only mode | have ("learning" state) | Monte Carlo `NOOP` |
| | Schema change kinds | partly | Elementary |
| | Result detail level, to keep rows in the database | have ("pointer, never raw rows") | GX `result_format`, Elementary `pii_tags` |
| | Group one alert into an open one | have | Monte Carlo `alert_grouping` |
| Lineage | Direct column lineage from saved queries | have | sqlglot `lineage` |
| | Indirect lineage (filter, join, group) | have in plan; **no library gives it** | OpenLineage facet `dataset[]` as the format |
| | Standard event format for export | missing (not required) | OpenLineage |
| Governance | Sensitive flag and mask | have | Cube `mask`, WrenAI column access control |
| | Exclude masked columns from value sampling | missing (not stated) | Genie |
| | Owner types, glossary term, deprecation with replacement | partly | DataHub |
| | Audit of tool calls with parameter sanitising | not in these sections | Vanna `AuditConfig` |
| Evaluation | Benchmark from verified examples | have | Genie benchmarks |
| | Rule for "same result" | missing | Genie (order ignored, four significant digits, extra columns fail) |
| | Assertions on which tools were called | missing | Vanna `ExpectedOutcome` |
| Feedback learning | Thumbs with request id | missing | Cortex Analyst feedback endpoint |
| | Person proposes, reviewer approves | have (`knowledge.propose` draft) | Genie "Request review" |
| | Agent saves its own successes automatically | deliberately not | Vanna |

---

## 5. To replicate

### 5.1 Tool calls

Our eleven tools stand. The source reading argues for four additions and three changes.

| Tool | Parameters | Returns | Why |
|---|---|---|---|
| `catalog.search` | `query`, `domain?`, `types?[]`, `limit=10` | Typed hits with `score`, `status`, "10 of N", and `exact_match: true` when a verified example matches closely | Adds the WrenAI 0.9 shortcut |
| `catalog.get` | `type`, `id` | Definition, dependants, `version`, `verified_by`, `verified_at` | Unchanged |
| `schema.describe` | `tables[]` (at most 3), `columns?[]` | Columns with meaning, unit, codes, flags; join paths with relationship and `key_verified_at`; `last_load_at` | Unchanged |
| `column.profile` | `table`, `column` | `null_count`, `distinct_count`, `top_values`, `min`, `max` | Field names as DataHub |
| **`column.values`** (new) | `table`, `column`, `search`, `limit=20` | Stored values matching the search, with counts; refused for sensitive columns | Genie entity matching, dbt `get_dimension_values`, Dataherald checker. Stops guessed literals |
| **`metric.query`** (new) | `metrics[]`, `group_by[{name, grain?}]`, `where[{dimension, op, values}]`, `order_by[]`, `limit`, `sql_only=false` | Same as `query.run`, plus the compiled SQL | dbt `query_metrics`, WrenAI `query_cube`. The platform writes the joins, so fan-out cannot happen |
| **`query.check`** (new) | `sql` | `ok`, the qualified SQL, tables and columns read, metrics matched, warnings, plan estimate. Runs steps 1–8, never executes | WrenAI `dry_plan`, dbt `get_metrics_compiled_sql`. Lets the model fix SQL without spending a run |
| `query.run` | `sql` or `saved_query_id` + `version`, `params?` | Run handle, `total_rows`, first 20 rows, `truncated`, column totals, `data_as_of`, `warnings[]`, `based_on{type, id, verified_by}` | Adds `truncated` and provenance |
| `run.read`, `run.compare`, `run.to_table` | as planned | as planned | Unchanged |
| `query.save` | `sql`, `name`, `question`, `based_on_run` | New version, golden-case result, reconciliation, diff; `exploratory: true` blocks the save | Adds the WrenAI exploratory rule |
| `knowledge.propose` | `kind` (now also `instruction`, `named_filter`), `body` | Draft id | Two more kinds |
| `check.plan` | `template`, `query_id` + `version`, `condition`, `schedule`, `notify` | Proposal | Unchanged |
| **`answer.feedback`** (new, called by the UI, not the model) | `run_id`, `positive`, `message?` | — | Cortex Analyst and Genie both have it |

### 5.2 Tables

**metric**: `id`, `name`, `description`, `synonyms[]`, `domain`, `type` (simple, ratio, derived, cumulative), `base_table`, `agg`, `expr`, `filters[]`, `time_column`, `default_grain`, `allowed_dimensions[]`, `numerator_id`, `denominator_id`, `inputs[{metric_id, offset_window, alias}]`, `non_additive{dimension, window_choice, window_groupings[]}`, `fill_nulls_with`, `visibility` (public, private), `owner`, `version`, `status`, `verified_by`, `verified_at`.

**column_dictionary**: `table`, `column`, `data_type`, `description`, `synonyms[]`, `unit`, `timezone`, `is_enum`, `enum_values[{value, meaning}]`, `sample_values[]`, `low_cardinality`, `is_primary_key`, `is_part_of_key`, `sensitive`, `mask{kind, value | sql}`, `hidden`, `status`, `written_by` (person, bot), `glossary_term_id`, `schema_hash`, `profiled_at`.

**join_path**: `id`, `left_table`, `right_table`, `column_pairs[{left, right}]`, `condition_sql`, `relationship` (one_to_one, many_to_one, one_to_many, many_to_many), `measured_left_unique`, `measured_right_unique`, `key_verified_at`, `source` (declared key, profiled, person), `status`.

**instruction** (new): `id`, `text`, `domain`, `trigger_questions[]`, `is_default`, `scope` (sql, answer, chart), `owner`, `status`.

**verified_example**: `id`, `question`, `paraphrases[]`, `sql`, `metrics_used[]`, `tables_used[]`, `expected_result_ref`, `domain`, `schema_hash`, `verified_by`, `verified_at`, `use_as_onboarding_question`, `tags[]`, `status` (fresh, stale).

**saved_query**: `id`, `name`, `description`, `version`, `sql`, `dialect`, `params[]`, `owner`, `created_at`; **saved_query_lineage**: `query_id`, `version`, `output_column`, `input_table`, `input_column`, `link` (DIRECT, INDIRECT), `subtype` (identity, transformation, aggregation, filter, join, group_by), `masking`.

**run**: `id`, `query_id?`, `query_version?`, `sql_hash`, `qualified_sql`, `tables_read[]`, `started_at`, `finished_at`, `status`, `total_rows`, `truncated`, `data_as_of`, `warnings[]`, `based_on{type, id}`, `result_ref`, `user`, `correction_attempts`, `feedback{positive, message}`.

**check** (the shared object in architecture 5.2, with these fields added for learned bands): `training_period`, `min_training_set_size` (default 7), `sensitivity` (default 3 standard deviations), `direction` (both, spike, drop), `seasonality` (none, day_of_week, hour_of_week), `ignore_small_changes{spike_percent, drop_percent}`, `detection_delay`, `time_bucket`, `severity`. **check_result**: `check_id`, `run_at`, `outcome` (passed, warn, failed, not_evaluated), `observed_value`, `expected_min`, `expected_max`, `training_avg`, `training_stddev`, `training_set_size`, `evidence_ref`.

### 5.3 Pipeline, in order

1. **Intent.** Classify as data question, definition question, off-topic, or incomplete. Off-topic and incomplete end with a clarifying question and up to three answerable suggestions.
2. **Retrieve.** `catalog.search` with the domain filter. If a verified example matches closely, start from its SQL and say so.
3. **Instructions.** Load default instructions and those whose trigger questions match.
4. **Schema.** `schema.describe` for at most three tables at a time, about seven in total, pruned columns.
5. **Values.** For each literal in a filter on a text column, `column.values` first.
6. **Prefer structure.** If a metric covers the question, call `metric.query`. Otherwise write SQL.
7. **Check without running** (`query.check`): parse; one statement; root is a query; no write, DDL, command, `INTO` or lock node; function allow-list; reads at least one table; `qualify` against the dictionary; allow-list and sensitive columns through `on_qualify`; join paths and fan-out; metric use; add limit; plan estimate.
8. **Correct.** At most three rounds, each given the error and the available names. Do not retry a timeout. Then stop and report.
9. **Run** in a read-only transaction on a read-only role with a server-side timeout.
10. **After the run.** Stale table, unusual volume, unknown code value, totals.
11. **Answer.** Numbers come only from the run. State `data_as_of`, the definition used, and whether a verified example was the basis.
12. **Learn.** Offer `query.save` and `knowledge.propose` only for non-exploratory queries; record feedback against the run.

### 5.4 Code we can reuse directly

| What | From | Licence | Use |
|---|---|---|---|
| Parser, `qualify`, `annotate_types`, `lineage`, `traverse_scope` | sqlglot | MIT | Validation steps 1–3, direct lineage |
| `read_only.py` (about 240 lines) and `sql_classify.py` | WrenAI `core/wren/src/wren/` | Apache-2.0 | Copy with attribution; adjust the function allow-list per dialect |
| `SafeSqlDriver` pattern, read-only transaction | Postgres MCP Pro | MIT | Second layer for Postgres sources; needs `pglast` |
| Metric and semantic model schema | dbt-semantic-interfaces | Apache-2.0 | Field names and enums for our `metric` table |
| Entity-type join table (11 allowed, 5 refused) | MetricFlow `semantic_model_join_evaluator.py` | Apache-2.0 | The fan-out rule, about 30 lines |
| z-score band SQL | Elementary `get_anomaly_scores_query.sql` | Apache-2.0 | Learned-band formula and defaults |
| Column lineage facet schema | OpenLineage | Apache-2.0 | Storage and export format for lineage |
| Tool descriptions for metric queries | dbt-mcp `prompts/semantic_layer/*.md` | Apache-2.0 | Wording for `metric.query` |
| Table text format with sample rows | LangChain `SQLDatabase.get_table_info` | MIT | Reference only; ours is richer |
| Memory tool shape | Vanna | MIT | Reference only |

Do not copy: WrenAI v1 `wren-ai-service` (AGPL-3.0). Check with legal before embedding Soda Core 4 (Elastic License 2.0); Great Expectations and Elementary cover the same ground under Apache-2.0.

---

## 6. What could not be obtained or verified

- **Not read at all**: DB-GPT, Chat2DB, PandasAI, MindsDB, OpenMetadata. Dataherald and Postgres MCP Pro were chosen for target 5.
- **WrenAI Rust planner**: how relationship joins are expanded and whether fan-out is corrected was taken from the repository's own documentation, not from the Rust code.
- **dbt MCP**: `execute_sql`, `text_to_sql`, `search` and `get_related_models` are proxied to dbt Platform, so their full schemas are not in the repository. The single arguments `sql` and `text` come from an integration test. Parameters of the codegen, LSP and two `_dev` tools were not read. `GroupByParam` fields come from a parameter description string; the class lives in the `dbtsl` package, which was not downloaded.
- **Dataherald fine-tuning**: only the `Finetuning` object was read, not the training-file builder.
- **Cube AI API**: hosted, not in the open repository. The `/v1/load` query body was not read.
- **LlamaIndex licence** was not opened; MIT is from memory.
- **Great Expectations**: the list of 66 expectation types was counted, not enumerated.
- **Soda Core**: scan result JSON as sent to Soda Cloud was not read; only the Python result classes.
- **Elementary**: the seasonality options and the anomaly rule for `fail_on_zero` were seen as parameters, not traced.
- **Commercial**: ThoughtSpot coaching, DataGrip AI context, Hex scheduling and app publishing, Julius and ChatGPT data analysis are unverified. Monte Carlo's training-period length and Datadog's baseline method are not stated on the pages read. Genie's request rate limit was not on the pages read. The Genie API page was read to character 100,000 of 142,347.
- **Versions**: sqlglot and dbt-mcp use dynamic versions; only commits are recorded. MetricFlow's licence is as the LICENSE file reads at this commit.
- **Nothing was executed.** Every statement about behaviour is from reading code, not from running it.
