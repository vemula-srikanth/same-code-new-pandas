"""Replay DS-1000 pandas reference solutions in the current environment.

Usage: python -I replay.py DATA.jsonl OUT_DIR LABEL
Writes OUT_DIR/LABEL.jsonl (one row per task/test case) and OUT_DIR/pickles/LABEL/<pid>_<case>.pkl.
Each task runs in its own subprocess (fresh interpreter) with a 60 s timeout.
"""
import json, os, subprocess, sys, time

CHILD = r'''
import json, pickle, random, sys, warnings, traceback
import numpy as np
task = json.loads(sys.stdin.read())
pid = task["metadata"]["problem_id"]
out_pkl = sys.argv[1]
ns = {}
exec(task["code_context"], ns)
rows = []
for case in range(1, task["metadata"]["test_case_cnt"] + 1):
    row = {"problem_id": pid, "case": case}
    seed = 1000 * pid + case
    try:
        random.seed(seed); np.random.seed(seed)
        test_input, _expected = ns["generate_test_case"](case)
    except Exception as e:
        row.update(status="input_error", error=type(e).__name__, msg=str(e)[:300]); rows.append(row); continue
    code = ns["exec_context"].replace("[insert]", task["reference_code"])
    env = {"test_input": test_input}
    with warnings.catch_warnings(record=True) as ws:
        warnings.simplefilter("always")
        try:
            exec(code, env)
            status, err = "ok", None
        except Exception as e:
            status, err = "error", (type(e).__module__ + "." + type(e).__name__, str(e)[:300])
    row["warnings"] = sorted({(w.category.__module__ + "." + w.category.__name__, str(w.message)[:200]) for w in ws})
    row["status"] = status
    if err: row["error"], row["msg"] = err
    if status == "ok":
        try:
            with open(f"{out_pkl}/{pid}_{case}.pkl", "wb") as f:
                pickle.dump(env.get("result"), f)
            row["pickled"] = True
        except Exception as e:
            row["pickled"] = False; row["pickle_error"] = type(e).__name__
    rows.append(row)
print(json.dumps(rows))
'''

def main(data, out, label):
    tasks = [json.loads(l) for l in open(data)]
    tasks = [t for t in tasks if t["metadata"]["library"] == "Pandas"]
    pk = os.path.abspath(os.path.join(out, "pickles", label)); os.makedirs(pk, exist_ok=True)
    t0 = time.time()
    with open(os.path.join(out, f"{label}.jsonl"), "w") as fo:
        for i, t in enumerate(tasks):
            pid = t["metadata"]["problem_id"]
            try:
                p = subprocess.run([sys.executable, "-I", "-c", CHILD, pk], input=json.dumps(t),
                                   capture_output=True, text=True, timeout=60, cwd=pk)
                rows = json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 and p.stdout.strip() else \
                    [{"problem_id": pid, "case": 0, "status": "crash", "msg": p.stderr[-300:]}]
            except subprocess.TimeoutExpired:
                rows = [{"problem_id": pid, "case": 0, "status": "timeout"}]
            for r in rows:
                r["label"] = label; fo.write(json.dumps(r) + "\n")
            if i % 50 == 0:
                print(f"{label}: {i}/{len(tasks)} tasks, {time.time()-t0:.0f}s", flush=True)
    print(f"{label}: done {len(tasks)} tasks in {time.time()-t0:.0f}s", flush=True)

if __name__ == "__main__":
    main(*sys.argv[1:4])
