"""Compare two BigCodeBench replays call by call, in the current (target) environment (PREREG_BCB.md).

Usage: python -I compare_bcb.py OUT_DIR LABEL_A LABEL_B   -> OUT_DIR/cmp_<A>_vs_<B>.jsonl, one row per task.
Each value comparison returns (value_equal, dtype_equal, unit_only): unit_only means every dtype mismatch is only a
datetime unit (ns/us/ms/s) change. pandas 3 `str` dtype is normalised to object first; None and NaN stay different.
"""
import json, math, os, pickle, re, sys
import numpy as np
import pandas as pd

UNIT = re.compile(r"\[(ns|us|ms|s)([,\]])")
RT = 1e-6


def _unit_free(s):
    return UNIT.sub(r"[X\2", s)


def _dt_cmp(da, db):
    sa, sb = str(da), str(db)
    if sa == sb:
        return True, False
    return False, _unit_free(sa) == _unit_free(sb)


def _norm(o):
    if isinstance(o, pd.DataFrame):
        o = o.copy()
        for c in o.columns:
            if isinstance(o[c].dtype, pd.StringDtype):
                o[c] = o[c].astype(object)
        if isinstance(o.index.dtype, pd.StringDtype):
            o.index = o.index.astype(object)
        if isinstance(o.columns.dtype, pd.StringDtype):
            o.columns = o.columns.astype(object)
        return o
    if isinstance(o, pd.Series):
        o = o.copy()
        if isinstance(o.dtype, pd.StringDtype):
            o = o.astype(object)
        if isinstance(o.index.dtype, pd.StringDtype):
            o.index = o.index.astype(object)
        return o
    if isinstance(o, pd.Index) and isinstance(o.dtype, pd.StringDtype):
        return o.astype(object)
    return o


def _none_mask(x):
    if isinstance(x, pd.DataFrame):
        return x.apply(lambda c: c.map(lambda v: v is None) if c.dtype == object else pd.Series(False, index=c.index)).to_numpy()
    if isinstance(x, (pd.Series, pd.Index)):
        return np.array([v is None for v in x]) if x.dtype == object else np.zeros(len(x), bool)
    return None


def _combine(parts):
    v = all(p[0] for p in parts)
    d = all(p[1] for p in parts)
    u = (not d) and all(p[1] or p[2] for p in parts)
    return v, d, u


def _mpl_fp(o):
    import matplotlib.axes, matplotlib.figure
    axes = o.axes if isinstance(o, matplotlib.figure.Figure) else [o]
    fp = []
    for ax in axes:
        def arr(x):
            a = np.asarray(x)
            return a.astype(float).tolist() if a.dtype.kind in "biuf" else a.astype(str).tolist()
        fp.append({
            "title": ax.get_title(), "xlabel": ax.get_xlabel(), "ylabel": ax.get_ylabel(),
            "xticks": [t.get_text() for t in ax.get_xticklabels()], "yticks": [t.get_text() for t in ax.get_yticklabels()],
            "lines": [(arr(l.get_xdata()), arr(l.get_ydata())) for l in ax.get_lines()],
            "patches": [tuple(round(float(v), 6) for v in (p.get_x(), p.get_y(), p.get_width(), p.get_height()))
                        for p in ax.patches if hasattr(p, "get_width")],
            "texts": [t.get_text() for t in ax.texts],
            "collections": [arr(c.get_offsets()) for c in ax.collections if hasattr(c, "get_offsets")],
        })
    return fp


_ART_GETTERS = ["get_xy", "get_width", "get_height", "get_xdata", "get_ydata", "get_offsets", "get_text",
                "get_label", "get_position", "get_array", "get_facecolor", "get_edgecolor", "get_paths"]


def _artist_fp(o):
    """Fingerprint of any other matplotlib object (Rectangle, Line2D, PathCollection, Text, containers...)."""
    import matplotlib.container
    if isinstance(o, matplotlib.container.Container):
        return [type(o).__name__, [_artist_fp(c) for c in o]]
    fp = [type(o).__name__]
    for g in _ART_GETTERS:
        f = getattr(o, g, None)
        if not callable(f):
            continue
        try:
            v = f()
        except Exception:
            continue
        if g == "get_paths":
            v = [np.asarray(p.vertices) for p in v] if v is not None else None
        elif v is not None and not isinstance(v, (str, int, float)):
            try:
                v = np.asarray(v)
                if v.dtype == object:
                    v = repr(v)
            except Exception:
                v = repr(v)
        fp.append((g, v))
    return fp


def _is_mpl(o):
    return type(o).__module__.startswith("matplotlib")


def eq(a, b):
    try:
        import matplotlib.axes, matplotlib.figure
        if isinstance(a, (matplotlib.axes.Axes, matplotlib.figure.Figure)) or isinstance(b, (matplotlib.axes.Axes, matplotlib.figure.Figure)):
            if type(a) is not type(b):
                return False, True, False
            return eq(_mpl_fp(a), _mpl_fp(b))
        if _is_mpl(a) or _is_mpl(b):
            if type(a) is not type(b):
                return False, True, False
            return eq(_artist_fp(a), _artist_fp(b))
    except ImportError:
        pass
    a, b = _norm(a), _norm(b)
    if isinstance(a, pd.DataFrame) and isinstance(b, pd.DataFrame):
        try:
            pd.testing.assert_frame_equal(a, b, check_dtype=False, check_index_type=False, check_column_type=False,
                                          check_exact=False, rtol=RT, check_freq=False, check_flags=False)
            v = a.shape == b.shape and np.array_equal(_none_mask(a), _none_mask(b))
        except (AssertionError, ValueError, TypeError):
            v = False
        parts = [_dt_cmp(x, y) for x, y in zip(a.dtypes, b.dtypes)] if list(a.columns) == list(b.columns) else [(False, False)]
        parts.append(_dt_cmp(a.index.dtype, b.index.dtype))
        d = all(p[0] for p in parts)
        return v, d, (not d) and all(p[0] or p[1] for p in parts)
    if isinstance(a, pd.Series) and isinstance(b, pd.Series):
        try:
            pd.testing.assert_series_equal(a, b, check_dtype=False, check_index_type=False, check_exact=False, rtol=RT,
                                           check_freq=False, check_flags=False, check_names=True)
            v = np.array_equal(_none_mask(a), _none_mask(b))
        except (AssertionError, ValueError, TypeError):
            v = False
        parts = [_dt_cmp(a.dtype, b.dtype), _dt_cmp(a.index.dtype, b.index.dtype)]
        d = all(p[0] for p in parts)
        return v, d, (not d) and all(p[0] or p[1] for p in parts)
    if isinstance(a, pd.Index) and isinstance(b, pd.Index):
        try:
            pd.testing.assert_index_equal(a, b, exact=False, check_exact=False, rtol=RT)
            v = np.array_equal(_none_mask(a), _none_mask(b))
        except (AssertionError, ValueError, TypeError):
            v = False
        ok, uo = _dt_cmp(a.dtype, b.dtype)
        return v, ok, uo
    if isinstance(a, np.ndarray) and isinstance(b, np.ndarray):
        if a.shape != b.shape:
            return False, True, False
        if a.dtype.kind in "biufc" and b.dtype.kind in "biufc":
            v = bool(np.allclose(a, b, rtol=RT, atol=0, equal_nan=True))
        elif a.dtype.kind == "M" and b.dtype.kind == "M":
            v = bool(np.array_equal(a.astype("datetime64[ns]"), b.astype("datetime64[ns]"), equal_nan=True))
        else:
            try:
                v = bool(np.array_equal(a, b))
            except Exception:
                v = repr(a) == repr(b)
        ok, uo = _dt_cmp(a.dtype, b.dtype)
        return v, ok, uo
    if isinstance(a, pd.Timestamp) and isinstance(b, pd.Timestamp):
        return bool(a == b), getattr(a, "unit", None) == getattr(b, "unit", None), getattr(a, "unit", None) != getattr(b, "unit", None)
    if isinstance(a, (float, np.floating)) and isinstance(b, (float, np.floating, int, np.integer)) or \
       isinstance(b, (float, np.floating)) and isinstance(a, (int, np.integer)):
        fa, fb = float(a), float(b)
        v = (math.isnan(fa) and math.isnan(fb)) or math.isclose(fa, fb, rel_tol=RT, abs_tol=0)
        return v, type(a) is type(b), False
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if type(a) is not type(b) or len(a) != len(b):
            return False, True, False
        return _combine([eq(x, y) for x, y in zip(a, b)]) if a else (True, True, False)
    if isinstance(a, dict) and isinstance(b, dict):
        if set(map(repr, a)) != set(map(repr, b)):
            return False, True, False
        kb = {repr(k): k for k in b}
        return _combine([eq(a[k], b[kb[repr(k)]]) for k in a]) if a else (True, True, False)
    if a is None or b is None:
        return a is b, True, False
    if type(a) is not type(b):
        try:
            return bool(a == b), False, False
        except Exception:
            return False, False, False
    if type(a).__eq__ is object.__eq__ and hasattr(a, "__dict__"):
        # objects without value equality (e.g. fitted sklearn estimators): compare their attributes
        try:
            return eq(vars(a), vars(b))
        except RecursionError:
            return repr(a) == repr(b), True, False
    try:
        r = a == b
        r = bool(r.all()) if hasattr(r, "all") else bool(r)
        return r, True, False
    except Exception:
        return repr(a) == repr(b), True, False


def load_call(out, label, slug, c):
    if c.get("raised"):
        return ("__raised__", c["raised"])
    if not c.get("pickled"):
        return ("__repr__", c.get("repr"))
    with open(os.path.join(out, "pickles", label, slug, f"{c['i']}.pkl"), "rb") as f:
        return pickle.load(f)


def compare_task(out, la, lb, ra, rb):
    slug = ra["task_id"].split("/")[-1]
    res = {"task_id": ra["task_id"], "status_a": ra["status"], "status_b": rb["status"]}
    if ra["status"] != "ok" or rb["status"] != "ok":
        return res
    ca, cb = ra["calls"], rb["calls"]
    res["tests_a"], res["tests_b"] = ra["tests"], rb["tests"]
    res["n_calls"] = [len(ca), len(cb)]
    res["new_raise"] = any(y.get("raised") and not (x.get("raised")) for x, y in zip(ca, cb)) or \
        any(y.get("raised") for y in cb[len(ca):])
    res["new_warning"] = any(set(map(tuple, y["warnings"])) - set(map(tuple, x["warnings"])) for x, y in zip(ca, cb)) or \
        any(y["warnings"] for y in cb[len(ca):])
    parts, detail = [], None
    for x, y in zip(ca, cb):
        if (x.get("raised") or y.get("raised")):
            parts.append((x.get("raised") == y.get("raised"), True, False)); continue
        try:
            p = eq(load_call(out, la, slug, x), load_call(out, lb, slug, y))
        except Exception as e:
            p = (False, True, False); detail = f"compare error {type(e).__name__}: {str(e)[:120]}"
        parts.append(p)
        if detail is None and not (p[0] and p[1]):
            detail = f"call {x['i']} in {x['test']}: value_equal={p[0]} dtype_equal={p[1]} unit_only={p[2]}"
    v, d, u = _combine(parts) if parts else (True, True, False)
    same_count = len(ca) == len(cb)
    res.update(value_equal=v and same_count, dtype_equal=d, unit_only=u and v and same_count,
               equal=v and d and same_count, detail=detail if same_count else f"call count {len(ca)} vs {len(cb)}")
    return res


def main(out, la, lb):
    A = {r["task_id"]: r for r in map(json.loads, open(os.path.join(out, f"{la}.jsonl")))}
    B = {r["task_id"]: r for r in map(json.loads, open(os.path.join(out, f"{lb}.jsonl")))}
    with open(os.path.join(out, f"cmp_{la}_vs_{lb}.jsonl"), "w") as f:
        for tid in A:
            if tid in B:
                f.write(json.dumps(compare_task(out, la, lb, A[tid], B[tid])) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:4])
