# Lite toolkit on OpenShift: proof of concept

**STATUS: UNTESTED.** No docker/podman/oc was available. Nothing here was built, applied or run. Only `validate.py` ran (YAML parse and text checks). Treat every value marked GUESS or PLACEHOLDER as unverified.

## Files
| File | What |
|---|---|
| `Containerfile` | Multi-stage: Python venv (`lite/requirements.txt`), tool downloads (Vineflower, CFR, ilspycmd, optional Ghidra; ARG-driven, checksums `TODO_FILL_ME`, build fails if a URL is given without a checksum), runtime with JDK 21 + Node 22. Arbitrary-UID friendly (`USER 1001`, group-0 writable `/work`). |
| `entrypoint.sh` | Modes: `serve` (idle), `mcp`, `difftest`, passthrough. |
| `manifests.yaml` | ServiceAccount, ConfigMap, PVC, Deployment, Service, NetworkPolicies. |
| `job-verify.yaml` | Verification sandbox Job (difftest). |
| `validate.py` | `python3 validate.py` (needs PyYAML). |

## MCP transport (what exists)
`lite/lite/mcp_server.py` supports **stdio only** (`python -m lite.mcp_server`). No HTTP transport exists and none was invented. Pattern: the pod idles; the agent attaches with `oc exec -i deploy/lite-mcp -- python -m lite.mcp_server` (or `oc rsh`), or the agent runs as a second container/sidecar in the same pod and spawns the server over stdio. An MCP gateway/proxy (stdio-to-HTTP) is the alternative; the Service is a placeholder for it and nothing listens today.

## Design notes
- Config: `LITE_ALLOWED_ROOTS` pinned to `/work/{src,out,ledger,traces}`; `LITE_MASK_POLICY=strict` (masking is best effort, not a guarantee). `LITE_HOME` on the PVC (`/work/lite-home`); treat it as sensitive as the artifacts.
- Tool paths via `LITE_VINEFLOWER`, `LITE_CFR`, `LITE_JAVA`, `LITE_NODE`, `LITE_TOOLS`, `LITE_GHIDRA_DIR` (names from lite/README.md).
- JDK conflict: product plan says JDK 21, but docs/RUNBOOK.md says Ghidra 12.2 requires **JDK 25** (`LITE_GHIDRA_JAVA` exists for a separate one). The Ghidra layer therefore needs a second JDK; not done here.
- NetworkPolicy: default deny both ways (this blocks DNS too); one allow rule for a placeholder model endpoint (TEST-NET address). Lite itself needs no egress.
- No service account token, no secrets in the toolkit pod. Model token (if the agent runs here) would be a mounted Secret: not included.

## SCC notes
- Deployment: should run under `restricted-v2` (random UID, GID 0, caps dropped). Not verified.
- difftest uses `unshare -r -n -m -p --fork --mount-proc`, i.e. user, net, mount and pid namespaces. restricted-v2 and the default seccomp profile are expected to block this (unconfirmed). Options for the verification sandbox:
  - **A. Replay-only mode** (default here): record the oracle elsewhere (workstation / VM), run only `--op replay` in the cluster. Replay executes the rewrite, so even this needs some isolation decision: open question.
  - **B. Dedicated namespace + custom SCC** requested from the platform team (cluster-admin decision); bind it only to the `lite-difftest` ServiceAccount. Exact required settings unknown until tested.
  - **C. VM-based runner** (OpenShift Virtualization VM or Kata runtime class) for the recorder; product plan also lists "original as its own pod with deny-all egress" as the standard-features fallback, not built here.

## Open questions for the platform team
1. Are user namespaces / `unshare` allowed anywhere, and under what SCC process? Is Kata/OpenShift Virtualization available?
2. Approved base images and internal mirror for UBI9, JDK, Node, dnf, pip; how are the Vineflower/CFR/ilspycmd/Ghidra artifacts imported and checksum-verified (upstream checksum comparison for Ghidra is still open per RUNBOOK)?
3. Storage class, RWO vs RWX, PVC size, backup/purge policy (`cache_purge` at engagement end).
4. In-boundary model endpoint address/port/auth, and how the agent pod reaches it (egress policy is IP-based here; may need egress firewall/EgressIP).
5. MCP gateway: is a stdio-to-HTTP gateway acceptable, or must agents use `oc exec`? (Latter needs RBAC `pods/exec`.)
6. dotnet runtime for `ilspycmd`: packaging and licence review.
7. Image scanning, SBOM, log shipping requirements.
8. Does the cluster enforce `readOnlyRootFilesystem` and are the `/tmp` and `/work` mounts enough (Python/Java/Node write locations unverified)?

## Not done
Image build, `oc apply`, any smoke test, Ghidra layer verification, HTTP transport, Secret for model token, Route/Ingress (intentionally none).
