"""Scans the real project with ast and returns graph data. Nothing here is hand-written."""
import ast
import sys
from pathlib import Path

SKIP_DIRS = {"tests", "test", "models", "data", ".streamlit", ".git", "venv", ".venv", "env", "__pycache__", "node_modules", "site-packages", "build", "dist", "arch"}
SKIP_FILES = {"about_architecture.py", "9_About_Architecture.py"}
DATA_EXT = (".csv", ".db", ".sqlite", ".sqlite3", ".json", ".pkl", ".joblib")
KEEP_STDLIB = {"sqlite3"}
ML_LIBS = {"sklearn", "xgboost", "lightgbm", "torch", "tensorflow", "joblib"}
INTEGRATION_WORDS = ("bank", "account", "integration", "gateway", "provider")
GROUP_OVERRIDES = {}  # e.g. {"engine.py": "ML"}


def _stdlib():
    return set(getattr(sys, "stdlib_module_names", set())) or {
        "os", "sys", "re", "json", "time", "math", "random", "typing", "pathlib", "datetime",
        "collections", "itertools", "functools", "logging", "hashlib", "io", "csv", "uuid",
        "dataclasses", "enum", "copy", "warnings", "abc", "string", "textwrap", "inspect"}


STDLIB = _stdlib()


def _py_files(root):
    for p in sorted(Path(root).rglob("*.py")):
        rel = p.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts) or p.name in SKIP_FILES or p.name.startswith(("demo_", "test_")):
            continue
        yield p


def _modname(root, p):
    parts = list(p.relative_to(root).with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _root_name(node):
    while isinstance(node, ast.Attribute):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def _walk_scope(nodes):
    """Walk statements without descending into nested function/class definitions."""
    stack = [n for n in nodes if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    while stack:
        n = stack.pop()
        yield n
        for c in ast.iter_child_nodes(n):
            if not isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                stack.append(c)


def _sig(fn):
    try:
        args = [a.arg for a in fn.args.args if a.arg not in ("self", "cls")]
        ret = f" -> {ast.unparse(fn.returns)}" if fn.returns is not None else ""
        return f"{fn.name}({', '.join(args)}){ret}"
    except Exception:
        return fn.name


def scan_project(root):
    root = Path(root).resolve()
    mods = {}
    for p in _py_files(root):
        try:
            src = p.read_text(encoding="utf-8", errors="ignore")
            tree = ast.parse(src)
            if p.name == "__init__.py" and not tree.body:
                continue
            mods[_modname(root, p)] = {"path": p.relative_to(root).as_posix(), "tree": tree, "loc": src.count("\n") + 1}
        except SyntaxError:
            continue
    local = set(mods)
    by_last = {}
    for m in local:
        by_last.setdefault(m.split(".")[-1], []).append(m)

    def resolve(name):
        if name in local:
            return name
        last = name.split(".")[-1]
        return by_last[last][0] if len(by_last.get(last, [])) == 1 and "." not in name else None

    data_files = {}
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in DATA_EXT and not any(x in SKIP_DIRS for x in p.relative_to(root).parts):
            data_files.setdefault(p.name, p.relative_to(root).as_posix())

    nodes, links = {}, {}

    def add_link(s, t, kind, detail=None, line=None):
        if s == t:
            return
        k = (s, t, kind)
        L = links.setdefault(k, {"source": s, "target": t, "kind": kind, "count": 0, "detail": [], "lines": []})
        L["count"] += 1
        if detail and detail not in L["detail"]:
            L["detail"].append(detail)
        if line and line not in L["lines"]:
            L["lines"].append(line)

    funcs = {}
    for mod, info in mods.items():
        path = info["path"]
        funcs[mod] = {}
        for n in info["tree"].body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                funcs[mod][n.name] = n
            elif isinstance(n, ast.ClassDef):
                for m in n.body:
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        funcs[mod][f"{n.name}.{m.name}"] = m

    for mod, info in mods.items():
        path, tree = info["path"], info["tree"]
        aliases, libs = {}, set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    r = resolve(a.name)
                    top = a.name.split(".")[0]
                    if r:
                        aliases[a.asname or top] = ("mod", r)
                        add_link(path, mods[r]["path"], "imports", f"import {a.name}", n.lineno)
                    elif top in KEEP_STDLIB or top not in STDLIB:
                        aliases[a.asname or top] = ("lib", top)
                        libs.add(top)
            elif isinstance(n, ast.ImportFrom):
                base = n.module or ""
                if n.level:
                    pkg = mod.split(".")[: -n.level] if "." in mod else []
                    base = ".".join(pkg + ([n.module] if n.module else []))
                top = base.split(".")[0]
                for a in n.names:
                    full = f"{base}.{a.name}" if base else a.name
                    if resolve(full):
                        r = resolve(full)
                        aliases[a.asname or a.name] = ("mod", r)
                        add_link(path, mods[r]["path"], "imports", f"from {base} import {a.name}", n.lineno)
                    elif resolve(base):
                        r = resolve(base)
                        aliases[a.asname or a.name] = ("func", r, a.name)
                        add_link(path, mods[r]["path"], "imports", f"from {base} import {a.name}", n.lineno)
                    elif top in KEEP_STDLIB or (top and top not in STDLIB):
                        aliases[a.asname or a.name] = ("lib", top)
                        libs.add(top)

        group = GROUP_OVERRIDES.get(path)
        if not group:
            low = path.lower()
            if any(w in low for w in INTEGRATION_WORDS):
                group = "Integration"
            elif "streamlit" in libs:
                group = "UI"
            elif libs & ML_LIBS:
                group = "ML"
            elif "sqlite3" in libs:
                group = "Storage"
            else:
                group = "Other"
        nodes[path] = {"id": path, "label": path, "kind": "file", "group": group, "path": path, "line": 1,
                       "doc": (ast.get_docstring(tree) or "").split("\n")[0], "loc": info["loc"], "libs": sorted(libs)}

        for lib in libs:
            lid = f"lib::{lib}"
            nodes.setdefault(lid, {"id": lid, "label": lib, "kind": "lib", "group": "Library", "path": lib, "line": 0, "doc": "External library", "loc": 0})
            add_link(path, lid, "uses", "import " + lib)

        for fname, fn in funcs[mod].items():
            fid = f"{path}::{fname}"
            nodes[fid] = {"id": fid, "label": fname, "kind": "function", "group": group, "path": path, "line": fn.lineno,
                          "doc": (ast.get_docstring(fn) or "").split("\n")[0], "sig": _sig(fn), "loc": (fn.end_lineno or fn.lineno) - fn.lineno + 1}
            add_link(path, fid, "defines")

        def handle_calls(nodes_iter, src_id):
            for c in nodes_iter:
                if isinstance(c, ast.Constant) and isinstance(c.value, str):
                    nm = Path(c.value.replace("\\", "/")).name
                    if nm in data_files and c.value.lower().endswith(DATA_EXT):
                        dp = data_files[nm]
                        nodes.setdefault(dp, {"id": dp, "label": dp, "kind": "data", "group": "Data", "path": dp, "line": 0, "doc": "Data file referenced in code", "loc": 0})
                        add_link(src_id, dp, "reads/writes", f"string literal '{c.value}'", getattr(c, "lineno", None))
                if not isinstance(c, ast.Call):
                    continue
                f = c.func
                if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
                    a = aliases.get(f.value.id)
                    if a and a[0] == "mod":
                        tm = a[1]
                        tid = f"{mods[tm]['path']}::{f.attr}" if f.attr in funcs[tm] else mods[tm]["path"]
                        add_link(src_id, tid, "calls", f"{f.value.id}.{f.attr}()", c.lineno)
                        continue
                if isinstance(f, ast.Name):
                    a = aliases.get(f.id)
                    if a and a[0] == "func":
                        tm = a[1]
                        tid = f"{mods[tm]['path']}::{a[2]}" if a[2] in funcs[tm] else mods[tm]["path"]
                        add_link(src_id, tid, "calls", f"{f.id}()", c.lineno)
                    elif f.id in funcs[mod]:
                        add_link(src_id, f"{path}::{f.id}", "calls", f"{f.id}()", c.lineno)
                    elif a and a[0] == "lib":
                        add_link(src_id, f"lib::{a[1]}", "uses", f"{f.id}()", c.lineno)
                    continue
                rn = _root_name(f)
                a = aliases.get(rn) if rn else None
                if a and a[0] == "lib":
                    nm = ast.unparse(f) if hasattr(ast, "unparse") else rn
                    add_link(src_id, f"lib::{a[1]}", "uses", nm + "()", c.lineno)

        handle_calls(_walk_scope(tree.body), path)
        for fname, fn in funcs[mod].items():
            handle_calls(_walk_scope(fn.body), f"{path}::{fname}")

    valid = set(nodes)
    out_links = [l for l in links.values() if l["source"] in valid and l["target"] in valid]
    for l in out_links:
        l["detail"] = l["detail"][:12]
        l["lines"] = sorted(l["lines"])[:12]
    return {"nodes": list(nodes.values()), "links": out_links, "root": str(root)}


def find_function(scan, module_stem, func):
    """Return the real node for module_stem.func (e.g. 'engine', 'score_df') or None."""
    for n in scan["nodes"]:
        if n["kind"] == "function" and (n["label"] == func or n["label"].endswith("." + func)) and Path(n["path"]).stem == module_stem:
            return n
    return None