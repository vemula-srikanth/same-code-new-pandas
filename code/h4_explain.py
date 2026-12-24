"""H4 support (PREREG_BCB.md): say exactly where each silently different solution differs between the baseline
(b1, pandas 2.3.3) and a target replay, for every differing call. Reuses compare_bcb.eq and the stored replays.
Read-only. Run in the target venv:  python -I h4_explain.py OUT_DIR SCORE_JSON TARGET > explain.txt
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import compare_bcb as C


def s(x, n=160):
    x = repr(x)
    return x if len(x) <= n else x[:n] + "..."


def diff(a, b, path, out, depth=0):
    """Append human-readable difference lines for a vs b at `path`."""
    if depth > 6 or len(out) > 12:
        return
    try:
        import matplotlib.axes, matplotlib.figure
        if isinstance(a, (matplotlib.axes.Axes, matplotlib.figure.Figure)) and type(a) is type(b):
            fa, fb = C._mpl_fp(a), C._mpl_fp(b)
            for i, (x, y) in enumerate(zip(fa, fb)):
                for k in x:
                    if not C.eq(x[k], y[k])[0]:
                        out.append(f"{path}.ax{i}.{k}: {s(x[k])} -> {s(y[k])}")
            if len(fa) != len(fb):
                out.append(f"{path}: n_axes {len(fa)} -> {len(fb)}")
            return
    except ImportError:
        pass
    if isinstance(a, pd.DataFrame) and isinstance(b, pd.DataFrame):
        if list(a.columns) != list(b.columns):
            out.append(f"{path}: columns {s(list(a.columns))} -> {s(list(b.columns))}")
        if a.shape != b.shape:
            out.append(f"{path}: shape {a.shape} -> {b.shape}")
        if str(a.index.dtype) != str(b.index.dtype):
            out.append(f"{path}: index dtype {a.index.dtype} -> {b.index.dtype}")
        if str(a.columns.dtype) != str(b.columns.dtype):
            out.append(f"{path}: columns dtype {a.columns.dtype} -> {b.columns.dtype}")
        for c in a.columns:
            if c in b.columns:
                diff(a[c], b[c], f"{path}[{c!r}]", out, depth + 1)
        if a.shape == b.shape and list(a.columns) == list(b.columns) and not a.index.equals(b.index):
            out.append(f"{path}: index values {s(list(a.index[:5]))} -> {s(list(b.index[:5]))}")
        return
    if isinstance(a, pd.Series) and isinstance(b, pd.Series):
        if str(a.dtype) != str(b.dtype):
            out.append(f"{path}: dtype {a.dtype} -> {b.dtype}")
        if str(a.index.dtype) != str(b.index.dtype):
            out.append(f"{path}: index dtype {a.index.dtype} -> {b.index.dtype}")
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} -> {len(b)}")
        v = C.eq(a, b)[0]
        if not v:
            na, nb = a.isna().sum(), b.isna().sum()
            ea, eb = C._norm(a), C._norm(b)
            try:
                m = ~((ea == eb) | (ea.isna() & eb.isna())) if len(a) == len(b) and a.index.equals(b.index) else None
            except Exception:
                m = None
            if m is not None and m.any():
                idx = list(m[m].index[:3])
                out.append(f"{path}: values differ at {m.sum()} rows, e.g. {s([(i, a.loc[i], b.loc[i]) for i in idx], 220)}"
                           f" (NA count {na} -> {nb}; None in a: {sum(x is None for x in a)}, in b: {sum(x is None for x in b)})")
            else:
                out.append(f"{path}: values differ: {s(list(a[:4]))} -> {s(list(b[:4]))} (NA {na} -> {nb})")
        return
    if isinstance(a, pd.Index) and isinstance(b, pd.Index):
        if str(a.dtype) != str(b.dtype):
            out.append(f"{path}: Index dtype {a.dtype} -> {b.dtype}")
        if not C.eq(a, b)[0]:
            out.append(f"{path}: Index values {s(list(a[:5]))} -> {s(list(b[:5]))}")
        return
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and type(a) is type(b):
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} -> {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            p = C.eq(x, y)
            if not (p[0] and p[1]):
                diff(x, y, f"{path}[{i}]", out, depth + 1)
        return
    if isinstance(a, dict) and isinstance(b, dict):
        if set(map(repr, a)) != set(map(repr, b)):
            out.append(f"{path}: keys {s(sorted(map(repr, a)))} -> {s(sorted(map(repr, b)))}")
        kb = {repr(k): k for k in b}
        for k in a:
            if repr(k) in kb:
                p = C.eq(a[k], b[kb[repr(k)]])
                if not (p[0] and p[1]):
                    diff(a[k], b[kb[repr(k)]], f"{path}[{k!r}]", out, depth + 1)
        return
    if isinstance(a, np.ndarray) and isinstance(b, np.ndarray):
        out.append(f"{path}: ndarray {a.dtype}{a.shape} -> {b.dtype}{b.shape}; {s(a.ravel()[:6].tolist())} -> {s(b.ravel()[:6].tolist())}")
        return
    if type(a).__eq__ is object.__eq__ and hasattr(a, "__dict__") and type(a) is type(b):
        diff(vars(a), vars(b), f"{path}<{type(a).__name__}>", out, depth + 1)
        return
    out.append(f"{path}: {type(a).__name__} {s(a)} -> {type(b).__name__} {s(b)}")


def explain(out_dir, la, lb, ra, rb):
    slug = ra["task_id"].split("/")[-1]
    lines = []
    ca, cb = ra["calls"], rb["calls"]
    if len(ca) != len(cb):
        lines.append(f"call count {len(ca)} -> {len(cb)}")
    nd = 0
    for x, y in zip(ca, cb):
        if x.get("raised") or y.get("raised"):
            if x.get("raised") != y.get("raised"):
                lines.append(f"call {x['i']} ({x['test']}): raised {x.get('raised')} -> {y.get('raised')}")
            continue
        try:
            A, B = C.load_call(out_dir, la, slug, x), C.load_call(out_dir, lb, slug, y)
            p = C.eq(A, B)
        except Exception as e:
            lines.append(f"call {x['i']} ({x['test']}): load/compare error {type(e).__name__}: {str(e)[:100]}")
            continue
        if p[0] and p[1]:
            continue
        nd += 1
        if nd > 3:
            continue
        d = []
        diff(A, B, "ret", d)
        lines.append(f"call {x['i']} ({x['test']}): value_equal={p[0]} dtype_equal={p[1]}")
        lines += ["    " + t for t in (d or ["(no localised difference found)"])]
    lines.append(f"differing calls: {nd} of {len(ca)}")
    return lines


def main(out_dir, score, target):
    sc = json.load(open(score))
    arms = [("ref", sc["reference"])] + list(sc["models"].items())
    for lab, a in arms:
        if not a["silent_tasks"]:
            continue
        A = {r["task_id"]: r for r in map(json.loads, open(os.path.join(out_dir, f"{lab}_b1.jsonl")))}
        B = {r["task_id"]: r for r in map(json.loads, open(os.path.join(out_dir, f"{lab}_{target}.jsonl")))}
        for tid in a["silent_tasks"]:
            print(f"===== {lab} {tid} | undetected={tid in a['silent_undetected']} | resolution_only={tid in a.get('resolution_only_tasks', [])}")
            try:
                for t in explain(out_dir, f"{lab}_b1", f"{lab}_{target}", A[tid], B[tid]):
                    print("  " + t)
            except Exception as e:
                print(f"  explain error {type(e).__name__}: {e}")
            sys.stdout.flush()


if __name__ == "__main__":
    main(*sys.argv[1:4])
