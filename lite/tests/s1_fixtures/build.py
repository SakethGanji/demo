"""Builds every Session-1a fixture at test time into a directory (nothing binary is committed). Usage: build.py OUTDIR"""
import io, os, shutil, struct, subprocess, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
JDK = os.environ.get("LITE_JDK", "/home/user/tools/jdk")


def _zip(path, files):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in files.items():
            z.writestr(n, d)


def java(out):
    cls = out / "classes"
    srcs = [str(p) for p in (HERE / "java_src").rglob("*.java")]
    subprocess.run([f"{JDK}/bin/javac", "-nowarn", "-d", str(cls), *srcs], check=True, capture_output=True)
    app = {str(p.relative_to(cls)): p.read_bytes() for p in cls.rglob("*.class") if str(p.relative_to(cls)).startswith("com/")}
    ejb = {"META-INF/ejb-jar.xml": (HERE / "desc/ejb-jar.xml").read_text(), **app}
    war = {"WEB-INF/web.xml": (HERE / "desc/web.xml").read_text(), **{"WEB-INF/classes/" + k: v for k, v in app.items()}}
    # (1) MDB class only inside an EJB jar that is inside an EAR; (2) same class in a WAR
    _zip(out / "ejbmod.jar", ejb)
    _zip(out / "shop.war", war)
    _zip(out / "shop.ear", {"META-INF/application.xml": (HERE / "desc/application.xml").read_text(),
                            "ejbmod.jar": (out / "ejbmod.jar").read_bytes()})


def descriptors(out):
    d = HERE / "desc"
    war = {"WEB-INF/web.xml": (d / "web.xml").read_text()}
    for n in ("ibm-web-ext.xml", "ibm-web-bnd.xml", "weblogic.xml", "ibm-web-ext.xmi", "ibm-web-bnd.xmi"):
        war["WEB-INF/" + n] = (d / n).read_text()
    _zip(out / "was.war", war)
    _zip(out / "was.ear", {"META-INF/application.xml": (d / "application.xml").read_text(),
                           "META-INF/ibm-application-bnd.xml": (d / "ibm-application-bnd.xml").read_text(),
                           "META-INF/ibm-application-bnd.xmi": (d / "ibm-application-bnd.xmi").read_text(),
                           "META-INF/weblogic-application.xml": (d / "weblogic-application.xml").read_text(),
                           "was.war": (out / "was.war").read_bytes(),
                           "ejbmod.jar": (out / "ejbmod.jar").read_bytes()})
    _zip(out / "wl-ejb.jar", {"META-INF/ejb-jar.xml": (d / "ejb-jar.xml").read_text(),
                              "META-INF/weblogic-ejb-jar.xml": (d / "weblogic-ejb-jar.xml").read_text()})


def webapp(out):
    d = out / "webapp"
    shutil.copytree(HERE / "webapp", d, dirs_exist_ok=True)
    pk = "pk_" + "test_" + "FIXTUREfixture0123456789"          # never a whole token-shaped string in the repository
    (d / "js/config.js").write_text("var CONFIG = {stripeKey: '" + pk[:8] + "' + '" + pk[8:] + "', ga: 'UA-" + "1234567-1', apiBase: 'https://api.acme.test/v1'};\n"
                                    "CONFIG.mapKey = '" + "fixture-map-" + "key-0123456789abcdef';\n")
    (d / "js/config2.js").write_text("var cfg2 = {publishable: '" + pk + "', track: 'G-" + "ABCDE12345'};\n")


def broken_zips(out):
    data = (out / "shop.ear").read_bytes()
    cd = data.rfind(b"PK\x01\x02")          # cut off the central directory and EOCD: only local headers remain
    (out / "noeocd.ear").write_bytes(data[:cd])
    (out / "cut.ear").write_bytes(data[:int(len(data) * 0.8)])      # truncated mid-archive: the last entries are damaged
    jar = (out / "ejbmod.jar").read_bytes()
    (out / "noeocd.jar").write_bytes(jar[:jar.rfind(b"PK\x01\x02")])


def native(out):
    """MinGW PE, its UPX-packed copy and an NSIS installer; each is built only when its toolchain exists (tests report SKIP otherwise)."""
    gcc = shutil.which("x86_64-w64-mingw32-gcc")
    if gcc:
        subprocess.run([gcc, "-O1", "-o", str(out / "mingw.exe"), str(HERE / "native/h.c")], check=True, capture_output=True)
        subprocess.run([gcc, "-Os", "-s", "-o", str(out / "tiny.exe"), str(HERE / "native/tiny.c")], check=True, capture_output=True)
        if shutil.which("upx"):
            shutil.copy(out / "mingw.exe", out / "packed.exe")
            subprocess.run(["upx", "-q", "-q", str(out / "packed.exe")], check=True, capture_output=True)
    if shutil.which("makensis"):
        shutil.copy(HERE / "native/t.nsi", out / "t.nsi")
        shutil.copy(HERE / "native/h.c", out / "h.c")
        subprocess.run(["makensis", "-V1", "t.nsi"], cwd=out, check=True, capture_output=True)
        (out / "t.nsi").unlink()


def build(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    java(out)
    descriptors(out)
    broken_zips(out)
    webapp(out)
    native(out)
    return out


if __name__ == "__main__":
    print(build(sys.argv[1]))
