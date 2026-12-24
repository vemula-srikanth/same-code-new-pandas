"""H4 (PREREG_BCB.md): cause of every silently different solution on pandas 3.0.6, read from the code
(data/bcb_lab/h4_code_short.txt), the localised diffs (h4_explain_p306.txt), the normalised re-comparison and the
minimal reproductions (h4_verify_p306.txt, h4_repro2 output in results/RESULTS_BCB.md).
Also computes, POST HOC (not pre-registered), the shares once artefacts and representation-only cases are set aside,
with the same task-clustered bootstrap as score_bcb.py.  Usage: python3 h4_classify.py data/bcb_lab
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score_bcb as S

CAUSES = {
    "repr_datetime": ("Representation only: datetime unit ns->us/s (DS-1000 'datetime resolution'); values equal, in some "
                      "cases with text columns also turning into the new str dtype", "representation"),
    "vc_ties": ("value_counts orders tied counts differently (new); bar order / x tick labels change", "real"),
    "stack_zero": ("Stacked bar plots place zero-height segments on top of the stack instead of at 0 (new)", "real"),
    "pie_ylabel": ("Series.plot(kind='pie') no longer sets the y label to the series name (new)", "real"),
    "groupby_apply": ("groupby().apply() drops the grouping column (DS-1000 cause)", "real"),
    "str_missing": ("Default str dtype: missing text becomes NaN instead of None/pd.NA (DS-1000 'default string dtype')", "real"),
    "str_object_check": ("Default str dtype: `dtype == 'object'` is now False, so the code takes another branch "
                         "and fills a text column with numbers (DS-1000 'default string dtype')", "real"),
    "art_venv_path": ("Artefact: the solution returns the pyplot module, whose repr contains the venv path", "artefact"),
    "art_clock": ("Artefact: output depends on the wall clock (datetime.now); the two determinism runs were too close "
                  "in time to catch it", "artefact"),
    "art_set_order": ("Artefact: order of a Python set of strings differs between replays; not reproduced outside the "
                      "harness (identical order on 2.3.3 and 3.0.6)", "artefact"),
}

R = "repr_datetime"
LABELS = {
    "ref": {50: R, 85: R, 88: R, 109: "stack_zero", 120: R, 167: "stack_zero", 234: "art_venv_path", 294: "groupby_apply",
            298: R, 343: "pie_ylabel", 422: "str_missing", 462: "vc_ties", 503: R, 616: "stack_zero", 760: R,
            875: "str_missing", 942: R, 981: R, 1022: R, 1031: "vc_ties", 1046: R},
    "codestral22": {85: R, 88: R, 167: "stack_zero", 462: "vc_ties", 1022: R, 1031: "vc_ties", 1046: R, 1062: R},
    "dsc33": {88: R, 167: "stack_zero", 591: "art_clock", 875: "str_object_check", 1043: "art_set_order"},
    "llama8": {85: R, 167: "stack_zero", 462: "vc_ties", 591: "art_venv_path", 1031: "vc_ties", 1062: R},
    "phi4": {88: R, 167: "stack_zero", 294: "groupby_apply", 462: "vc_ties", 875: "str_missing", 1022: R, 1031: "vc_ties", 1046: R},
    "qc14": {167: "stack_zero", 462: "vc_ties", 981: R, 1031: "vc_ties", 1046: R, 1062: R},
    "qc32": {88: R, 110: R, 462: "vc_ties", 981: R, 1043: "art_set_order", 1046: R, 1062: R},
    "qc7": {106: R, 167: "stack_zero", 981: R, 1031: "vc_ties", 1062: R},
    "qwen3_14": {106: R, 110: R, 294: "groupby_apply", 981: R, 1046: R},
}


def main(d):
    out = os.path.join(d, "replay_bcb")
    sc = json.load(open(os.path.join(d, "score_bcb_p306.txt")))
    arms = {"ref": sc["reference"], **sc["models"]}
    # every silently different case labelled exactly once
    for lab, a in arms.items():
        got = sorted(int(t.split("/")[1]) for t in a["silent_tasks"])
        assert got == sorted(LABELS[lab]), (lab, got, sorted(LABELS[lab]))
    res = {"by_cause": {}, "posthoc": {}}
    for c, (desc, kind) in CAUSES.items():
        ref_n = sum(v == c for v in LABELS["ref"].values())
        mod = {m: sum(v == c for v in LABELS[m].values()) for m in LABELS if m != "ref"}
        res["by_cause"][c] = {"kind": kind, "desc": desc, "reference": ref_n, "models": sum(mod.values()),
                              "models_by": {m: n for m, n in mod.items() if n}}
    kind = lambda lab, tid: CAUSES[LABELS[lab][int(tid.split("/")[1])]][1]
    # post hoc shares with the score_bcb bootstrap
    for scope, labs in (("reference", ["ref"]), ("models_pooled", [m for m in LABELS if m != "ref"])):
        by = {}
        for lab in labs:
            rows, _, _ = S.arm(out, lab, "p306")
            for t, r in rows.items():
                r = dict(r, kind=kind(lab, t) if r["class"] == "silently-different" else None)
                by.setdefault(t, []).append(r)
        n = sum(len(v) for v in by.values())
        for name, pred in (("silent_as_scored", lambda r: r["class"] == "silently-different"),
                           ("silent_excluding_artefacts", lambda r: r["kind"] in ("real", "representation")),
                           ("value_changing_real_only", lambda r: r["kind"] == "real")):
            k = sum(pred(r) for v in by.values() for r in v)
            s, ci = S.share_ci(by, pred)
            res["posthoc"].setdefault(scope, {})[name] = {"k": k, "n": n, "share": s, "ci95": ci}
        und = sum(1 for v in by.values() for r in v if r["kind"] == "real" and not r["detected"])
        res["posthoc"][scope]["real_undetected"] = und
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
