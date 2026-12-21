"""FLARE FLOSS 3.x: static + stack + tight + decoded (emulated) strings from PE/ELF-shellcode."""
import json
from ..wrapfw import Spec, register
from . import VBIN

def _parse(r, ctx):
    d = json.loads(r.stdout); s = d["strings"]
    items = [{"kind": k, "string": x["string"][:200], "at": hex(x.get("decoded_at") or x.get("function") or x.get("offset") or 0)}
             for k, key in (("decoded", "decoded_strings"), ("stack", "stack_strings"), ("tight", "tight_strings")) for x in s[key]]
    counts = {k: len(v) for k, v in s.items()}
    return {"summary": f"{len(s['decoded_strings'])} decoded, {len(s['stack_strings'])} stack, {len(s['tight_strings'])} tight strings "
            "(static strings skipped: use `strings`/native_strings)", "items": items, "unknown": [],
            "limitations": ["static strings omitted from the evidence (counts only); emulation is bounded and can miss encodings"], "data": counts}

register(Spec("floss", VBIN("floss"), ["{input}", "-j", "-q", "--no", "static"], _parse, kinds=("pe",), license="Apache-2.0",
              timeout=600, mem_mb=4096, install_hint="pip install flare-floss==3.2.0"))
