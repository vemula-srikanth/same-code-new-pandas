"""Score the project 13 model arm as pre-registered (PREREG_MODEL_ARM.md).

Usage: python -I score_models.py DATA.jsonl OUT_DIR TARGET MODEL_LABELS(comma-separated)
Needs, in OUT_DIR: ref_b1, ref_b2, <m>_b1, <m>_b2, <m>_<TARGET> replays and the compare files
cmp_ref_b1_vs_ref_b2, cmp_ref_b1_vs_ref_<TARGET>, cmp_ref_b1_vs_<m>_b1, cmp_<m>_b1_vs_<m>_b2, cmp_<m>_b1_vs_<m>_<TARGET>,
cmp_ref_b1_vs_<m>_<TARGET> (benchmark pass on target, secondary).
"""
import collections, json, os, random, sys

PRI = ["silently-different", "different-with-warning", "error", "incomparable", "warning-only", "same"]
WARN = ("builtins.FutureWarning", "builtins.DeprecationWarning", "builtins.PendingDeprecationWarning")


def main(data, out, target, labels):
    models = labels.split(",")
    tasks = {t["metadata"]["problem_id"]: t for t in map(json.loads, open(data)) if t["metadata"]["library"] == "Pandas"}
    rd = lambda lab: {(r["problem_id"], r["case"]): r for r in map(json.loads, open(os.path.join(out, f"{lab}.jsonl")))}
    cm = lambda a, b: {(r["problem_id"], r["case"]): r for r in map(json.loads, open(os.path.join(out, f"cmp_{a}_vs_{b}.jsonl")))}
    rb1, rdet = rd("ref_b1"), cm("ref_b1", "ref_b2")
    ref_cases = collections.defaultdict(list)          # pilot eligibility, recomputed on this platform
    for k, r in rb1.items():
        if r.get("status") == "ok" and rdet.get(k, {}).get("equal") is True:
            ref_cases[k[0]].append(k[1])

    def classify(lab, correct_vs_ref):
        b1, b2, tg = rd(f"{lab}_b1"), rd(f"{lab}_b2"), rd(f"{lab}_{target}")
        det, cmp = cm(f"{lab}_b1", f"{lab}_b2"), cm(f"{lab}_b1", f"{lab}_{target}")
        corr = cm("ref_b1", f"{lab}_b1") if correct_vs_ref else None
        passt = cm("ref_b1", f"{lab}_{target}") if correct_vs_ref else None
        res, inel = {}, collections.Counter()
        for pid, cases in ref_cases.items():
            if any((pid, 0) in d for d in (b1,)) and b1.get((pid, 0), {}).get("status") in ("screened", "no_code", "crash", "timeout"):
                inel[b1[(pid, 0)]["status"]] += 1; continue
            if not all(b1.get((pid, c), {}).get("status") == "ok" for c in cases):
                inel["baseline_error"] += 1; continue
            if not all(det.get((pid, c), {}).get("equal") is True for c in cases):
                inel["nondeterministic"] += 1; continue
            if corr is not None and not all(corr.get((pid, c), {}).get("equal") is True for c in cases):
                inel["wrong_on_baseline"] += 1; continue
            best, unit_only = None, True
            for c in cases:
                t = tg.get((pid, c))
                if t is None or t.get("status") != "ok":
                    cls = "error"
                else:
                    bw = {tuple(w) for w in b1[(pid, c)].get("warnings", [])}
                    new = [w for w in t.get("warnings", []) if tuple(w) not in bw and (w[0].startswith("pandas.") or w[0] in WARN)]
                    r = cmp.get((pid, c), {})
                    if r.get("equal") is None:
                        cls = "incomparable"
                    elif r["equal"]:
                        cls = "warning-only" if new else "same"
                    else:
                        cls = "different-with-warning" if new else "silently-different"
                        if cls == "silently-different" and not r.get("equal_unit_ns"):
                            unit_only = False
                if best is None or PRI.index(cls) < PRI.index(best):
                    best = cls
            pass_t = all(passt.get((pid, c), {}).get("equal") is True for c in cases) if passt is not None else None
            res[pid] = dict(cls=best, unit_only=(best == "silently-different" and unit_only), pass_target=pass_t)
        return res, inel

    ref, ref_inel = classify("ref", False)
    per = {m: classify(m, True) for m in models}
    groups = collections.defaultdict(list)
    for pid in ref_cases:
        groups[tasks[pid]["metadata"]["perturbation_origin_id"]].append(pid)
    gl = list(groups.values())

    def boot(stat):
        rng = random.Random(0); d = []
        for _ in range(2000):
            s = [p for g in (rng.choice(gl) for _ in gl) for p in g]
            v = stat(s)
            if v is not None:
                d.append(v)
        d.sort()
        return [round(d[int(0.025 * len(d))], 4), round(d[int(0.975 * len(d)) - 1], 4)] if d else None

    def share(pairs, conservative=False):
        n = len(pairs)
        k = sum(1 for p in pairs if p["cls"] == "silently-different" and not (conservative and p["unit_only"]))
        return k / n if n else None

    summary = {"target": target, "reference_on_lab": {
        "eligible_tasks": len(ref), "classes": dict(collections.Counter(v["cls"] for v in ref.values())),
        "silent_tasks": sorted(p for p, v in ref.items() if v["cls"] == "silently-different")}, "models": {}}
    for m, (res, inel) in per.items():
        pairs = list(res.values())
        summary["models"][m] = {
            "eligible": len(res), "ineligible": dict(inel), "classes": dict(collections.Counter(p["cls"] for p in pairs)),
            "silent_share": round(share(pairs), 4) if pairs else None,
            "silent_ci95": boot(lambda s, res=res: share([res[p] for p in s if p in res])),
            "silent_share_conservative": round(share(pairs, True), 4) if pairs else None,
            "pass_rate_target_among_eligible": round(sum(p["pass_target"] for p in pairs) / len(pairs), 4) if pairs else None,
            "diff_vs_reference_paired": round((sum(res[p]["cls"] == "silently-different" for p in res if p in ref)
                                               - sum(ref[p]["cls"] == "silently-different" for p in res if p in ref))
                                              / max(1, sum(1 for p in res if p in ref)), 4),
            "silent_tasks": sorted(p for p, v in res.items() if v["cls"] == "silently-different"),
            "silent_not_silent_for_reference": sorted(p for p, v in res.items() if v["cls"] == "silently-different"
                                                      and ref.get(p, {}).get("cls") != "silently-different")}

    def pooled(s, conservative=False):
        pairs = [per[m][0][p] for m in models for p in s if p in per[m][0]]
        return share(pairs, conservative)
    allp = list(ref_cases)
    summary["pooled"] = {"eligible_pairs": sum(len(per[m][0]) for m in models),
                         "silent_pairs": sum(v["cls"] == "silently-different" for m in models for v in per[m][0].values()),
                         "silent_share": round(pooled(allp), 4), "silent_ci95": boot(pooled),
                         "silent_share_conservative": round(pooled(allp, True), 4),
                         "silent_ci95_conservative": boot(lambda s: pooled(s, True))}
    ci = summary["pooled"]["silent_ci95"]
    summary["H1_met"] = bool(summary["pooled"]["silent_share"] >= 0.03 and ci and ci[0] > 0)
    json.dump(summary, open(os.path.join(out, f"score_models_{target}.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:5])
