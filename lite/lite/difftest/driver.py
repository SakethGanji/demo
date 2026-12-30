"""Runs INSIDE the sandbox (python3 -I driver.py < spec.json > results.json): executes one side (original or rewrite) over a list of cases, stdlib only.
spec = {"side": "original"|"rewrite", "adapter": "http"|"cli"|"bytes", "app": {...}, "cases": [...], "case_timeout": s}
Result = {"results": [{"id", "out": {...}|null, "error": str|null, "elapsed": s}], "info": {...}}.
Original: http/bytes start app.orig.argv (cwd app.orig.cwd) and talk to 127.0.0.1:app.orig.port; cli runs argv per case. Rewrite: python module at app.rewrite.module."""
import http.client, importlib.util, json, os, signal, socket, subprocess, sys, time, traceback


def text(b):
    return b.decode("utf-8", "replace")


def start_server(app):
    o = app["orig"]
    env = {**os.environ, **o.get("env", {})}
    p = subprocess.Popen(o["argv"], cwd=os.path.join(app["root"], o.get("cwd", ".")), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, restore_signals=False)
    dl = time.time() + o.get("ready_s", 30)
    while time.time() < dl:
        if p.poll() is not None:
            raise RuntimeError(f"server exited early rc={p.returncode}")
        try:
            socket.create_connection(("127.0.0.1", o["port"]), 0.3).close()
            return p
        except OSError:
            time.sleep(0.1)
    p.kill()
    raise RuntimeError("server not ready")


def stop(p):
    if p and p.poll() is None:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(p.pid, sig)
            except ProcessLookupError:
                break
            try:
                p.wait(3)
                break
            except subprocess.TimeoutExpired:
                pass


def orig_http(app, c, to):
    cn = http.client.HTTPConnection("127.0.0.1", app["orig"]["port"], timeout=to)
    try:
        cn.request(c["method"], c["target"], body=(c.get("body") or None) and c["body"].encode(), headers=c.get("headers") or {})
        r = cn.getresponse()
        return {"status": r.status, "body": text(r.read()), "headers": {k.lower(): v for k, v in r.getheaders() if k.lower() not in ("date", "server")}}
    finally:
        cn.close()


def orig_cli(app, c, to):
    r = subprocess.run(c["argv"], cwd=os.path.join(app["root"], c.get("cwd", ".")), input=(c.get("stdin") or "").encode(), capture_output=True, timeout=to, env=os.environ, restore_signals=False)
    return {"exit": r.returncode, "stdout": text(r.stdout), "stderr": text(r.stderr)}


def orig_bytes(app, c, to):
    s = socket.create_connection(("127.0.0.1", app["orig"]["port"]), to)
    s.settimeout(c.get("idle_s", 0.5))
    got = b""
    try:
        s.sendall(bytes.fromhex(c["send_hex"]))
        while True:
            try:
                d = s.recv(65536)
            except socket.timeout:
                break
            except ConnectionResetError:
                break
            if not d:
                break
            got += d
    finally:
        s.close()
    return {"resp_hex": got.hex()}


def run_jsonl(argv, cwd, reqs, to, per_case, env=None):
    """jsonl_cmd: feed `reqs` (JSON values) as one line each to `argv`, read one line back per request. Batch mode: one process, per-line timeout `to`;
    per_case: one process per request. -> list of (raw_line|None, error|None). Crash/timeout/short output become per-case errors, never silently dropped."""
    import queue, threading
    def one_proc(rs):
        p = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True, restore_signals=False, env=env)
        q, errbuf = queue.Queue(), []
        threading.Thread(target=lambda: ([q.put(l) for l in iter(p.stdout.readline, b"")], q.put(None)), daemon=True).start()
        threading.Thread(target=lambda: errbuf.append(p.stderr.read()[-300:]), daemon=True).start()
        def feed():
            try:
                for r in rs:
                    p.stdin.write((json.dumps(r) + "\n").encode()); p.stdin.flush()
                p.stdin.close()
            except (BrokenPipeError, OSError):
                pass
        threading.Thread(target=feed, daemon=True).start()
        out, dead = [], None
        for _ in rs:
            if dead:
                out.append((None, dead)); continue
            try:
                l = q.get(timeout=to)
            except queue.Empty:
                dead = "timeout"; out.append((None, dead)); continue
            if l is None:
                try: rc = p.wait(2)
                except subprocess.TimeoutExpired: rc = "?"
                dead = f"crash: exited rc={rc} before answering all requests; stderr={text(b''.join(errbuf))[-200:]!r}"; out.append((None, dead)); continue
            out.append((text(l).rstrip("\n"), None))
        if dead is None:      # extra output lines would be a protocol violation: report on the last case
            try:
                extra = q.get(timeout=0.2)
                if extra:
                    out[-1] = (out[-1][0], "protocol: more output lines than requests")
            except queue.Empty:
                pass
        stop(p)
        return out
    if per_case:
        return [one_proc([r])[0] for r in reqs]
    return one_proc(reqs) if reqs else []


def load(path):
    spec = importlib.util.spec_from_file_location("rewrite_under_test", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def hdr_pairs(items):
    h = {}
    for it in items:
        if ":" in it:
            k, v = it.split(":", 1)
            h[k.strip()] = v.strip()
    return h


def rewrite_call(app, m, adapter, c):
    rw = app["rewrite"]
    call = rw["call"]
    cwd = os.path.join(rw.get("cwd", app["root"]), c.get("cwd", "."))
    if call == "request":
        st, body = m.request(c["method"], c["target"], c.get("body"), c.get("headers") or None)
        return {"status": st, "body": body}
    if call == "php_request":          # original is `php x.phar METHOD TARGET [Header: v]` printing "STATUS BODY"
        a = c["argv"][rw["strip"]:]
        st, body = m.request(a[0], a[1], None, hdr_pairs(a[2:]))
        return {"exit": 0, "stdout": f"{st} {body}\n"}
    if call == "run":
        code, out = m.run(list(c["argv"][rw["strip"]:]), c.get("stdin") or "", cwd)
        return {"exit": code, "stdout": out}
    if call == "run_hex":
        code, out = m.run(list(rw.get("argv", [])), c["send_hex"], cwd)
        return {"resp_hex": out.strip()}
    if call == "stream_conf":          # reset(), load <cwd>/<conf> with whichever loader the module has, override the port, then handle_stream
        m.reset()
        txt = open(os.path.join(cwd, rw.get("conf", "fxd.conf"))).read()
        for loader, args in (("load_config", (txt, True)), ("load_conf", (txt,)), ("load_config", (txt,))):
            if hasattr(m, loader):
                try:
                    getattr(m, loader)(*args)
                    break
                except TypeError:
                    continue
        cfgd = getattr(m, "CFG", None)
        if cfgd is not None and rw.get("port"):
            for k in ("listen_port", "port"):
                if k in cfgd:
                    cfgd[k] = rw["port"]
        return {"resp_hex": m.handle_stream(bytes.fromhex(c["send_hex"])).hex()}
    if call == "handle_stream":
        return {"resp_hex": m.handle_stream(bytes.fromhex(c["send_hex"])).hex()}
    raise ValueError("unknown rewrite call " + call)


def main_jsonl(spec):
    app, side, to = spec["app"], spec["side"], spec.get("case_timeout", 20)
    cfg = app["orig"] if side == "original" else app["rewrite"]
    argv = cfg["argv"]
    cwd = os.path.join(app["root"], cfg.get("cwd", "."))
    t0 = time.time()
    res = run_jsonl(argv, cwd, [c["request"] for c in spec["cases"]], to, bool(cfg.get("per_case")), {**os.environ, **cfg.get("env", {})})
    el = round((time.time() - t0) / max(1, len(res)), 4)
    results = [{"id": c["id"], "out": ({"resp": raw} if raw is not None else None), "error": err, "elapsed": el} for c, (raw, err) in zip(spec["cases"], res)]
    print(json.dumps({"results": results, "info": {"jsonl_total_s": round(time.time() - t0, 3)}}))


class Alarm(Exception):
    pass


def main():
    spec = json.load(sys.stdin)
    if spec["adapter"] == "jsonl_cmd":
        return main_jsonl(spec)
    side, ad, app, to = spec["side"], spec["adapter"], spec["app"], spec.get("case_timeout", 20)
    results, info, proc, mod = [], {}, None, None
    try:
        if side == "original":
            if ad in ("http", "bytes"):
                proc = start_server(app)
        else:
            mod = load(app["rewrite"]["module"])
            if hasattr(mod, "reset") and ad != "cli":
                mod.reset()
    except Exception as e:
        info["setup_error"] = f"{type(e).__name__}: {e}"
        spec["cases"] = [] if side == "original" else spec["cases"]
        if side == "original":
            print(json.dumps({"results": [{"id": c["id"], "out": None, "error": "setup: " + info["setup_error"], "elapsed": 0} for c in spec["cases"]] or [], "info": info, "setup_failed": True}))
            return
    signal.signal(signal.SIGALRM, lambda *a: (_ for _ in ()).throw(Alarm("case timeout")))
    for c in spec["cases"]:
        t0, out, err = time.time(), None, None
        signal.alarm(int(to) + 1)
        try:
            if side == "original":
                out = {"http": orig_http, "cli": orig_cli, "bytes": orig_bytes}[ad](app, c, to)
            else:
                out = rewrite_call(app, mod, ad, c)
        except subprocess.TimeoutExpired:
            err = "timeout"
        except Alarm:
            err = "timeout"
        except Exception as e:
            tb = traceback.extract_tb(e.__traceback__)[-1]
            err = f"{type(e).__name__}: {str(e)[:200]} @{os.path.basename(tb.filename)}:{tb.lineno}"
        finally:
            signal.alarm(0)
        results.append({"id": c["id"], "out": out, "error": err, "elapsed": round(time.time() - t0, 3)})
    stop(proc)
    print(json.dumps({"results": results, "info": info}))


main()
