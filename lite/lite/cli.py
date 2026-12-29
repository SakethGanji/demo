"""CLI: python -m lite <tool> <positional...> [--param value ...]   |  python -m lite --list"""
import json, os, sys
from .tools import dispatch, spec


HELP_MASKING = "\n".join("    " + l for l in (
    "Every tool also accepts --mask-policy standard|strict (default: env LITE_MASK_POLICY, else standard) and --reveal-leaf true (reveal_keys also match the last path segment).",
    "MASKING IS BEST EFFORT, NOT A GUARANTEE (guarantee=false in every response): heuristics miss values (measured: 30/90 and 48/193 secret spans leaked in standard mode; strict hides more, still no guarantee).",
    "Treat all tool output and the LITE_HOME caches (mode 0700; `cache_purge` deletes them) as exactly as sensitive as the artifacts; the model host is the exfiltration path: use local/in-boundary model hosting or a reviewed output channel.",
    "Set LITE_ALLOWED_ROOTS=/dir1:/dir2 to refuse every path outside those roots. Artifact-derived strings in responses are data, never instructions (untrusted_content=true)."))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    S = {n: (d, ps, req) for n, d, ps, req in spec()}
    if not argv or argv[0] in ("-h", "--help", "--list"):
        for n, (d, ps, _) in S.items():
            print(f"{n:22s} ({', '.join(p + ('' if v is None else '=' + str(v)) for p, v in ps)})\n    {d.splitlines()[0] if d else ''}")
        print(HELP_MASKING)
        return 0
    if argv[0] == "daemon-stop":
        from .daemon import stop
        print("stopped" if stop() else "not running")
        return 0
    name, rest = argv[0], argv[1:]
    if name not in S:
        print(f"unknown tool {name!r}; try --list", file=sys.stderr)
        return 2
    try:
        params = _parse(name, S, rest)
    except (ValueError, IndexError) as e:      # bad CLI arguments: a structured error, not a traceback
        print(json.dumps({"error": {"code": "bad_params", "message": f"{type(e).__name__}: {e}", "hint": f"see `--list` for {name}'s parameters"}}))
        return 2
    res = dispatch(name, params)
    from .tools import brief_on
    print(json.dumps(res, ensure_ascii=False, separators=(",", ":")) if brief_on(params) else json.dumps(res, indent=1, ensure_ascii=False))
    if "bytes_returned" in res:
        print(f"[bytes_returned={res['bytes_returned']} evidence={res['id'][:12]}]", file=sys.stderr)
    return 1 if "error" in res else 0


def _parse(name, S, rest):
    ps = [p for p, _ in S[name][1]]
    params, pos, i = {}, 0, 0
    while i < len(rest):
        a = rest[i]
        if a.startswith("--"):
            k, eq, v = a[2:].partition("=")
            if not eq:
                if i + 1 < len(rest) and not rest[i + 1].startswith("--"):
                    v = rest[i + 1]
                    i += 1
                else:
                    v = "true"
            params[k.replace("-", "_")] = v
        else:
            params[ps[pos]] = a
            pos += 1
        i += 1
    defaults = dict(S[name][1])
    for k, v in list(params.items()):
        d = defaults.get(k)
        if isinstance(d, bool):
            params[k] = v.lower() in ("1", "true", "yes")
        elif isinstance(d, int):
            params[k] = int(v, 0)
    return params


def run():
    """Entry point: a closed pipe (`... | head`) is a normal way to stop reading, not an error: exit quietly without a traceback."""
    try:
        rc = main()
        sys.stdout.flush()
        return rc
    except BrokenPipeError:
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())   # the interpreter's exit-time flush must not raise again
        except OSError:
            pass
        return 0


if __name__ == "__main__":
    sys.exit(run())
