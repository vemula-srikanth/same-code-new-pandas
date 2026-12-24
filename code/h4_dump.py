"""H4 support (PREREG_BCB.md): for every silently different solution on a target, print the first differing call's
value on the baseline (b1) and on the target, so the cause can be read. Run in the target venv.

Usage: python -I h4_dump.py OUT_DIR SCORE_JSON TARGET > dump.txt
"""
import json, os, pickle, sys
import numpy as np
import pandas as pd

pd.set_option("display.width", 160); pd.set_option("display.max_columns", 12); pd.set_option("display.max_rows", 8)


def show(v):
    try:
        if isinstance(v, (pd.DataFrame, pd.Series, pd.Index)):
            d = v.dtypes.to_dict() if isinstance(v, pd.DataFrame) else v.dtype
            return f"{type(v).__name__} shape={getattr(v, 'shape', None)} dtypes={d}\n{repr(v)[:700]}"
        if isinstance(v, np.ndarray):
            return f"ndarray dtype={v.dtype} shape={v.shape}\n{repr(v)[:500]}"
        if isinstance(v, tuple):
            return "tuple(\n" + "\n---\n".join(show(x) for x in v) + "\n)"
        return f"{type(v).__name__}: {repr(v)[:600]}"
    except Exception as e:
        return f"<unshowable {type(v).__name__}: {e}>"


def load(out, label, slug, i):
    p = os.path.join(out, "pickles", label, slug, f"{i}.pkl")
    try:
        with open(p, "rb") as f:
            return pickle.load(f)
    except Exception as e:
        return f"<no pickle: {type(e).__name__}>"


def main(out, score, target):
    s = json.load(open(score))
    arms = [("ref", s["reference"])] + list(s["models"].items())
    for lab, a in arms:
        for tid in a["silent_tasks"]:
            slug = tid.split("/")[-1]
            det = a["details"][tid]
            i = int(det.split()[1])
            print(f"===== {lab} {tid} | {det} | undetected={tid in a['silent_undetected']}")
            print("--- baseline (2.3.3):"); print(show(load(out, f"{lab}_b1", slug, i)))
            print(f"--- target ({target}):"); print(show(load(out, f"{lab}_{target}", slug, i)))


if __name__ == "__main__":
    main(*sys.argv[1:4])
