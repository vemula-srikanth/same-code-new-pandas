"""Score the BigCodeBench arm (PREREG_BCB.md). Usage: python score_bcb.py OUT_DIR TARGET LABELS_CSV
TARGET is p306 or p312. LABELS_CSV lists model labels; the reference label is 'ref'. Prints JSON."""
import json, os, random, sys

CLASSES = ["error", "silently-different", "different-with-warning", "warning-only", "same"]


def load(path):
    return {r["task_id"]: r for r in map(json.loads, open(path))} if os.path.exists(path) else {}


def all_pass(r):
    return r.get("status") == "ok" and r.get("tests") and all(v == "pass" for v in r["tests"].values())


def classify(c):
    if c["status_b"] != "ok" or c.get("new_raise"):
        return "error"
    diff = not c["equal"]
    if diff and not c["new_warning"]:
        return "silently-different"
    if diff:
        return "different-with-warning"
    return "warning-only" if c["new_warning"] else "same"


def arm(out, lab, target):
    b1 = load(os.path.join(out, f"{lab}_b1.jsonl"))
    det = load(os.path.join(out, f"cmp_{lab}_b1_vs_{lab}_b2.jsonl"))
    cmp_t = load(os.path.join(out, f"cmp_{lab}_b1_vs_{lab}_{target}.jsonl"))
    tgt = load(os.path.join(out, f"{lab}_{target}.jsonl"))
    rows, inel = {}, {}
    for tid, r in b1.items():
        why = None
        if r["status"] == "screened": why = "screened"
        elif r["status"] == "missing": why = "missing"
        elif not all_pass(r): why = "fails_on_baseline"
        elif not det.get(tid, {}).get("equal") or det[tid].get("tests_a") != det[tid].get("tests_b"): why = "nondeterministic"
        if why:
            inel[why] = inel.get(why, 0) + 1; continue
        c = cmp_t.get(tid)
        if c is None:
            inel["no_target_run"] = inel.get("no_target_run", 0) + 1; continue
        k = classify(c)
        rows[tid] = {"class": k,
                     "resolution_only": k == "silently-different" and c.get("unit_only", False),
                     "detected": (k == "silently-different" and not all_pass(tgt.get(tid, {}))),
                     "detail": c.get("detail")}
    pass_b1 = sum(all_pass(r) for r in b1.values()); pass_t = sum(all_pass(r) for r in tgt.values())
    return rows, inel, {"pass_baseline": pass_b1, "pass_target": pass_t, "n": len(b1)}


def share_ci(task_rows, pred, draws=2000, seed=0):
    """task_rows: {task_id: [row, ...]} (one row per arm on that task). Bootstrap over tasks."""
    tids = sorted(task_rows)
    def stat(ts):
        n = sum(len(task_rows[t]) for t in ts); k = sum(pred(r) for t in ts for r in task_rows[t])
        return k / n if n else float("nan")
    rng = random.Random(seed)
    est = stat(tids)
    bs = sorted(stat([rng.choice(tids) for _ in tids]) for _ in range(draws)) if tids else []
    ci = [round(bs[int(0.025 * draws)], 4), round(bs[int(0.975 * draws) - 1], 4)] if bs else [None, None]
    return round(est, 4), ci


def summary(rows, inel, extra):
    by = {t: [r] for t, r in rows.items()}
    silent = lambda r: r["class"] == "silently-different"
    silent_nr = lambda r: r["class"] == "silently-different" and not r["resolution_only"]
    s, ci = share_ci(by, silent); s2, ci2 = share_ci(by, silent_nr)
    sil = [t for t, r in rows.items() if silent(r)]
    return {"eligible": len(rows), "ineligible": inel, **extra,
            "classes": {k: sum(r["class"] == k for r in rows.values()) for k in CLASSES},
            "silent_share": s, "silent_ci95": ci, "silent_share_excl_resolution": s2, "silent_ci95_excl_resolution": ci2,
            "silent_tasks": sorted(sil, key=lambda x: int(x.split("/")[-1])),
            "silent_undetected": sorted([t for t in sil if not rows[t]["detected"]], key=lambda x: int(x.split("/")[-1])),
            "details": {t: rows[t]["detail"] for t in sil}}


def main(out, target, labels):
    res = {"target": target}
    ref_rows, ref_inel, ref_extra = arm(out, "ref", target)
    res["reference"] = summary(ref_rows, ref_inel, ref_extra)
    r = res["reference"]
    res["H1_met"] = r["silent_share"] >= 0.03 and (r["silent_ci95"][0] or 0) > 0
    pooled, res["models"] = {}, {}
    for lab in [l for l in labels.split(",") if l]:
        rows, inel, extra = arm(out, lab, target)
        res["models"][lab] = summary(rows, inel, extra)
        res["models"][lab]["silent_not_silent_for_reference"] = [t for t in res["models"][lab]["silent_tasks"] if t not in r["silent_tasks"]]
        for t, row in rows.items():
            pooled.setdefault(t, []).append(row)
    if pooled:
        s, ci = share_ci(pooled, lambda x: x["class"] == "silently-different")
        s2, ci2 = share_ci(pooled, lambda x: x["class"] == "silently-different" and not x["resolution_only"])
        allsil = [x for v in pooled.values() for x in v if x["class"] == "silently-different"]
        res["pooled"] = {"eligible_pairs": sum(len(v) for v in pooled.values()), "silent_pairs": len(allsil),
                         "silent_share": s, "silent_ci95": ci, "silent_share_excl_resolution": s2, "silent_ci95_excl_resolution": ci2,
                         "undetected_share_of_silent": round(sum(not x["detected"] for x in allsil) / len(allsil), 4) if allsil else None}
        res["H2_met"] = s >= 0.03 and (ci[0] or 0) > 0
    ref_sil = [t for t in r["silent_tasks"]]
    res["H3_reference_undetected_share"] = round(len(r["silent_undetected"]) / len(ref_sil), 4) if ref_sil else None
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
