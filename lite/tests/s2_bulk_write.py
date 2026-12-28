"""Session 2 test (needs Ghidra): bulk export (stable names, filters, batch fetch) and the write path (rename/comment/type/signature, ledger, refusals)."""
import json, shutil, tempfile
from pathlib import Path
from s2_common import *
from lite.tools import dispatch

OUT = build.build(tempfile.mkdtemp(prefix="lite-s2-fx-"))
BIG, STR = str(OUT / "big"), str(OUT / "big_stripped")
orig = sha(BIG)


def index_of(r):
    return [json.loads(l) for l in Path(r["data"]["index"]).read_text().splitlines()]


r = dispatch("native_decompile_all", {"path": BIG, "limit": 5})
check("decompile_all: runs, all selected functions ok", "error" not in r and r["data"]["failed"] == 0 and r["data"]["ok"] == r["data"]["selected"] >= 320, r.get("error") or r["summary"])
check("decompile_all: result within 8 KB budget, never full text", r["bytes_returned"] <= 8192 and len(r["items"]) == 5 and "text" not in r, str(r["bytes_returned"]))
E1 = index_of(r)
okE = [e for e in E1 if e["status"] == "ok"]
check("index: entries carry address/name/size/status/sha256/callers/callees", all(k in okE[0] for k in ("address", "name", "size", "sha256", "callers", "callees")) and len(okE) == r["data"]["ok"])
check("index: files exist, named <address>_<name>.c, sha256 matches", all((Path(r["data"]["directory"]) / e["file"]).name.startswith(e["address"] + "_") and sha(Path(r["data"]["directory"]) / e["file"]) == e["sha256"] for e in okE[:50]))
check("index: skipped (thunk/external) listed as skipped, not exported", any(e["status"] == "skipped" for e in E1) and not any(e["status"] == "ok" and e["name"] in ("puts", "printf") for e in E1))
names1 = sorted(p.name for p in Path(r["data"]["directory"]).iterdir())
r2 = dispatch("native_decompile_all", {"path": BIG, "limit": 1})
check("second run redoes nothing (resume)", r2["data"]["done_this_run"] == 0 and r2["data"]["resumed_not_redone"] == r["data"]["selected"], r2["summary"])
shutil.rmtree(Path(r["data"]["directory"]).parent)
r3 = dispatch("native_decompile_all", {"path": BIG, "limit": 1})
names3 = sorted(p.name for p in Path(r3["data"]["directory"]).iterdir())
check("stable names: two independent runs give identical file names and hashes", names1 == names3 and {e["address"]: e["sha256"] for e in okE} == {e["address"]: e["sha256"] for e in index_of(r3) if e["status"] == "ok"}, f"{len(names1)} files")

# user-code filter
u = dispatch("native_decompile_all", {"path": BIG, "user_only": True, "limit": 1})
ents = {e["name"]: e for e in index_of(u)}
crt = [n for n in ("_start", "_init", "_fini", "frame_dummy", "register_tm_clones", "deregister_tm_clones", "__do_global_dtors_aux") if n in ents]
check("user_only: CRT/startup functions are skipped, not exported", crt and all(ents[n]["status"] == "skipped" for n in crt), str(crt))
check("user_only: user code kept (320 fn_*, main, check_point)", u["data"]["selected"] == 322 and ents["main"]["status"] == "ok" and ents["fn_100"]["status"] == "ok", u["summary"])
us = dispatch("native_decompile_all", {"path": STR, "user_only": True, "limit": 1})
check("user_only on the STRIPPED build: ~322 user functions, CRT removed via main-reachability", 320 <= us["data"]["selected"] <= 326 and us["data"]["failed"] == 0, us.get("error") or us["summary"])
check("stripped all-functions run works (FUN_ names)", dispatch("native_decompile_all", {"path": STR, "limit": 1})["data"]["selected"] > us["data"]["selected"])
f = dispatch("native_decompile_all", {"path": BIG, "names": "^fn_1[0-9]$", "limit": 3})
check("names regex filter", f["data"]["selected"] == 10 and f["data"]["ok"] == 10, f["summary"])
fa = ents["fn_7"]["address"]
rg = dispatch("native_decompile_all", {"path": BIG, "ranges": f"0x{ents['fn_10']['address']}-0x{ents['fn_12']['address']}", "limit": 5})
check("address range filter", rg["data"]["selected"] == 3, rg.get("error") or rg["summary"])
b = dispatch("native_decompile_batch", {"path": BIG, "targets": f"fn_5,0x{fa},nonexistent_fn"})
check("batch fetch: texts for names/addresses, errors per target, paged evidence", "fn_5" in b["text"] and "fn_7" in b["text"] and len(b["data"]["errors"]) == 1 and b["bytes_returned"] <= 8192, b["summary"])
big = dispatch("native_decompile_batch", {"path": BIG, "targets": ",".join(f"fn_{i}" for i in range(60))})
pg = dispatch("page", {"cursor": big["next_cursor"]}) if big.get("next_cursor") else {}
check("batch fetch of 60 functions pages with next_cursor", big.get("next_cursor") and big["bytes_returned"] <= 8192 and pg.get("text"), f"{big['summary']} {big.get('page')} {big.get('next_cursor')} {big['bytes_returned']}")

# write path
n0 = len(dispatch("native_changes", {"path": BIG})["items"])
check("ledger starts empty", n0 == 0)
for args, why in (({"target": "0xdeadbeef", "new_name": "zz"}, "outside"), ({"target": "main", "new_name": "9bad"}, "name")):
    e = dispatch("native_rename", {"path": BIG, **args})
    check(f"rename refused ({why})", "error" in e, str(e.get("error", ""))[:100])
check("refused writes are not in the ledger", len(dispatch("native_changes", {"path": BIG})["items"]) == 0)
check("refuse comment/type outside program", all("error" in x for x in (dispatch("native_set_comment", {"path": BIG, "target": "0xdeadbeef", "text": "x"}),
      dispatch("native_define_type", {"path": BIG, "declaration": "struct q { int a; };", "apply_to": "0xdeadbeef"}))))
rn = dispatch("native_rename", {"path": BIG, "target": "check_point", "new_name": "inspect_point"})
check("rename function", "error" not in rn and rn["data"]["old"] == "check_point", rn.get("error") or rn["summary"])
d = dispatch("native_decompile", {"path": BIG, "target": "inspect_point"})
check("renamed function visible in later decompile (by new name)", "error" not in d and "inspect_point(" in d["text"], d.get("error") or "")
m = dispatch("native_decompile", {"path": BIG, "target": "main"})
check("rename visible in the caller's decompile", "inspect_point" in m["text"] and "check_point" not in m["text"])
check("rename visible in dossier", "inspect_point" in json.dumps(dispatch("native_dossier", {"path": BIG, "target": "main"})))
g = dispatch("native_rename", {"path": BIG, "target": "g_origin", "new_name": "origin_pt"})
check("rename global", "error" not in g and g["data"]["kind"] == "global", g.get("error") or g["summary"])
dt = dispatch("native_define_type", {"path": BIG, "declaration": "struct pt { int x; int y; };", "apply_to": "origin_pt"})
check("define struct and apply to global", "error" not in dt and dt["data"]["size"] == 8 and dt["data"]["applied_to"], dt.get("error") or dt["summary"])
en = dispatch("native_define_type", {"path": BIG, "declaration": "enum col { RED=1, GREEN, BLUE };"})
check("define enum", "error" not in en and en["data"]["size"] == 4, en.get("error") or "")
check("bad C declaration refused", "error" in dispatch("native_define_type", {"path": BIG, "declaration": "struct { oops"}))
sg = dispatch("native_set_signature", {"path": BIG, "target": "inspect_point", "signature": "int inspect_point(struct pt *p, int count)"})
d = dispatch("native_decompile", {"path": BIG, "target": "inspect_point"})
check("set signature shows struct field access in decompile", "error" not in sg and "p->x" in d["text"] and "int count" in d["text"], sg.get("error") or d["text"][:200])
cm = dispatch("native_set_comment", {"path": BIG, "target": "inspect_point", "text": "S2-COMMENT-MARK"})
check("comment shows in decompile", "S2-COMMENT-MARK" in dispatch("native_decompile", {"path": BIG, "target": "inspect_point"})["text"], cm.get("error") or "")
check("bad signature refused", "error" in dispatch("native_set_signature", {"path": BIG, "target": "inspect_point", "signature": "int ((("}))
r4 = dispatch("native_decompile_all", {"path": BIG, "limit": 1})
fl = [p.name for p in Path(r4["data"]["directory"]).iterdir()]
check("bulk export after writes re-exports and uses the new name (old file removed)", r4["data"]["done_this_run"] >= 320 and any("_inspect_point.c" in n for n in fl) and not any("_check_point.c" in n for n in fl), r4["summary"])
bt = dispatch("native_decompile_batch", {"path": BIG, "targets": "inspect_point"})
check("batch fetch serves fresh export text with the comment", "S2-COMMENT-MARK" in bt["text"] and "1 from export" in bt["summary"], bt["summary"])
ch = dispatch("native_changes", {"path": BIG})
rows = ch["items"]
check("ledger: one line per successful write, in order, with tool/address/old/new/hash/time",
      [x["tool"] for x in rows] == ["native_rename", "native_rename", "native_define_type", "native_define_type", "native_set_signature", "native_set_comment"]
      and all(k in rows[0] for k in ("time", "tool", "address", "old", "new", "input_hash")) and rows[0]["old"] == "check_point" and rows[0]["new"] == "inspect_point", str([x["tool"] for x in rows]))
lf = HOME / "ledger" / f"{orig}.jsonl"
check("ledger is a JSON-lines file in the Lite cache", len(lf.read_text().splitlines()) == 6)
check("original input file unchanged (writes only in the project copy)", sha(BIG) == orig)
from lite.daemon import stop
stop(); time.sleep(4)
d2 = dispatch("native_decompile", {"path": BIG, "target": "inspect_point"})
check("renamed + typed after worker restart (saved to the project copy)", "error" not in d2 and "p->x" in d2["text"] and "S2-COMMENT-MARK" in d2["text"], d2.get("error") or d2["text"][:100])
orphan_check("s2_bulk_write")
finish()
