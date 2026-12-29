# 86 - Deploy pack (dockerfile_read, helm_read, hcl_read, ci_read, deploy_graph)

Repo-safe: no secret-shaped literals; test fixtures are generated at run time (random fake values per run). No answer keys or truth/build directories were read.

## What was built (new modules in `lite/lite/`, one registry line each in `tools.py`, `test_registry.py`, `run_all.py`; `common.py` PATH_PARAMS gained `artifacts`)
| module | lines | role |
|---|---|---|
| `deploy_common.py` | 114 | YAML with line maps (multi-doc, alias/node budget), evidence wrapper, masked-value helper |
| `deploy_docker.py` | 192 | `dockerfile_read` |
| `deploy_gotpl.py` | 428 | Go-template subset interpreter (if/else if/else, with, range, define/include/template/block/tpl, variables, ~100 functions); unsupported/non-deterministic functions become markers + partial reasons; line map output line -> template line |
| `deploy_helm.py` | 182 | `helm_read` (dir or .tgz read in memory, values overlays/set, rendering, objects with template line) |
| `deploy_hcl.py` | 227 | `hcl_read` (own tokenizer: blocks, nested blocks, heredocs, references, tfvars, .tf.json) |
| `deploy_k8s.py` | 160 | normalised Kubernetes/OpenShift + compose readers |
| `deploy_ci.py` | 226 | `ci_read` (GitHub Actions, Tekton, GitLab CI, Jenkinsfile best effort, Ansible playbook/role/inventory/j2, compose, k8s multi-doc) |
| `deploy_model.py` + `deploy_graph.py` | 163 + 332 | fact model and `deploy_graph` (graph + 27 conflict types) |
| `deploy_tools.py` | 8 | registry fragment |
| `tests/test_deploy_pack.py` | 401 | 59 checks |

True count: 2,032 source lines (target was ~1,100; the Go-template interpreter, the HCL parser and the conflict engine are each larger than estimated) + 401 test lines.

## Behaviour
- Every tool returns the standard evidence record: `partial` + `partial_reasons`, `untrusted_content`, masking label, `raw_output`, budgeted paging (`next_cursor` / `page`). Values go through the shared masker (`mask_value`/`mask_text`, plus the emit-boundary scrub); names (env, keys, objects, ports) are not masked by the pack. Secret objects print fingerprints only.
- Helm: nothing is executed (no helm binary, no lookups). `randAlphaNum`, `genCA`, `lookup`, subcharts, `.Files` etc. are reported as unsupported => partial with the function names.
- `deploy_graph(path, artifacts=, show=, min_severity=)`: logical services (by image name / Dockerfile name) with images, ports by role (container, Dockerfile EXPOSE, compose published:target, Service, Route, artifact listen), env defined vs read, config/secret keys referenced, mounts, probes, replicas, resources. Conflict types: port_mismatch, service_target_port_mismatch, route_port_mismatch, route_target_missing, ingress_backend_missing/ingress_port_mismatch, service_selector_no_match, secret_key_mismatch, configmap_key_mismatch, missing_object, namespace_mismatch, image_tag_mismatch (incl. version in a COPY'd artifact name), image_registry_mismatch, env_value_mismatch, env_name_mismatch, env_read_not_defined, env_defined_not_read, config_path_mount_mismatch, mounted_file_not_in_configmap, probe_port_mismatch, probe_path_unknown, healthcheck_probe_mismatch, user_mismatch, replica_mismatch, toolchain_version_mismatch, compose_depends_missing, infra_port_unmatched. Each conflict has `sides[]` = file + line + what + value.

## Tests
`python tests/test_deploy_pack.py`: 59/59 PASS (Dockerfile, Go-template, Helm dir + tgz + unsafe member, HCL, every CI format, compose, k8s multi-doc, 22 seeded conflict types, filters, paging, allowed-roots, malformed input).
`run_all.py --fast`: deploy_pack 59/0; registry 25/0 (expects the 5 new tools). Unrelated failures at the time of the run, not in files touched here: fix4 (`strings_scan` paging 3000 items), fix5 (`archive_list` paging 3000 items), s4_trackb (`AssertionError: 8196`, a budget/paging assertion); they look like paging-budget changes from the parallel builders and should be checked by whoever owns them.

## Run on /home/user/eval/modern/delivered/app8 (read-only, no key used)
- `dockerfile_read` docker/: 7 Dockerfiles, 47 instructions. `helm_read`: chart bank-estate 0.5.0, 26 values, 2 templates -> 10 objects (5 Deployments + 5 Routes), no unsupported functions. `hcl_read`: 4 resources, 1 variable, 1 terraform block. `ci_read`: 12 files, 30 items (6 Deployments, CronJob, 5 Services, 2 Routes, 2 ConfigMaps, 2 Secrets, 7 compose services, Tekton pipeline, GH workflow, Ansible playbook + inventory); Helm templates are skipped with a pointer to `helm_read`.
- `deploy_graph`: 8 logical services, **19 conflicts** (14 high, 5 medium): 4 port_mismatch (cards, ledger, portal, router: Dockerfile vs k8s vs Helm vs compose vs Ansible var), 1 service_target_port_mismatch (payment-router 8095 vs containerPort 8085), 1 route_port_mismatch (ledger Route 8081 vs Service targetPort 8080), 5 route_target_missing (Helm Routes point at Services the chart does not define), 1 secret_key_mismatch (Deployment reads KAFKA_PASSWORD, Secret holds KAFKA_PASS), 1 config_path_mount_mismatch (ROUTER_CONFIG /etc/routers vs mount /etc/router), 1 image_tag_mismatch (ledger 1.4.1 Helm / 1.4.2 k8s + jar), 2 env_value_mismatch, 1 env_name_mismatch (KYC_DATABASE_URL vs KYC_DB_URL), 2 toolchain_version_mismatch (node 18 vs 22, dotnet sdk 6 vs 8). Sanity: every conflict was checked to cite file:line on both sides that exist in the files; they are leads, not proof (e.g. the 5 Helm route_target_missing are a real name mismatch between chart and plain manifests, but the Services may exist in another release).

## Known limits
- Go-template subset is not byte-identical to helm; whitespace of rarely used functions may differ. Subcharts and `.Files` are not rendered.
- Jenkinsfile is regex-based (declarative best effort); scripted pipelines give no stages.
- Logical grouping is by image name / Dockerfile stem; services with unrelated image names are not linked (reported as separate nodes).
- At the time of the last run, the masker still turned names such as an env var called `...PASSWORD` into `****` inside conflict messages (in-text `name value` rule at the emit boundary); it should clear once the values-only masking change lands (the pack never masks names itself).
