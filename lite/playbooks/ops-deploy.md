# Ops and deploy artifacts (Docker, Helm, k8s, Terraform, CI, cron, shell, SQL jobs)

Convert deployment last, after the code units have a runtime contract (ports, env, config paths, probes) you can state with evidence.
Tools: `deploy_graph` (images, ports listen/container/service/route, env defined vs read, config/secret keys, mounts, probes, replicas), `dockerfile_read`, `helm_read`, `hcl_read`, `ci_read`, `sched_jobs` (cron, systemd timers, Quartz, Windows tasks), `script_outline`, `script_secrets`, `config_read`, `sql_outline`.
```
lite deploy_graph deploy/ --brief true
lite dockerfile_read deploy/Dockerfile
lite sched_jobs ops/crontab
lite script_outline ops/run_batch.sh        # secrets_found: N, exit-code handling, network and file writes
lite script_secrets ops/                    # masked values + fingerprints; NEVER paste raw values
```
## Traps
- **Silent error handling in scripts**: `cmd | tee log` masks `cmd`'s exit code without `set -o pipefail`; missing `set -e`; `|| true`; cron mails stdout only; `$?` read after another command. `script_outline` lists exit handling: cite it, do not assume.
- **Port mismatches**: container port vs service port vs route/ingress vs the port the app really listens on (from code/config, `deploy_graph` flags disagreements). Env defined but never read, read but never defined.
- **Config vs code vs image**: `ENV` in Dockerfile < compose/helm values < secrets; entrypoint shell scripts rewrite config at start (templating with `envsubst`/sed): read them.
- **Time**: cron uses the host TZ; k8s CronJob uses controller TZ unless `timeZone` is set; Quartz has seconds; `@daily` forms differ by scheduler. Overlap policy (`concurrencyPolicy`) is behaviour.
- **Helm/Terraform**: values + templates must be rendered to compare; `hcl_read` / `helm_read` list what is unresolved (`unknown`). Unresolved templating is an unknown, not a guess.
- **Secrets**: never copy; map each to a name + source (secret manager, mounted file) and keep fingerprints in the evidence. Rotate nothing.
- **OpenShift**: arbitrary non-root UID, read-only root FS, no privileged ports, SCC restrictions on user namespaces (difftest's unshare sandbox may not run there: see docs/PRODUCT-PLAN.md 2.6; UNTESTED here).
## Verify
Static: re-run `deploy_graph` on the converted manifests and diff the facts (ports, env names, mounts, probes). Dynamic checks need a cluster; claim "designed, untested" until run on one. Scripts: cli adapter in the sandbox with a stubbed PATH.
