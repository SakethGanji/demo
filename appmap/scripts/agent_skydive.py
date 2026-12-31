#!/usr/bin/env python3
"""Run Freefall's AI loop, unchanged, with an outside agent answering as the model.

Freefall can use any OpenAI-style server on this machine. This script is that
server: each model request becomes a folder, and whoever reads it (an agent, or
a person) writes the reply. No API key, and no model code of ours.

    xvfb-run -a -s "-screen 0 1024x768x24" dbus-run-session -- \\
        python scripts/agent_skydive.py run --work DIR --goal "..." -- app args...
    python scripts/agent_skydive.py next --work DIR    # wait for a request, print its folder
    python scripts/agent_skydive.py reply FOLDER       # the reply is read from stdin

With --pointer the run gets its own virtual screen and only dbus-run-session is
needed. Freefall's brain must be installed (pip install vendor/freefall) and its client
built (scripts/build_freefall.py). Linux only for now.
"""
from __future__ import annotations

import argparse
import base64
import itertools
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from appmap.drivers.freefall import BUILD_DIR, FreefallDriver, default_binary  # noqa: E402
from appmap.session import isolated_env  # noqa: E402

REPLY_WAIT = 290   # seconds; Freefall gives a model on this machine 300
MODEL = "openai-compatible:agent"
POINTER_CLIENT = BUILD_DIR.parent / "freefall-pointer" / "clients" / "target" / "release" / "freefall-linux"


def virtual_screen() -> subprocess.Popen:
    """Our own throwaway X server, so pointer mode cannot move a real mouse."""
    read, write = os.pipe()
    server = subprocess.Popen(["Xvfb", "-displayfd", str(write), "-screen", "0", "1024x768x24"],
                              pass_fds=(write,), stderr=subprocess.DEVNULL)
    os.close(write)
    with os.fdopen(read) as number:
        os.environ["DISPLAY"] = ":" + number.readline().strip()
    os.environ.pop("WAYLAND_DISPLAY", None)
    os.environ.pop("XAUTHORITY", None)
    return server


def save_request(folder: Path, body: dict) -> None:
    folder.mkdir(parents=True)
    text, images = [], 0
    for message in body["messages"]:
        content = message["content"]
        parts = content if isinstance(content, list) else [{"type": "text", "text": content}]
        text.append(f"===== {message['role']} =====")
        for part in parts:
            if part["type"] == "text":
                text.append(part["text"])
                continue
            header, data = part["image_url"]["url"].split(",", 1)
            images += 1
            name = f"screen-{images}.{'png' if 'png' in header else 'jpg'}"
            (folder / name).write_bytes(base64.b64decode(data))
            text.append(f"[image: {name}]")
    (folder / "request.txt").write_text("\n".join(text))


def handler(work: Path):
    turns = itertools.count(1)

    class Model(BaseHTTPRequestHandler):
        def do_HEAD(self):
            self.send_response(200)
            self.end_headers()

        def do_POST(self):
            # A web page open on this machine must not be able to talk to us.
            if self.headers.get("origin") or self.path != "/v1/chat/completions":
                self.send_error(403)
                return
            folder = work / f"turn-{next(turns):03}"
            save_request(folder, json.loads(self.rfile.read(int(self.headers["content-length"]))))
            self.send_response(200)
            self.send_header("content-type", "text/event-stream")
            self.end_headers()
            (folder / "pending").touch()
            end = time.monotonic() + REPLY_WAIT
            reply = folder / "reply.txt"
            try:
                while not reply.exists():
                    if time.monotonic() > end:
                        return
                    self.wfile.write(b": waiting\n\n")   # also notices a cancelled request
                    self.wfile.flush()
                    time.sleep(0.5)
                for event in ({"choices": [{"delta": {"content": reply.read_text()}}]},
                              {"choices": [{"delta": {}, "finish_reason": "stop"}]}):
                    self.wfile.write(f"data: {json.dumps(event)}\n\n".encode())
                self.wfile.write(b"data: [DONE]\n\n")
            except OSError:
                (folder / "cancelled").touch()
            finally:
                (folder / "pending").unlink(missing_ok=True)

        def log_message(self, *_):
            pass

    return Model


def run(args) -> int:
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler(work))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    argv = [os.path.abspath(a) if os.path.isfile(a) else a for a in args.command]
    if args.pointer and not POINTER_CLIENT.is_file():
        print("build it first: python scripts/build_freefall.py --pointer")
        return 1
    screen = virtual_screen() if args.pointer else None
    client_binary = str(POINTER_CLIENT) if args.pointer else default_binary()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        env = isolated_env(home)
        driver, brain, client = FreefallDriver(), None, None
        try:
            driver.proc = subprocess.Popen(argv, env=env, cwd=home, start_new_session=True,
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            target = driver._wait_for_window(argv)
            own = {**env, "FREEFALL_OPENAI_COMPATIBLE_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1"}
            with open(work / "brain.log", "wb") as log, open(work / "client.log", "wb") as said:
                serve = [args.freefall, "serve", "--port", str(args.port), "--provider", MODEL,
                         "--decider", "local", "--runs-dir", str(work / "runs")]
                if args.pointer:
                    config = work / "brain.toml"
                    config.write_text("drive_allowed = true\n")
                    serve += ["--config", str(config)]
                brain = subprocess.Popen(serve,
                                         env=own, cwd=home, stdout=log, stderr=subprocess.STDOUT)
                time.sleep(3)
                client_env = {**env, "APPMAP_UNTESTED_DRIVE": "1"} if args.pointer else env
                client = subprocess.Popen(
                    [client_binary, "--brain", f"ws://127.0.0.1:{args.port}/v1/session",
                     "--mode", "drive" if args.pointer else "background",
                     "--private", target, "--text", args.goal, "--yes", "--seconds", str(args.seconds)],
                    env=client_env, cwd=home, stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT)
                client.wait(timeout=args.seconds + 30)
        finally:
            (work / "finished").touch()
            for process in (client, brain):
                if process and process.poll() is None:
                    process.terminate()
                    process.wait(timeout=10)
            driver.close()
            server.shutdown()
            if screen:
                screen.terminate()
                screen.wait(timeout=10)
    return 0


def wait_for_request(args) -> int:
    work = Path(args.work)
    end = time.monotonic() + args.wait
    while time.monotonic() < end:
        for folder in sorted(work.glob("turn-*")):
            if (folder / "pending").exists() and not (folder / "reply.txt").exists():
                print(folder.resolve())
                return 0
        if (work / "finished").exists():
            print("finished")
            return 0
        time.sleep(0.5)
    print("nothing yet")
    return 0


def reply(args) -> int:
    folder = Path(args.folder)
    (folder / "reply.tmp").write_text(sys.stdin.read())
    (folder / "reply.tmp").rename(folder / "reply.txt")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(required=True)
    start = sub.add_parser("run")
    start.add_argument("--work", required=True)
    start.add_argument("--goal", required=True)
    start.add_argument("--seconds", type=int, default=900)
    start.add_argument("--port", type=int, default=8765)
    start.add_argument("--freefall", default="freefall", help="the installed freefall command")
    start.add_argument("--pointer", action="store_true",
                       help="click and type anywhere in the app, on a virtual screen started for this run")
    start.add_argument("command", nargs="+")
    start.set_defaults(func=run)
    waiting = sub.add_parser("next")
    waiting.add_argument("--work", required=True)
    waiting.add_argument("--wait", type=int, default=110)
    waiting.set_defaults(func=wait_for_request)
    answer = sub.add_parser("reply")
    answer.add_argument("folder")
    answer.set_defaults(func=reply)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
