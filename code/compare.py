"""Compare pickled results of two replays using each task's own exec_test, run in the TARGET environment.

Usage: python -I compare.py DATA.jsonl OUT_DIR BASE_LABEL TARGET_LABEL
Writes OUT_DIR/cmp_<BASE>_vs_<TARGET>.jsonl with, per (task, case) where both runs are ok:
  equal: True/False/None (None = could not load/compare), detail, dtype_diff (secondary).
"""
import json, os, pickle, sys, warnings

def dtypes_of(x):
    try:
        import pandas as pd
        if isinstance(x, pd.DataFrame): return [str(t) for t in x.dtypes] + [str(x.index.dtype)]
        if isinstance(x, pd.Series): return [str(x.dtype), str(x.index.dtype)]
        if isinstance(x, pd.Index): return [str(x.dtype)]
    except Exception:
        pass
    return None

def _is_str(dt):
    import pandas as pd
    return isinstance(dt, pd.StringDtype) or str(dt) == "str"

def _norm_index(ix):
    import pandas as pd
    if isinstance(ix, pd.MultiIndex):
        return ix.set_levels([lv.astype(object) if _is_str(lv.dtype) else lv for lv in ix.levels])
    return ix.astype(object) if _is_str(ix.dtype) else ix

def normalise(x):
    """Map pandas-3 default string dtype back to object (values unchanged), so only value changes count."""
    import pandas as pd
    if isinstance(x, (tuple, list)):
        return type(x)(normalise(i) for i in x)
    try:
        if isinstance(x, pd.DataFrame):
            x = x.copy()
            for c in range(x.shape[1]):
                if _is_str(x.dtypes.iloc[c]):
                    x.isetitem(c, x.iloc[:, c].astype(object))
            x.columns = _norm_index(x.columns); x.index = _norm_index(x.index); return x
        if isinstance(x, pd.Series):
            x = x.astype(object) if _is_str(x.dtype) else x.copy()
            x.index = _norm_index(x.index); return x
        if isinstance(x, pd.Index):
            return _norm_index(x)
    except Exception:
        pass
    return x

def _unit_ns(x):
    """Model-arm sensitivity only: cast datetime64 of any resolution to ns (instants unchanged)."""
    import pandas as pd
    def ix(i):
        if isinstance(i, pd.MultiIndex):
            return i.set_levels([ix(l) for l in i.levels])
        return i.astype("datetime64[ns]") if str(i.dtype).startswith("datetime64[") else i
    if isinstance(x, (tuple, list)):
        return type(x)(_unit_ns(i) for i in x)
    try:
        if isinstance(x, pd.DataFrame):
            x = x.copy()
            for c in range(x.shape[1]):
                if str(x.dtypes.iloc[c]).startswith("datetime64["):
                    x.isetitem(c, x.iloc[:, c].astype("datetime64[ns]"))
            x.index = ix(x.index); x.columns = ix(x.columns); return x
        if isinstance(x, pd.Series):
            x = x.astype("datetime64[ns]") if str(x.dtype).startswith("datetime64[") else x.copy()
            x.index = ix(x.index); return x
        if isinstance(x, pd.Index):
            return ix(x)
    except Exception:
        pass
    return x

def main(data, out, base, target):
    warnings.simplefilter("ignore")
    tasks = {t["metadata"]["problem_id"]: t for t in map(json.loads, open(data)) if t["metadata"]["library"] == "Pandas"}
    rb = {(r["problem_id"], r["case"]): r for r in map(json.loads, open(os.path.join(out, f"{base}.jsonl")))}
    rt = {(r["problem_id"], r["case"]): r for r in map(json.loads, open(os.path.join(out, f"{target}.jsonl")))}
    ctx = {}
    with open(os.path.join(out, f"cmp_{base}_vs_{target}.jsonl"), "w") as fo:
        for k, b in sorted(rb.items()):
            t = rt.get(k)
            if not t or b.get("status") != "ok" or t.get("status") != "ok":
                continue
            row = {"problem_id": k[0], "case": k[1]}
            try:
                with open(os.path.join(out, "pickles", base, f"{k[0]}_{k[1]}.pkl"), "rb") as f: xb = pickle.load(f)
                with open(os.path.join(out, "pickles", target, f"{k[0]}_{k[1]}.pkl"), "rb") as f: xt = pickle.load(f)
            except Exception as e:
                row.update(equal=None, detail="load:" + type(e).__name__); fo.write(json.dumps(row) + "\n"); continue
            if k[0] not in ctx:
                ns = {}; exec(tasks[k[0]]["code_context"], ns); ctx[k[0]] = ns
            try:
                v = ctx[k[0]]["exec_test"](normalise(xt), normalise(xb))
                row.update(equal=bool(v), detail="exec_test returned %r" % (v,))
            except Exception as e:
                row.update(equal=False, detail="exec_test raised " + type(e).__name__)
            if row["equal"] is False:
                try:
                    row["equal_unit_ns"] = bool(ctx[k[0]]["exec_test"](_unit_ns(normalise(xt)), _unit_ns(normalise(xb))))
                except Exception:
                    row["equal_unit_ns"] = False
            db, dt = dtypes_of(xb), dtypes_of(xt)
            row["dtype_diff"] = (db != dt) if (db is not None and dt is not None) else None
            fo.write(json.dumps(row) + "\n")

if __name__ == "__main__":
    main(*sys.argv[1:5])
