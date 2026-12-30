# 96 - P5 OpenShift packaging proof of concept

Status: **UNTESTED**. No docker, podman or oc here; nothing built or applied.

Delivered in `deploy/openshift/`: Containerfile (multi-stage, arbitrary UID, download layers with `TODO_FILL_ME` checksums, optional Ghidra), entrypoint.sh, manifests.yaml (ServiceAccount, ConfigMap strict masking and allowed roots, PVC, Deployment, Service, deny-all NetworkPolicy plus one placeholder model-endpoint allow), job-verify.yaml, validate.py, README.

Measured: `python3 validate.py` parsed 8 YAML documents and passed 7 Containerfile text checks. That is all.

Findings:
- MCP transport is stdio only (`lite/lite/mcp_server.py`). Plan's "streamable HTTP" does not exist; POC uses `oc exec -i` attach or a sidecar. Service is a placeholder.
- JDK mismatch: plan says JDK 21, RUNBOOK says Ghidra 12.2 needs JDK 25.
- difftest sandbox (`unshare` user/net/mount/pid namespaces) is expected to be blocked by restricted-v2; options in README (replay-only, custom SCC in a dedicated namespace, VM runner). Expectation unconfirmed.
- Package names, base image tags, sizes and resource limits are guesses. No secrets or real hostnames included.

Open questions are listed in `deploy/openshift/README.md`.
