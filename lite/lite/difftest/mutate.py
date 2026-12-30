"""AST mutation operators used to measure the harness itself: if difftest cannot kill a mutant of a rewrite that passes, its 'N of M reproduced' is weak evidence.
Operators (one mutant per site): arith (+ - * / // %), cmp (< <= > >= == != in/not in), bool (and/or), const (int +-1, float +-0.01, numeric string +1, other short string gets '~'),
round (decimal ROUND_* name swapped), branch (condition negated / if-body removed), ret (return value replaced by None)."""
from __future__ import annotations
import ast, random, re

ARITH = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult, ast.FloorDiv: ast.Div, ast.Mod: ast.FloorDiv}
CMP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In}
ROUNDS = ["ROUND_HALF_UP", "ROUND_HALF_EVEN", "ROUND_DOWN", "ROUND_CEILING", "ROUND_FLOOR", "ROUND_UP", "ROUND_HALF_DOWN"]


def _docstrings(tree):
    ids = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant):
            ids.add(id(n.body[0].value))
    return ids


def sites(tree):
    """-> [(kind, node, extra)] in source order"""
    doc, out = _docstrings(tree), []
    for n in ast.walk(tree):
        if isinstance(n, ast.BinOp) and type(n.op) in ARITH:
            out.append(("arith", n, None))
        elif isinstance(n, ast.Compare) and any(type(o) in CMP for o in n.ops):
            out.append(("cmp", n, None))
        elif isinstance(n, ast.BoolOp):
            out.append(("bool", n, None))
        elif isinstance(n, ast.Constant) and id(n) not in doc and not isinstance(n.value, (bool, type(None), bytes)):
            if isinstance(n.value, str) and (len(n.value) > 40 or not n.value):
                continue
            out.append(("const", n, None))
        elif isinstance(n, ast.Attribute) and n.attr in ROUNDS or isinstance(n, ast.Name) and n.id in ROUNDS:
            for r in ROUNDS:
                if r != (n.attr if isinstance(n, ast.Attribute) else n.id):
                    out.append(("round", n, r))
                    break
        elif isinstance(n, ast.If):
            out.append(("branch_neg", n, None))
            out.append(("branch_drop", n, None))
        elif isinstance(n, ast.Return) and n.value is not None and not isinstance(n.value, ast.Constant):
            out.append(("ret", n, None))
    return out


def apply(tree_src, index):
    """-> (mutated source, description) for the index-th site of the source, or None if it does not unparse/compile."""
    tree = ast.parse(tree_src)
    ss = sites(tree)
    kind, node, extra = ss[index]
    desc = f"{kind}@{getattr(node, 'lineno', '?')}"
    if kind == "arith":
        node.op = ARITH[type(node.op)]()
    elif kind == "cmp":
        i = next(i for i, o in enumerate(node.ops) if type(o) in CMP)
        node.ops[i] = CMP[type(node.ops[i])]()
    elif kind == "bool":
        node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
    elif kind == "const":
        v = node.value
        if isinstance(v, int):
            node.value = v + 1
        elif isinstance(v, float):
            node.value = v + 0.01
        else:
            if v.lstrip("-").isdigit():
                node.value = str(int(v) + 1)
            elif re.fullmatch(r"-?\d+\.\d+", v):
                node.value = repr(float(v) + 0.01)
            else:
                node.value = v + "~"
    elif kind == "round":
        if isinstance(node, ast.Attribute):
            node.attr = extra
        else:
            node.id = extra
    elif kind == "branch_neg":
        node.test = ast.UnaryOp(op=ast.Not(), operand=node.test)
    elif kind == "branch_drop":
        node.body = [ast.Pass()]
    elif kind == "ret":
        node.value = ast.Constant(value=None)
    ast.fix_missing_locations(tree)
    try:
        src = ast.unparse(tree)
        compile(src, "<mutant>", "exec")
    except Exception:
        return None
    return src, desc


def mutants(src, limit=None, seed=1):
    """Deterministic list of (index, kind, mutated source, description); sampled with a fixed seed when over limit."""
    n = len(sites(ast.parse(src)))
    idx = list(range(n))
    if limit and n > limit:
        idx = sorted(random.Random(seed).sample(idx, limit))
    out = []
    for i in idx:
        r = apply(src, i)
        if r:
            out.append((i, r[1].split("@")[0], r[0], r[1]))
    return out
