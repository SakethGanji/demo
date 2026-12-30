#!/usr/bin/env bash
# End-to-end demo of the git-primary conversion workflow in TEMP repos with a LOCAL bare remote and the fake worker. No network, no GitHub.
set -eu
LITE=$(cd "$(dirname "$0")/.." && pwd); PY=${LITE_PYG_PYTHON:-/home/user/tools/pyg-venv/bin/python}
export LITE_HOME=$(mktemp -d) PYTHONPATH=$LITE CONV_NO_NETWORK=1 GIT_TERMINAL_PROMPT=0
W=$(mktemp -d); trap 'rm -rf "$W" "$LITE_HOME"' EXIT
lite() { (cd "$LITE" && "$PY" -m lite "$@" --brief true); }
echo "## 0. a tiny generated legacy app (4 modules: util <- calc, io <- main)"
mkdir -p "$W/src/pkg"; cd "$W/src"
printf 'def rnd(x):\n    return round(x, 2)\n' > pkg/util.py
printf 'from pkg.util import rnd\ndef interest(p, r):\n    return rnd(p * r)\n' > pkg/calc.py
printf 'from pkg.util import rnd\ndef load(path):\n    return open(path).read()\n' > pkg/io.py
printf 'from pkg.calc import interest\nfrom pkg.io import load\nif __name__ == "__main__":\n    print(interest(100, 0.05))\n' > pkg/main.py
echo "## 1. init: plan the units, commit conversion/plan.json + one state.json per unit, push to a bare remote"
git init -q --bare -b main "$W/remote.git"
(cd "$LITE" && "$PY" - <<PYEOF
from lite.convrepo import init
print(init("$W/ctl", src="$W/src", max_unit_lines=3, remote="$W/remote.git"))
PYEOF
)
cd "$W/ctl" && git log --oneline | cat && ls conversion/units
echo "## 2. what is next (leaves first, deps merged into main)"
lite conv_next --repo "$W/ctl" | head -c 400; echo
echo "## 3. driver: 2 parallel workers (fake worker), fake human reviewer, local merge. Worker cmd is just a template."
WORKER="$PY $LITE/tests/fake_worker.py {unit} {brief} {repo}"; REVIEW="$PY $LITE/tests/fake_reviewer.py {unit} {repo}"
FAKE_MODE=ok FAKE_REVIEWER="Pat Reviewer" lite conv_driver --remote "$W/remote.git" --worker "$WORKER" --review_cmd "$REVIEW" --workdir "$W/work" --owner demo-driver --parallel 2 --merge local --timeout 120 2>&1 | "$PY" -c "
import sys, json
t = sys.stdin.read(); print(t[:t.index('{')].rstrip()); d = json.loads(t[t.index('{'):]); print(d['summary']); print(d['data']['table'])"
echo "## 4. git log is the audit trail"
cd "$W/ctl" && git pull -q origin main && git log --no-merges --format='%an | %s' -- conversion/units | head -12
echo "## 5. PR packet (dry run) for the first unit"
U=$(ls conversion/units | sed -n 1p); git fetch -q origin
lite conv_pr --repo "$W/ctl" --unit "$U" --ref origin/main --out "$W/pr.md" | head -c 300; echo; head -22 "$W/pr.md"
echo "## 6. gate at main (merge stage) and rebuild the ledger from git"
(cd "$LITE" && "$PY" -m lite.convgate --repo "$W/ctl" --unit "$U" --ref origin/main --stage merge | tail -4)
lite conv_rebuild --repo "$W/ctl" --ledger "$W/ledger.db" | head -c 300; echo
echo "## 7. hand edit is detected"
sed -i 's/"state": "reviewed"/"state": "discovered"/' "conversion/units/$U/state.json"
lite conv_rebuild --repo "$W/ctl" --ledger "$W/ledger2.db" | "$PY" -c "import sys,json; d=json.load(sys.stdin); print(d['summary']); print(d['data']['problems'][:2])"
