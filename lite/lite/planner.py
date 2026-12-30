"""unit_planner: inventory + file dependency graph + conversion units for a source tree (or decompiled output dir).
Static, regex/import based (Python uses ast): it never executes or compiles anything. Edges are best effort: dynamic imports, reflection, DI wiring, build-time
codegen and classpath-only dependencies are NOT seen (limitations in every result). Units: strongly connected components stay together, units are packed by
directory under a size cap and ordered leaves first. A unit never mixes atoms more than one dependency level apart, which makes the unit graph acyclic by construction.
Output: evidence record (items = units, paged) + optional plan JSON (`out`) + optional ledger ingest (`ledger` = path to ledger db)."""
from __future__ import annotations
import ast, json, os, re, time, warnings
from collections import defaultdict
from pathlib import Path
from .common import make_evidence, ToolError, path_allowed

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".gradle", ".idea", ".svn", ".hg", ".tox", ".mypy_cache"}
EXT = {".java": "java", ".kt": "kotlin", ".kts": "kotlin", ".py": "python", ".js": "js", ".mjs": "js", ".cjs": "js", ".jsx": "js", ".ts": "ts", ".tsx": "ts",
       ".cs": "csharp", ".php": "php", ".go": "go", ".c": "c", ".h": "c", ".cc": "cpp", ".cpp": "cpp", ".cxx": "cpp", ".hpp": "cpp", ".hh": "cpp"}
PLAYBOOK = {"java": "java-spring.md", "kotlin": "java-spring.md", "python": "python.md", "js": "node.md", "ts": "node.md", "csharp": "dotnet.md",
            "php": "php.md", "go": "native.md", "c": "native.md", "cpp": "native.md"}
BUILD = {"pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "package.json", "requirements.txt", "pyproject.toml", "setup.py", "setup.cfg", "composer.json",
         "go.mod", "makefile", "cmakelists.txt", "dockerfile", "build.xml", "web.xml", "gemfile", "cargo.toml", "tox.ini", "pipfile"}
BUILD_EXT = {".csproj", ".sln", ".fsproj", ".vbproj", ".gradle", ".mk"}
MAX_FILE = 2_000_000
MAX_FILES = 30000
GEN_DIRS = {"obj", "dist", "target", "__generated__", "generated"}
LIB_DIRS = {"vendor", "third_party", "thirdparty", "external", "site-packages"}

ENTRY = {
    "java": r"static\s+void\s+main\s*\(|@(?:Rest)?Controller\b|@RequestMapping|@(?:Get|Post|Put|Delete|Patch)Mapping|extends\s+HttpServlet|@WebServlet|@Scheduled|@SpringBootApplication|@KafkaListener|@JmsListener",
    "kotlin": r"fun\s+main\s*\(|@(?:Rest)?Controller\b|@(?:Get|Post|Put|Delete)Mapping|@Scheduled|@SpringBootApplication",
    "python": r"__name__\s*==\s*[\"']__main__[\"']|@\w+\.(?:route|get|post|put|delete)\(|\bFlask\(|\bFastAPI\(|argparse\.ArgumentParser|import\s+click|urlpatterns\s*=|sched\.|crontab",
    "js": r"\.listen\(|express\(\)|createServer\(|process\.argv|^#!/usr/bin/env node|cron\.schedule|\.(?:get|post|put|delete)\(\s*['\"]/",
    "csharp": r"static\s+(?:async\s+)?(?:void|int|Task)\s+Main\s*\(|\[ApiController\]|\[Http(?:Get|Post|Put|Delete)|:\s*(?:Controller|ControllerBase)\b|WebApplication\.Create|\[Route\(",
    "php": r"\$_(?:GET|POST|REQUEST|SERVER)\b|php://stdin|\$argv\b|Route::(?:get|post)",
    "go": r"^func\s+main\s*\(|http\.HandleFunc|http\.ListenAndServe|cobra\.Command",
    "c": r"\bint\s+main\s*\(|\bvoid\s+main\s*\(",
}
ENTRY["ts"] = ENTRY["js"]
ENTRY["cpp"] = ENTRY["c"]
CRON_HINT = re.compile(r"\bcron\b|@Scheduled|crontab|schedule\.every|\bQuartz\b|IHostedService|BackgroundService", re.I)

RISK = {
    "money": r"BigDecimal|\bDecimal\b|decimal\.|Decimal\(|RoundingMode|ROUND_(?:HALF|UP|DOWN|CEIL|FLOOR)|setScale|\bcurrency\b|\bMoney\b|\binterest\b|\bbalance\b|\bprice\b|\bamount\b|bcmath|bcadd|number_format|MidpointRounding|Math\.round|\bfixed[_ ]?point",
    "datetime": r"\bLocalDate|ZonedDateTime|TimeZone|ZoneId|\bCalendar\b|SimpleDateFormat|strftime|strptime|\bdatetime\b|\btimezone\b|DateTime\b|moment\(|dayjs|time\.Time|\bgmdate\b|\bmktime\b|\bstrtotime\b|new Date\(|Date\.now|localtime|gmtime",
    "encoding": r"[Cc]harset|StandardCharsets|\.encode\(|\.decode\(|utf-?8|iso-8859|latin-?1|cp1252|codecs\.|getBytes\(|Encoding\.|mb_convert|iconv|TextDecoder|Buffer\.from|wchar_t|setlocale",
    "db": r"\bSELECT\b.+\bFROM\b|\bINSERT\s+INTO\b|\bUPDATE\b\s+\w+\s+SET\b|JdbcTemplate|EntityManager|@Query|sqlalchemy|cursor\.execute|sqlite3|SqlConnection|DbContext|\bPDO\b|database/sql|mysqli|createStatement|PreparedStatement|\bpsycopg|\.query\(",
    "file-io": r"\bopen\(|FileInputStream|FileOutputStream|FileReader|FileWriter|Files\.(?:read|write|new)|\bfopen\b|file_get_contents|file_put_contents|os\.Open|os\.ReadFile|ReadAllText|File\.Open|fs\.(?:read|write)|readFileSync|\bfread\b|\bfwrite\b|std::[io]fstream",
    "concurrency": r"\bThread\b|synchronized|ExecutorService|CompletableFuture|asyncio|threading|multiprocessing|\bgo\s+func|sync\.(?:Mutex|WaitGroup)|\bpthread|Task\.Run|\block\s*\(|ReentrantLock|Atomic(?:Integer|Long)|Worker\(|worker_threads|\bchan\b",
    "auth": r"\bpassword\b|\bpasswd\b|\bjwt\b|\boauth|\bBearer\b|\bhmac\b|MessageDigest|\bbcrypt|\bsecret\b|Authorization|\bsha256\b|\bmd5\b|\bcrypto\b",
}
RISK_RX = {k: re.compile(v, re.I if k in ("money", "auth", "db") else 0) for k, v in RISK.items()}
REGEX_USE = re.compile(r"Pattern\.compile|\.matches\(|re\.(?:compile|match|search|sub|findall)|new\s+Regex|Regex\.|preg_\w+|new\s+RegExp|regexp\.(?:Must)?Compile|\.replaceAll\(|\.match\(|std::regex|regcomp")
TEST_RX = re.compile(r"(^|/)(tests?|__tests__|spec|specs|testing)(/|$)|(^|/)(test_[^/]*|[^/]*_test\.(py|go)|[^/]*(Test|Tests|IT)\.(java|kt|cs)|[^/]*\.(test|spec)\.(js|ts|tsx|jsx))$")


def _read(p):
    b = p.read_bytes()
    if b"\0" in b[:4096]:
        return None
    for enc in ("utf-8", "cp1252"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("latin-1")


class F:
    __slots__ = ("rel", "lang", "loc", "text", "pkg", "types", "imports", "entry", "risk", "is_test", "deps", "kind")

    def __init__(self, rel, lang):
        self.rel, self.lang, self.loc, self.pkg, self.types, self.imports = rel, lang, 0, "", [], []
        self.entry, self.risk, self.is_test, self.deps, self.kind = [], set(), False, set(), "source"


# ---------- per-language extraction (declared names + raw imports) ----------
def _extract(f: F, t: str):
    L = f.lang
    if L in ("java", "kotlin"):
        m = re.search(r"^\s*package\s+([\w.]+)", t, re.M)
        f.pkg = m.group(1) if m else ""
        f.types = re.findall(r"\b(?:class|interface|enum|record|object|@interface|typealias)\s+([A-Z]\w*)", t)
        f.imports = [(m.group(2) + (".*" if m.group(3) else ""), bool(m.group(1))) for m in re.finditer(r"^\s*import\s+(static\s+)?([\w.]+?)(\.\*)?\s*;?\s*$", t, re.M)]
    elif L == "csharp":
        m = re.search(r"^\s*namespace\s+([\w.]+)", t, re.M)
        f.pkg = m.group(1) if m else ""
        f.types = re.findall(r"\b(?:class|interface|struct|enum|record)\s+([A-Z]\w*)", t)
        f.imports = re.findall(r"^\s*(?:global\s+)?using\s+(?:static\s+)?([\w.]+)\s*;", t, re.M)
    elif L == "php":
        m = re.search(r"^\s*namespace\s+([\w\\]+)", t, re.M)
        f.pkg = m.group(1) if m else ""
        f.types = re.findall(r"\b(?:class|interface|trait|enum)\s+([A-Z]\w*)", t)
        f.imports = [("use", x) for x in re.findall(r"^\s*use\s+([\w\\]+)(?:\s+as\s+\w+)?\s*;", t, re.M)] + \
                    [("inc", x) for x in re.findall(r"(?:require|include)(?:_once)?\s*\(?\s*(?:__DIR__\s*\.\s*)?['\"]([^'\"]+)['\"]", t)]
    elif L in ("js", "ts"):
        f.imports = re.findall(r"(?:from\s+|import\s+|require\(\s*|import\(\s*)['\"]([^'\"]+)['\"]", t)
    elif L == "go":
        m = re.search(r"^\s*package\s+(\w+)", t, re.M)
        f.pkg = m.group(1) if m else ""
        imp = re.findall(r"^\s*import\s+(?:\w+\s+)?\"([^\"]+)\"", t, re.M)
        for blk in re.findall(r"^\s*import\s*\((.*?)\)", t, re.M | re.S):
            imp += re.findall(r"\"([^\"]+)\"", blk)
        f.imports = imp
    elif L in ("c", "cpp"):
        f.imports = re.findall(r"^\s*#\s*include\s*[\"<]([^\">]+)[\">]", t, re.M)
    elif L == "python":
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                tree = ast.parse(t)
        except (SyntaxError, ValueError):
            tree = None
        imps = []
        if tree is not None:
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    imps += [(0, a.name, []) for a in n.names]
                elif isinstance(n, ast.ImportFrom):
                    imps.append((n.level, n.module or "", [a.name for a in n.names]))
        else:
            for m in re.finditer(r"^\s*(?:from\s+(\.*)([\w.]*)\s+import\s+([\w, *]+)|import\s+([\w., ]+))", t, re.M):
                if m.group(4):
                    imps += [(0, x.strip().split(" ")[0], []) for x in m.group(4).split(",")]
                else:
                    imps.append((len(m.group(1)), m.group(2), [x.strip() for x in m.group(3).split(",")]))
        f.imports = imps
    if L in ENTRY or L == "ts":
        rx = re.compile(ENTRY.get(L, ENTRY["js"]), re.M)
        f.entry = sorted({("main" if re.search(r"main|__main__|Main|argv|ArgumentParser|click", m.group(0)) else "route" if re.search(r"Mapping|route|Controller|Servlet|listen|Route|Http|get\(|post\(|HandleFunc|express|Flask|FastAPI|urlpatterns", m.group(0)) else "entry")
                          for m in rx.finditer(t)})
    if CRON_HINT.search(t):
        f.entry = sorted(set(f.entry) | {"cron"})
    for tag, rx in RISK_RX.items():
        if rx.search(t):
            f.risk.add(tag)
    if len(REGEX_USE.findall(t)) >= 3:
        f.risk.add("regex-heavy")


# ---------- dependency resolution ----------
class Index:
    def __init__(self, files):
        self.files = files
        self.by_rel = {f.rel: f for f in files}
        self.fq = defaultdict(set)       # pkg.Type -> files (java/kotlin/csharp/php)
        self.type = defaultdict(set)     # simple Type -> files
        self.pkgfiles = defaultdict(set)
        self.pymod = {}                  # dotted module -> file
        self.pysuffix = defaultdict(set)
        self.dirs = defaultdict(list)    # go: dir -> files
        self.base = defaultdict(set)     # basename -> files
        for f in files:
            sep = "\\" if f.lang == "php" else "."
            for t in f.types:
                self.fq[(f.lang if f.lang != "kotlin" else "java", f.pkg + sep + t if f.pkg else t)].add(f.rel)
                self.type[(f.lang if f.lang != "kotlin" else "java", t)].add(f.rel)
            if f.pkg:
                self.pkgfiles[(f.lang, f.pkg)].add(f.rel)
            if f.lang == "python":
                parts = f.rel[:-3].split("/")
                if parts[-1] == "__init__":
                    parts = parts[:-1]
                if parts:
                    self.pymod[".".join(parts)] = f.rel
                    for i in range(len(parts)):
                        self.pysuffix[".".join(parts[i:])].add(f.rel)
            if f.lang == "go":
                self.dirs[os.path.dirname(f.rel)].append(f)
            self.base[os.path.basename(f.rel)].add(f.rel)


_STRIP = re.compile(r"/\*.*?\*/|//[^\n]*|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'", re.S)


def _tokens(t):
    """capitalised identifiers outside comments and string literals (javadoc mentions are not dependencies)"""
    return set(re.findall(r"\b[A-Z]\w*\b", _STRIP.sub(" ", t)))


def _resolve(f: F, t: str, ix: Index):
    L, out, d = f.lang, set(), os.path.dirname(f.rel)
    if L in ("java", "kotlin"):
        key = "java"
        toks = _tokens(t)
        for imp, static in f.imports:
            if imp.endswith(".*"):
                for g in ix.pkgfiles.get(("java", imp[:-2]), set()) | ix.pkgfiles.get(("kotlin", imp[:-2]), set()):
                    if any(ty in toks for ty in ix.by_rel[g].types):
                        out |= {g}
                continue
            parts = imp.split(".")
            for k in range(len(parts), 1, -1):          # drop trailing members/nested classes until a declared type is found
                hit = ix.fq.get((key, ".".join(parts[:k])))
                if hit:
                    out |= hit
                    break
        for ty in toks:                                   # same-package types used by simple name
            for g in ix.type.get((key, ty), ()):
                if g != f.rel and ix.by_rel[g].pkg == f.pkg:
                    out.add(g)
    elif L == "csharp":
        nsset = set(f.imports)
        for ty in _tokens(t):
            for g in ix.type.get(("csharp", ty), ()):
                gp = ix.by_rel[g].pkg
                if g != f.rel and (gp == f.pkg or gp in nsset or f.pkg.startswith(gp + ".") or gp == ""):
                    out.add(g)
    elif L == "php":
        for kind, x in f.imports:
            if kind == "use":
                out |= ix.fq.get(("php", x), set())
            else:
                for cand in (os.path.normpath(os.path.join(d, x)), x.lstrip("/")):
                    if cand in ix.by_rel:
                        out.add(cand)
                        break
                else:
                    out |= {g for g in ix.base.get(os.path.basename(x), ()) if g.endswith(x.lstrip("./"))}
        for ty in _tokens(t):
            for g in ix.type.get(("php", ty), ()):
                if g != f.rel and ix.by_rel[g].pkg == f.pkg:
                    out.add(g)
    elif L in ("js", "ts"):
        for imp in f.imports:
            if not imp.startswith("."):
                continue
            b = os.path.normpath(os.path.join(d, imp))
            stem = re.sub(r"\.(?:js|jsx|mjs|cjs)$", "", b)
            for c in [b] + [stem + e for e in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")] + [b + e for e in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")] + \
                     [b + "/index" + e for e in (".ts", ".tsx", ".js", ".jsx")]:
                if c in ix.by_rel and c != f.rel:
                    out.add(c)
                    break
    elif L == "go":
        for imp in f.imports:
            segs = imp.split("/")
            for i in range(len(segs)):
                suf = "/".join(segs[i:])
                hits = [dd for dd in ix.dirs if dd == suf or dd.endswith("/" + suf)]
                if hits and (i > 0 or "." not in segs[0] or len(hits) == 1):
                    for dd in hits:
                        out |= {g.rel for g in ix.dirs[dd] if g.rel != f.rel}
                    break
    elif L in ("c", "cpp"):
        for imp in f.imports:
            c = os.path.normpath(os.path.join(d, imp))
            if c in ix.by_rel:
                out.add(c)
            else:
                hits = {g for g in ix.base.get(os.path.basename(imp), ()) if g.endswith(imp.lstrip("./"))}
                if len(hits) == 1:
                    out |= hits
    elif L == "python":
        pkg = f.rel[:-3].split("/")[:-1]
        for level, mod, names in f.imports:
            if level:
                base = pkg[:len(pkg) - (level - 1)] if level > 1 else pkg
                full = ".".join(base + ([mod] if mod else []))
                hit = [ix.pymod[full + "." + n] for n in names if (full + "." + n) in ix.pymod]
                if hit:
                    out |= set(hit)
                if full in ix.pymod and (not hit or mod):
                    out.add(ix.pymod[full])
            else:
                for c in [mod + "." + n for n in names] + [mod]:
                    g = ix.pymod.get(c)
                    if g is None:
                        s = ix.pysuffix.get(c, set())
                        g = next(iter(s)) if len(s) == 1 else None
                    if g:
                        out.add(g)
                    if g and c == mod:
                        break
    out.discard(f.rel)
    return out


# ---------- graph ----------
def _scc(nodes, deps):
    """iterative Tarjan; components are emitted dependencies-first."""
    idx, low, on, st, res, n = {}, {}, set(), [], [], [0]
    for s in nodes:
        if s in idx:
            continue
        work = [(s, iter(sorted(deps.get(s, ()))))]
        idx[s] = low[s] = n[0]; n[0] += 1; st.append(s); on.add(s)
        while work:
            v, it = work[-1]
            adv = False
            for w in it:
                if w not in idx:
                    idx[w] = low[w] = n[0]; n[0] += 1; st.append(w); on.add(w)
                    work.append((w, iter(sorted(deps.get(w, ())))))
                    adv = True
                    break
                if w in on:
                    low[v] = min(low[v], idx[w])
            if adv:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[v])
            if low[v] == idx[v]:
                comp = []
                while True:
                    w = st.pop(); on.discard(w); comp.append(w)
                    if w == v:
                        break
                res.append(sorted(comp))
    return res


def plan_units(files, deps, cap):
    """-> (units, cycles). files: {rel: F}; deps: {rel: set(rel)} restricted to unit files."""
    comps = _scc(sorted(files), deps)
    cid = {r: i for i, c in enumerate(comps) for r in c}
    cdeps = [set() for _ in comps]
    for r, ds in deps.items():
        for d in ds:
            if cid[d] != cid[r]:
                cdeps[cid[r]].add(cid[d])
    level = [0] * len(comps)
    for i in range(len(comps)):                          # emission order: dependencies first
        level[i] = 1 + max((level[d] for d in cdeps[i]), default=-1)
    size = [sum(files[r].loc for r in c) for c in comps]
    order = sorted(range(len(comps)), key=lambda i: (os.path.dirname(comps[i][0]), level[i], comps[i][0]))
    groups, cur, curdir, cmin, csz = [], [], None, 0, 0
    for i in order:
        dr = os.path.dirname(comps[i][0])
        if cur and dr == curdir and level[i] - cmin <= 1 and csz + size[i] <= cap:
            cur.append(i); csz += size[i]
        else:
            if cur:
                groups.append(cur)
            cur, curdir, cmin, csz = [i], dr, level[i], size[i]
    if cur:
        groups.append(cur)
    gof = {i: g for g, m in enumerate(groups) for i in m}
    gdeps = [set(gof[d] for i in m for d in cdeps[i]) - {g} for g, m in enumerate(groups)]
    indeg, rev = [len(s) for s in gdeps], defaultdict(list)
    for g, s in enumerate(gdeps):
        for d in s:
            rev[d].append(g)
    glevel = [min(level[i] for i in m) for m in groups]
    ready = sorted((g for g in range(len(groups)) if indeg[g] == 0), key=lambda g: (glevel[g], g))
    topo = []
    while ready:
        g = ready.pop(0); topo.append(g)
        for h in rev[g]:
            indeg[h] -= 1
            if indeg[h] == 0:
                ready.append(h); ready.sort(key=lambda x: (glevel[x], x))
    leftover = [g for g in range(len(groups)) if g not in set(topo)]       # cannot happen by construction; reported if it does
    topo += leftover
    uid = {g: f"u{n + 1:03d}" for n, g in enumerate(topo)}
    units = []
    for g in topo:
        fl = sorted(r for i in groups[g] for r in comps[i])
        cyc = [comps[i] for i in groups[g] if len(comps[i]) > 1]
        loc = sum(files[r].loc for r in fl)
        langs = defaultdict(int)
        for r in fl:
            langs[files[r].lang] += files[r].loc
        lang = max(langs, key=langs.get)
        risk = sorted(set().union(*(files[r].risk for r in fl)))
        flags = []
        if cyc:
            flags.append("cycle")
        if loc > cap:
            flags.append("oversize" + ("_file" if len(fl) == 1 else "_cycle"))
        if g in leftover:
            flags.append("unit_graph_cycle")
        d0 = os.path.dirname(fl[0]) or "."
        slug = re.sub(r"[^A-Za-z0-9]+", "-", (Path(d0).name if d0 != "." else Path(fl[0]).stem)).strip("-").lower() or "root"
        units.append({"id": uid[g], "name": f"{uid[g]}-{slug}", "files": fl, "loc": loc, "lang": lang, "deps": sorted(uid[h] for h in gdeps[g]),
                      "risk": risk, "flags": flags, "cycles": cyc, "entry_points": sorted({e for r in fl for e in files[r].entry}),
                      "playbook": [PLAYBOOK.get(lang, "loop.md"), "loop.md"], "level": glevel[g]})
    return units, [c for c in comps if len(c) > 1]


def unit_planner(path, max_unit_lines=500, out=None, ledger=None, include_tests=False, max_files=MAX_FILES, offset=0, limit=60):
    """Conversion-unit planner: inventory (languages, loc, build files, entry points), file dependency graph (Java, Kotlin, Python, JS/TS, C#, PHP, Go, C/C++),
    clustering into units under max_unit_lines (cycles kept together, oversize flagged), leaves-first order, risk tags (money, datetime, encoding, regex-heavy, db, file-io,
    concurrency, auth) and a suggested playbook per unit. out=PATH writes the full plan JSON; ledger=PATH adds the units to that ledger db. Import-based: reflection/DI/codegen edges are not seen."""
    t0 = time.time()
    root = Path(path)
    if not root.is_dir():
        raise ToolError("bad_params", "path must be a directory")
    cap = max(20, int(max_unit_lines))
    reasons, lims = [], ["edges come from imports/includes and (Java/C#/PHP) type-name use, not from a compiler: reflection, DI wiring, dynamic imports and codegen are missed; "
                         "type-name matches can add false edges for common names", "risk tags are keyword hints, not findings", "unit boundaries are a proposal: size cap + directory + dependency level"]
    files, other, build, nfiles = {}, defaultdict(int), [], 0
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS and not d.startswith(".git"))
        for fn in sorted(fns):
            p = Path(dp) / fn
            rel = p.relative_to(root).as_posix()
            nfiles += 1
            if nfiles > int(max_files):
                reasons.append(f"file cap {max_files} reached; remaining files not inventoried")
                dns[:] = []
                break
            low = fn.lower()
            if low in BUILD or p.suffix.lower() in BUILD_EXT:
                build.append(rel)
            lang = EXT.get(p.suffix.lower())
            if not lang:
                other[p.suffix.lower() or "(none)"] += 1
                continue
            try:
                if p.stat().st_size > MAX_FILE:
                    reasons.append(f"skipped {rel}: larger than {MAX_FILE} bytes")
                    continue
                t = _read(p)
            except OSError as e:
                reasons.append(f"unreadable {rel}: {e.__class__.__name__}")
                continue
            if t is None:
                continue
            f = F(rel, lang)
            f.loc = sum(1 for ln in t.splitlines() if ln.strip())
            f.is_test = bool(TEST_RX.search(rel))
            if any(part in LIB_DIRS for part in rel.split("/")[:-1]):
                f.kind = "vendored"
            elif any(part in GEN_DIRS for part in rel.split("/")[:-1]):
                f.kind = "generated"
            _extract(f, t)
            f.text = t if len(t) < 400_000 else t[:400_000]
            files[rel] = f
    ix = Index(list(files.values()))
    for f in files.values():
        f.deps = _resolve(f, f.text, ix)
    edges_total = sum(len(f.deps) for f in files.values())
    inv_langs = defaultdict(lambda: {"files": 0, "loc": 0})
    for f in files.values():
        inv_langs[f.lang]["files"] += 1
        inv_langs[f.lang]["loc"] += f.loc
    use = {r: f for r, f in files.items() if (include_tests or not f.is_test) and f.kind == "source"}
    skipped_nonunit = len(files) - len(use)
    deps = {r: {d for d in f.deps if d in use} for r, f in use.items()}
    units, cycles = plan_units(use, deps, cap)
    if skipped_nonunit:
        lims.append(f"{skipped_nonunit} test/vendored/generated (obj, dist, target) files are in the inventory but not in any unit (include_tests=true adds tests)")
    entries = sorted(({"file": r, "kinds": f.entry} for r, f in files.items() if f.entry), key=lambda e: e["file"])
    stacks = sorted({PLAYBOOK[f.lang] for f in files.values()})
    if any(Path(b).name.lower() in ("dockerfile",) or b.endswith((".yml", ".yaml")) for b in build) or any(f.endswith(("Dockerfile", ".yaml")) for f in other):
        stacks.append("ops-deploy.md")
    plan = {"version": 1, "root": str(root), "max_unit_lines": cap, "generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "inventory": {"files_seen": nfiles, "source_files": len(files), "loc": sum(f.loc for f in files.values()), "languages": dict(inv_langs), "other_extensions": dict(sorted(other.items(), key=lambda kv: -kv[1])[:15]),
                          "build_files": build[:60], "entry_points": entries[:100], "entry_points_total": len(entries)},
            "graph": {"nodes": len(files), "edges": edges_total, "cycles": len(cycles), "cycle_sizes": sorted((len(c) for c in cycles), reverse=True)[:10]},
            "units": units, "playbooks": ["loop.md"] + stacks, "seconds": round(time.time() - t0, 2)}
    ledger_note = None
    if ledger:
        if not path_allowed(ledger):
            raise ToolError("path_not_allowed", "ledger path outside LITE_ALLOWED_ROOTS")
        try:
            from .ledger import Ledger, LedgerError
        except ImportError:
            ledger_note = "ledger module not present: plan JSON only"
        else:
            L, added, existing = Ledger(ledger), 0, 0
            for u in units:
                try:
                    L.add_unit(u["name"], u["risk"], {k: u[k] for k in ("id", "files", "deps", "loc", "lang", "playbook", "flags", "entry_points")})
                    added += 1
                except LedgerError:
                    existing += 1
            ledger_note = f"ledger {ledger}: {added} units added, {existing} already present"
    if out:
        if not path_allowed(out):
            raise ToolError("path_not_allowed", "out path outside LITE_ALLOWED_ROOTS")
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps(plan, indent=1))
    over = [u["id"] for u in units if "oversize_file" in u["flags"] or "oversize_cycle" in u["flags"]]
    if over:
        reasons.append(f"{len(over)} units exceed the size cap (single large file or a dependency cycle that cannot be split): {', '.join(over[:8])}")
    rows = [{"id": u["id"], "loc": u["loc"], "lang": u["lang"], "files": len(u["files"]), "first_files": u["files"][:3], "deps": u["deps"], "risk": u["risk"], "flags": u["flags"], "playbook": u["playbook"][0]}
            for u in units]
    start = max(0, int(offset))
    page = rows[start:start + int(limit)]
    if start + int(limit) < len(rows):
        lims.append(f"units {start + 1}-{start + len(page)} of {len(rows)} shown; call again with offset={start + len(page)} (full plan: out=PATH or raw_output)")
    summ = f"{len(units)} units, {plan['inventory']['source_files']} source files, {plan['inventory']['loc']} loc, {edges_total} edges, {len(cycles)} cycles, {plan['seconds']}s"
    data = {"inventory": {k: v for k, v in plan["inventory"].items() if k != "entry_points"}, "entry_points": entries[:20], "graph": plan["graph"], "playbooks": plan["playbooks"],
            "units_total": len(units), "plan_file": out, "ledger": ledger_note, "seconds": plan["seconds"]}
    return make_evidence("unit_planner", engine={"name": "lite-planner", "version": "1"}, input_path=None, command=["static scan"],
                         params={"path": str(root), "max_unit_lines": cap, "include_tests": bool(include_tests)}, summary=summ, items=page, data=data,
                         limitations=lims, partial_reasons=reasons)
