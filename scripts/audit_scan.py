"""Scan DQ_Validator and IMAP-clean for hardcoded numbers, weights, thresholds and string lists.

Read-only. Never opens .env files. Redacts anything that looks like a credential.
Writes a JSON inventory to argv[1].
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

ROOTS = {"DQ_Validator": Path("E:/LR 1/DQ_Validator"), "IMAP-clean": Path("E:/LR 1/IMAP-clean")}
SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    "output",
    "outputs",
    "data",
    "catboost_info",
    "models",
    "logs",
    ".vscode",
    ".idea",
}
EXTS = {".py", ".yaml", ".yml", ".sql", ".toml"}
SECRET = re.compile(
    r"(postgres(ql)?://|neon\.tech|npg_|password|passwd|secret|api[_-]?key|token|sk-|gsk_|@)", re.I
)


def redact(text: str) -> str:
    if SECRET.search(text):
        return "[REDACTED: line looks like it holds a credential or connection string]"
    return text


def files():
    for name, root in ROOTS.items():
        for p in sorted(root.rglob("*")):
            rel = p.relative_to(root)
            if any(part in SKIP_DIRS for part in rel.parts[:-1]):
                continue
            if p.name.startswith(".env") or not p.is_file() or p.suffix not in EXTS:
                continue
            if p.name.endswith(".backup"):
                continue
            yield name, root, rel, p


def trivial(v) -> bool:
    return isinstance(v, bool) or v in (0, 1, -1)


def scan_py(src: str):
    lines = src.splitlines()
    out = []
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return [{"line": e.lineno or 0, "kind": "syntax-error", "value": str(e.msg), "code": ""}]
    parents = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node

    def code(n):
        return redact(lines[n.lineno - 1].strip()[:160]) if 0 < n.lineno <= len(lines) else ""

    def in_docstring_or_fstring(n):
        p = parents.get(n)
        return isinstance(p, ast.JoinedStr | ast.FormattedValue)

    for node in ast.walk(tree):
        # numeric literals
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, int | float)
            and not isinstance(node.value, bool)
        ):
            if in_docstring_or_fstring(node):
                continue
            p = parents.get(node)
            ctx = type(p).__name__ if p else ""
            if isinstance(p, ast.UnaryOp):
                p = parents.get(p)
            # skip slicing/indexing/range/len-style index noise for 0/1/-1
            if trivial(node.value):
                continue
            if (
                isinstance(p, ast.Subscript | ast.Slice)
                and isinstance(node.value, int)
                and abs(node.value) < 10
            ):
                kind = "index"
            elif isinstance(p, ast.Call) and getattr(p.func, "id", getattr(p.func, "attr", "")) in {
                "range",
                "round",
                "head",
                "tail",
                "sleep",
                "ljust",
                "rjust",
                "center",
            }:
                kind = "format/loop"
            elif isinstance(p, ast.BinOp) and isinstance(p.op, ast.Mult) and node.value in (100, 100.0):
                kind = "percent-scale"
            else:
                kind = "number"
            out.append(
                {"line": node.lineno, "kind": kind, "value": node.value, "ctx": ctx, "code": code(node)}
            )
        # string collections (keyword / synonym / pattern lists)
        if isinstance(node, ast.List | ast.Set | ast.Tuple):
            strs = [e.value for e in node.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            if len(strs) >= 3 and len(strs) == len(node.elts):
                out.append(
                    {
                        "line": node.lineno,
                        "kind": "string-list",
                        "value": len(strs),
                        "sample": [redact(s)[:40] for s in strs[:8]],
                        "code": code(node),
                    }
                )
        if isinstance(node, ast.Dict) and len(node.keys) >= 3:
            ks = [k.value for k in node.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
            nums = [
                v.value
                for v in node.values
                if isinstance(v, ast.Constant)
                and isinstance(v.value, int | float)
                and not isinstance(v.value, bool)
            ]
            strlists = [v for v in node.values if isinstance(v, ast.List | ast.Tuple | ast.Set)]
            if ks and len(nums) >= 2:
                out.append(
                    {
                        "line": node.lineno,
                        "kind": "numeric-dict",
                        "value": len(nums),
                        "sample": [redact(k)[:30] for k in ks[:8]],
                        "code": code(node),
                    }
                )
            elif ks and len(strlists) >= 2:
                out.append(
                    {
                        "line": node.lineno,
                        "kind": "dict-of-lists",
                        "value": len(strlists),
                        "sample": [redact(k)[:30] for k in ks[:8]],
                        "code": code(node),
                    }
                )
    return out


NUM_LINE = re.compile(r"(?<![\w.])-?\d+(\.\d+)?(?![\w.])")


def scan_text(src: str, suffix: str):
    out = []
    for i, raw in enumerate(src.splitlines(), 1):
        line = raw.split("#", 1)[0] if suffix in {".yaml", ".yml", ".toml"} else raw.split("--", 1)[0]
        if not line.strip():
            continue
        vals = [m.group(0) for m in NUM_LINE.finditer(line)]
        vals = [v for v in vals if v not in {"0", "1", "-1"}]
        if vals:
            out.append({"line": i, "kind": "config-number", "value": vals, "code": redact(raw.strip()[:160])})
    return out


def main():
    inv = []
    for name, _root, rel, p in files():
        try:
            src = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            src = p.read_text(encoding="latin-1")
        items = scan_py(src) if p.suffix == ".py" else scan_text(src, p.suffix)
        inv.append({"repo": name, "file": rel.as_posix(), "lines": src.count("\n") + 1, "items": items})
    Path(sys.argv[1]).write_text(json.dumps(inv, indent=1, default=str), encoding="utf-8")
    for f in inv:
        kinds = {}
        for it in f["items"]:
            kinds[it["kind"]] = kinds.get(it["kind"], 0) + 1
        print(
            f"{f['repo']:13} {f['file']:55} {f['lines']:5}  "
            + " ".join(f"{k}={v}" for k, v in sorted(kinds.items()))
        )


if __name__ == "__main__":
    main()
