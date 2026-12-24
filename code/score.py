"""Score project 13 pilot as pre-registered. Usage: python -I score.py DATA.jsonl RESULTS_DIR TARGET_LABEL"""
import json, os, random, sys, collections

PANDAS_WARN_CATS = ("builtins.FutureWarning", "builtins.DeprecationWarning", "builtins.PendingDeprecationWarning")

def is_pandas_warning(cat):
    return cat.startswith("pandas.") or cat in PANDAS_WARN_CATS

def main(data, res, target):
    tasks = {t["metadata"]["problem_id"]: t for t in map(json.loads, open(data)) if t["metadata"]["library"] == "Pandas"}
    rd = lambda lab: {(r["problem_id"], r["case"]): r for r in map(json.loads, open(os.path.join(res, f"{lab}.jsonl")))}
    b1, tg = rd("base1"), rd(target)
    det = {(r["problem_id"], r["case"]): r["equal"] for r in map(json.loads, open(os.path.join(res, "cmp_base1_vs_base2.jsonl")))}
    cmp = {(r["problem_id"], r["case"]): r for r in map(json.loads, open(os.path.join(res, f"cmp_base1_vs_{target}.jsonl")))}
    cases = {}
    excl = collections.Counter()
    for k, b in b1.items():
        if b.get("status") != "ok":
            excl["baseline_not_ok"] += 1; continue
        if det.get(k) is not True:
            excl["nondeterministic_or_incomparable_baseline"] += 1; continue
        t = tg.get(k)
        if t is None or t.get("status") != "ok":
            cls = "error"
        else:
            bw = {tuple(w) for w in b.get("warnings", [])}
            new = [w for w in t.get("warnings", []) if tuple(w) not in bw and is_pandas_warning(w[0])]
            c = cmp.get(k, {})
            if c.get("equal") is None:
                cls = "incomparable"
            elif c["equal"]:
                cls = "warning-only" if new else "same"
            else:
                cls = "different-with-warning" if new else "silently-different"
        cases[k] = cls
    # tasks whose test inputs could not be built on the baseline are excluded too (counted above per case)
    pri = ["silently-different", "different-with-warning", "error", "incomparable", "warning-only", "same"]
    task_cls = {}
    for (pid, case), cls in cases.items():
        cur = task_cls.get(pid)
        if cur is None or pri.index(cls) < pri.index(cur):
            task_cls[pid] = cls
    n = len(task_cls)
    cnt = collections.Counter(task_cls.values())
    share = cnt["silently-different"] / n
    # bootstrap over perturbation_origin_id groups
    groups = collections.defaultdict(list)
    for pid in task_cls:
        groups[tasks[pid]["metadata"]["perturbation_origin_id"]].append(pid)
    gl = list(groups.values()); rng = random.Random(0); draws = []
    for _ in range(2000):
        s = [pid for g in (rng.choice(gl) for _ in gl) for pid in g]
        draws.append(sum(task_cls[p] == "silently-different" for p in s) / len(s))
    draws.sort()
    out = {"target": target, "eligible_tasks": n, "eligible_cases": len(cases), "excluded_cases": dict(excl),
           "case_classes": dict(collections.Counter(cases.values())), "task_classes": dict(cnt),
           "silent_task_share": round(share, 4), "silent_ci95": [round(draws[49], 4), round(draws[1949], 4)],
           "n_origin_groups": len(gl),
           "silent_tasks": sorted(p for p, c in task_cls.items() if c == "silently-different"),
           "silent_cases": sorted([list(k) for k, c in cases.items() if c == "silently-different"])}
    json.dump(out, open(os.path.join(res, f"score_{target}.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "silent_cases"}, indent=1))

if __name__ == "__main__":
    main(*sys.argv[1:4])
