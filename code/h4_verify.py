"""H4 support (PREREG_BCB.md), read-only.
  check  OUT SCORE TARGET : re-compare every silently different case after normalising two things that are not
                            pandas behaviour: datetime text inside plot data (trailing fractional zeros) and venv paths
                            inside repr strings; print per case whether it is then equal; print details for 106/167/1043.
  repro                   : minimal reproductions of each candidate cause; run once per venv and compare the output.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd

DT = re.compile(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(\.\d*)?")
VENV = re.compile(r"/venvs/bcb\d+/")


def _dt(m):
    frac = (m.group(2) or ".").rstrip("0")
    return m.group(1) + ("" if frac == "." else frac)


def norm(o):
    import matplotlib.axes, matplotlib.figure
    import compare_bcb as C
    if isinstance(o, (matplotlib.axes.Axes, matplotlib.figure.Figure)):
        return norm(C._mpl_fp(o))
    if isinstance(o, str):
        return DT.sub(_dt, VENV.sub("/venvs/X/", o))
    if isinstance(o, (list, tuple)):
        return type(o)(norm(x) for x in o)
    if isinstance(o, dict):
        return {k: norm(v) for k, v in o.items()}
    return o


def check(out, score, target):
    import compare_bcb as C
    sc = json.load(open(score))
    arms = [("ref", sc["reference"])] + list(sc["models"].items())
    for lab, a in arms:
        if not a["silent_tasks"]:
            continue
        A = {r["task_id"]: r for r in map(json.loads, open(os.path.join(out, f"{lab}_b1.jsonl")))}
        B = {r["task_id"]: r for r in map(json.loads, open(os.path.join(out, f"{lab}_{target}.jsonl")))}
        for tid in a["silent_tasks"]:
            slug = tid.split("/")[-1]
            ra, rb = A[tid], B[tid]
            vals, dts, extra = [], [], []
            for x, y in zip(ra["calls"], rb["calls"]):
                if x.get("raised") or y.get("raised"):
                    vals.append(x.get("raised") == y.get("raised")); continue
                xa, yb = C.load_call(out, f"{lab}_b1", slug, x), C.load_call(out, f"{lab}_{target}", slug, y)
                v, d, u = C.eq(norm(xa), norm(yb))
                vals.append(v); dts.append(d or u)
                if not v and slug in ("106", "167", "1043") and len(extra) < 2:
                    fa, fb = norm(xa), norm(yb)
                    extra.append(f"call {x['i']}: {fa!r:.1500} || {fb!r:.1500}")
            print(f"{lab} {tid} value_equal_after_norm={all(vals)} dtype_or_unit_only={all(dts)} calls={len(vals)}")
            for e in extra:
                print("   ", e)


def repro():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    print("pandas", pd.__version__)
    s = pd.Series(list("bacabcdd"))
    print("1 value_counts ties:", s.value_counts().index.tolist(), "| object dtype:", s.astype(object).value_counts().index.tolist())
    df = pd.DataFrame({"x": [2, 0], "y": [0, 2]}, index=["s1", "s2"])
    ax = df.plot(kind="bar", stacked=True)
    print("2 stacked bar patches (x,y,w,h):", [tuple(round(v, 2) for v in (p.get_x(), p.get_y(), p.get_width(), p.get_height())) for p in ax.patches])
    plt.close("all")
    ax = pd.Series([3, 1], index=["a", "b"], name="count").plot(kind="pie")
    print("3 pie ylabel:", repr(ax.get_ylabel()))
    plt.close("all")
    g = pd.DataFrame({"id": [1, 1, 2], "v": [1.0, 2.0, 3.0]})
    print("4 groupby.apply columns:", list(g.groupby("id").apply(lambda t: t).columns))
    d = pd.DataFrame([["John", 1.0], [None, None]], columns=["Name", "Age"])
    print("5 text column:", d["Name"].dtype, "| missing:", repr(d["Name"].iloc[1]), "| dtype == 'object':", d["Name"].dtype == "object")
    print("6 to_datetime unit:", pd.to_datetime(pd.Series(["2021-01-01"])).dtype, "| date_range:", pd.date_range("2021-01-01", periods=2).dtype,
          "| from datetime list:", pd.Series([__import__("datetime").datetime(2021, 1, 1)]).dtype)
    y = pd.Series(["one", None], dtype=object)
    print("7 Series of str with None, default construction:", pd.Series(["one", None]).dtype, repr(pd.Series(["one", None]).iloc[1]))


if __name__ == "__main__":
    if sys.argv[1] == "check":
        check(*sys.argv[2:5])
    else:
        repro()
