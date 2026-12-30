"""Runs INSIDE the namespaces (as pid 1 of the new pid namespace): loopback up, root read-only, tmpfs scratch, rlimits, scrubbed env, exec.
Config arrives as JSON in argv[1]; the command to exec follows after '--'."""
import fcntl, json, os, resource, signal, socket, struct, subprocess, sys


def lo_up():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    ifr = struct.pack("16sH14x", b"lo", 0)
    flags = struct.unpack("16sH14x", fcntl.ioctl(s, 0x8913, ifr))[1]           # SIOCGIFFLAGS
    fcntl.ioctl(s, 0x8914, struct.pack("16sH14x", b"lo", flags | 1))            # SIOCSIFFLAGS, IFF_UP
    s.close()


def mount(*a):
    return subprocess.run(["mount", *a], capture_output=True, text=True)


def readonly_everything():
    mount("--make-rprivate", "/")
    bad = []
    for line in open("/proc/self/mountinfo"):
        mp = line.split()[4].replace("\\040", " ")
        if mp.startswith("/proc"):
            continue
        r = mount("-o", "remount,bind,ro", mp)
        if r.returncode != 0 and mp == "/":
            bad.append(mp)
    return bad


def main():
    cfg = json.loads(sys.argv[1])
    cmd = sys.argv[sys.argv.index("--") + 1:]
    import ctypes
    ctypes.CDLL(None).prctl(1, 9)                      # PR_SET_PDEATHSIG=SIGKILL: if the sandbox launcher dies, pid 1 of the namespace dies and the kernel kills the whole namespace
    lo_up()
    if readonly_everything():
        sys.stderr.write("boot: cannot remount / read-only\n")
        os._exit(97)
    for d, size in (("/tmp", "256m"),):
        if mount("-t", "tmpfs", "-o", f"size={size},mode=1777", "tmpfs", d).returncode != 0:
            sys.stderr.write("boot: cannot mount tmpfs\n")
            os._exit(98)
    os.makedirs("/tmp/home", exist_ok=True)
    for i, d in enumerate(cfg.get("overlay", [])):     # app-owned state that must be writable (e.g. a SQLite file): copy to a private tmpfs mounted over the same path; the host copy is never touched
        import shutil
        stage = f"/tmp/.ov{i}"
        shutil.copytree(d, stage)
        if mount("-t", "tmpfs", "-o", "size=256m", "tmpfs", d).returncode != 0:
            sys.stderr.write(f"boot: cannot mount overlay tmpfs on {d}\n")
            os._exit(99)
        shutil.copytree(stage, d, dirs_exist_ok=True)
        shutil.rmtree(stage)
    L = cfg["limits"]
    for name, val in (("RLIMIT_CPU", L.get("cpu_s")), ("RLIMIT_FSIZE", L.get("fsize_mb") and L["fsize_mb"] << 20), ("RLIMIT_NOFILE", L.get("nofile")),
                      ("RLIMIT_AS", L.get("mem_mb") and L["mem_mb"] << 20), ("RLIMIT_CORE", 0)):
        if val is not None:
            resource.setrlimit(getattr(resource, name), (val, val))
    env = {"PATH": cfg["path"], "HOME": "/tmp/home", "TMPDIR": "/tmp", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": "UTC", "PYTHONDONTWRITEBYTECODE": "1",
           "DOTNET_CLI_HOME": "/tmp/home", "DOTNET_NOLOGO": "1", "DOTNET_CLI_TELEMETRY_OPTOUT": "1", **cfg["env"]}
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)      # over-limit writes fail with EFBIG instead of killing the program (dotnet probes huge sparse files)
    os.umask(0o022)
    if cfg.get("cwd"):
        os.chdir(cfg["cwd"])
    os.execvpe(cmd[0], cmd, env)


main()
