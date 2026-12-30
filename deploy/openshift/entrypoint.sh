#!/bin/sh
# UNTESTED POC. The only MCP transport that exists in lite/lite/mcp_server.py is STDIO.
# There is no HTTP server in the code, and none is invented here.
set -eu
umask 0007
mkdir -p "${LITE_HOME:-/work/lite-home}" "${HOME:-/work/home}" 2>/dev/null || true
chmod 0700 "${LITE_HOME:-/work/lite-home}" 2>/dev/null || true   # Lite creates it 0700 itself; harmless
# arbitrary UID has no passwd entry; some tools want one (GUESS: only needed if a tool calls getpwuid)
if ! whoami >/dev/null 2>&1 && [ -w /etc/passwd ]; then
  echo "lite:x:$(id -u):0:lite:${HOME}:/sbin/nologin" >> /etc/passwd
fi

case "${1:-serve}" in
  serve)
    # Foreground idle process so the pod stays Running; agent attaches with:
    #   oc rsh deploy/lite-mcp python -m lite.mcp_server        (stdio over exec)
    echo "lite-mcp ready (stdio only). Attach: oc exec -i deploy/lite-mcp -- python -m lite.mcp_server" >&2
    exec sleep infinity ;;
  mcp)     exec python -m lite.mcp_server ;;
  difftest) shift; exec python -m lite difftest "$@" ;;
  *)       exec "$@" ;;
esac
