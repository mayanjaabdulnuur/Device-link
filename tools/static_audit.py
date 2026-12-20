"""Static forensic audit (no third-party packages needed).
Checks: relative-import resolution, imported names exist, circular imports, model attribute typos,
frontend file references, JS->API route matching, HTML ids used by JS, package markers."""
import ast, os, re, sys
from pathlib import Path
ROOT = Path(sys.argv[1]).resolve()
problems = []
def bad(msg): problems.append(msg); print("  PROBLEM:", msg)

# ---------- python modules ----------
py = {p: ast.parse(p.read_text()) for p in ROOT.rglob("*.py") if "__pycache__" not in p.parts}
def modname(p):
    rel = p.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__": parts.pop()
    return ".".join(parts)
by_mod = {modname(p): p for p in py}
def top_names(tree):
    names = set()
    def flat(body):
        for n in body:
            yield n
            if isinstance(n, (ast.If, ast.Try)):
                for blk in (n.body, n.orelse, *[h.body for h in getattr(n,'handlers',[])]):
                    yield from flat(blk)
    for n in flat(tree.body):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)): names.add(n.name)
        elif isinstance(n, ast.Assign):
            for t in n.targets:
                for x in ast.walk(t):
                    if isinstance(x, ast.Name): names.add(x.id)
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name): names.add(n.target.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names: names.add((a.asname or a.name).split(".")[0])
    return names
graph = {m: set() for m in by_mod}
for path, tree in py.items():
    me = modname(path)
    pkg = me if path.name == "__init__.py" else me.rsplit(".", 1)[0] if "." in me else ""
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level:
            base = pkg.split(".") if pkg else []
            base = base[: len(base) - (node.level - 1)] if node.level > 1 else base
            target = ".".join(base + (node.module.split(".") if node.module else []))
            toplevel = node in tree.body
            if target in by_mod:
                if toplevel: graph[me].add(target)
                for a in node.names:
                    sub = f"{target}.{a.name}"
                    if sub in by_mod:
                        if toplevel: graph[me].add(sub)
                    elif a.name not in top_names(py[by_mod[target]]):
                        bad(f"{me}: cannot import name '{a.name}' from {target}")
            else:
                bad(f"{me}: relative import target '{target}' not found (line {node.lineno})")
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in ("backend", "tests"):
            if node.module not in by_mod: bad(f"{me}: absolute import '{node.module}' not found")
# cycles
state = {}
def dfs(m, stack):
    state[m] = 1
    for d in graph.get(m, ()):
        if state.get(d) == 1: bad("circular import: " + " -> ".join(stack + [m, d]))
        elif d not in state: dfs(d, stack + [m])
    state[m] = 2
for m in graph:
    if m not in state: dfs(m, [])
print(f"python modules: {len(by_mod)}; import edges: {sum(len(v) for v in graph.values())}")
# package markers
for d in {p.parent for p in py if p.name != "__init__.py" and "backend" in p.parts or p.parent.name == "tests"}:
    if not (d / "__init__.py").exists(): bad(f"missing __init__.py in {d.relative_to(ROOT)}")
for p in ROOT.rglob("__init__.py"):
    if "__pycache__" not in p.parts and p.stat().st_size == 0: bad(f"{p.relative_to(ROOT)} is EMPTY (GitHub web upload silently skips empty files)")
# model attributes
mt = py[ROOT / "backend/app/models.py"]
classes = {}
for n in mt.body:
    if isinstance(n, ast.ClassDef):
        attrs = {t.target.id for t in n.body if isinstance(t, ast.AnnAssign) and isinstance(t.target, ast.Name)}
        attrs |= {"__table__", "__tablename__", "metadata"}
        classes[n.name] = attrs
for path, tree in py.items():
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Attribute) and isinstance(node.value.value, ast.Name) and node.value.value.id == "m":
            cls, attr = node.value.attr, node.attr
            if cls in classes and attr not in classes[cls]:
                bad(f"{path.relative_to(ROOT)}:{node.lineno}: m.{cls}.{attr} is not a column")
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "m" and node.attr[0].isupper() and node.attr not in classes:
            bad(f"{path.relative_to(ROOT)}:{node.lineno}: m.{node.attr} is not a model")
# route inventory
routes = []
for path in (ROOT / "backend/app/routers").glob("*.py"):
    t = py[path]
    prefix = ""
    for n in ast.walk(t):
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "APIRouter":
            for k in n.keywords:
                if k.arg == "prefix": prefix = k.value.value
    for n in ast.walk(t):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in n.decorator_list:
                if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in ("get", "post", "put", "patch", "delete", "websocket") and d.args:
                    routes.append((d.func.attr.upper(), prefix + d.args[0].value))
mainsrc = (ROOT / "backend/app/main.py").read_text()
pages = re.findall(r'@app\.get\("([^"]+)"', mainsrc) + re.findall(r'for _route in \(([^)]*)\)', mainsrc)
print(f"api routes: {len(routes)}")
dup = {r for r in routes if routes.count(r) > 1}
for r in dup: bad(f"duplicate route {r}")
def route_re(p): return re.compile("^" + re.sub(r"\{[^}]+\}", "[^/]+", p) + "$")
route_res = [(m, route_re(p), p) for m, p in routes]
# frontend
fe = ROOT / "frontend"
for html in (fe / "pages").glob("*.html"):
    txt = html.read_text()
    for ref in re.findall(r'(?:src|href)="(/static/[^"]+)"', txt):
        if not (fe / ref.lstrip("/")).exists(): bad(f"{html.name}: missing asset {ref}")
    ids = set(re.findall(r'id="([^"]+)"', txt))
    for js in re.findall(r'src="/static/js/([^"]+)"', txt):
        if js == "common.js": continue
        src = (fe / "static/js" / js).read_text()
        for gid in re.findall(r"getElementById\('([^']+)'\)", src):
            # ids created dynamically by JS templates count too
            if re.search(r'id="' + re.escape(gid.rsplit("_",1)[0]) + r'_" ?\+', src) or re.search(r'id="s_\' \+', src): continue
            if gid not in ids and f'id="{gid}"' not in src and f"id=\\'{gid}\\'" not in src and f'"{gid}"' not in src and f"id=' + '{gid}" not in src:
                if not re.search(r"""id=\\?['"]\s*\+?\s*['"]?%s""" % re.escape(gid), src) and ("'" + gid + "'") not in re.sub(r"getElementById\('[^']+'\)", "", src):
                    bad(f"{html.name}/{js}: getElementById('{gid}') has no matching id")
# JS -> API
api_calls = set()
for js in (fe / "static/js").glob("*.js"):
    s = js.read_text()
    for m_ in re.finditer(r"api\(\s*('(?:[^'\\]|\\.)*'(?:\s*\+\s*[^,)]+)*|base\s*\+\s*'[^']*'|base)", s):
        api_calls.add((js.name, m_.group(1)))
unmatched = 0
for js, expr in sorted(api_calls):
    lits = re.findall(r"'([^']*)'", expr)
    if expr.strip() == "base": path = "/api/parent/devices/X"
    elif expr.startswith("base"): path = "/api/parent/devices/X" + lits[0]
    else:
        path = lits[0]
        if "?" not in path and ("+" in expr) and path.endswith("/"): path += "X"
    path = path.split("?")[0]
    if not any(rr.match(path) or rr.match(path.rstrip("/")) or rr.match(path + "X") for _, rr, _ in route_res):
        bad(f"{js}: API path '{path}' (from {expr[:50]}) matches no backend route"); unmatched += 1
print(f"JS api() call sites: {len(api_calls)}; unmatched: {unmatched}")
for pth in ("/", "/login", "/register", "/forgot-password", "/reset-password", "/dashboard", "/owner-console", "/health"):
    if pth not in mainsrc: bad(f"page route {pth} not declared in main.py")
print("RESULT:", "CLEAN" if not problems else f"{len(problems)} problem(s)")
sys.exit(1 if problems else 0)
