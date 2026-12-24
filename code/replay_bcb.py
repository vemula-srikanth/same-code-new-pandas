"""Replay BigCodeBench solutions (reference or one model) in the current environment, recording every task_func call.

Usage: python -I replay_bcb.py TASKS.jsonl OUT_DIR LABEL [GEN.jsonl]
Without GEN, the reference (code_prompt + canonical_solution) is replayed. Writes OUT_DIR/LABEL.jsonl (one row per task)
and pickles of return values to OUT_DIR/pickles/LABEL/<task>/<call>.pkl. Each task runs in a fresh subprocess, in a
scratch directory, with a scrubbed environment and a 120 s timeout (PREREG_BCB.md).
"""
import json, os, re, shutil, subprocess, sys, tempfile, time

SCREEN = re.compile(r"os\.system|subprocess|shutil|os\.remove|os\.rmdir|os\.unlink|requests|urllib|socket|__import__|\beval\(|\bexec\(")

CHILD = r'''
import json, pickle, random, sys, warnings, unittest, traceback
import numpy as np
task = json.loads(sys.stdin.read())
pk = sys.argv[1]
out = {"task_id": task["task_id"]}
ns = {"__name__": "__bcb_solution__"}
try:
    exec(compile(task["solution"], "solution.py", "exec"), ns)
except BaseException as e:
    out.update(status="load_error", error=type(e).__module__ + "." + type(e).__name__, msg=str(e)[:300])
    print(json.dumps(out)); sys.exit(0)
fn = ns.get(task["entry_point"])
if not callable(fn):
    out.update(status="no_entry"); print(json.dumps(out)); sys.exit(0)
calls, current = [], [None]
def wrapped(*a, **k):
    rec = {"test": current[0], "i": len(calls)}
    err = None
    with warnings.catch_warnings(record=True) as ws:
        warnings.simplefilter("always")
        try:
            v = fn(*a, **k)
        except BaseException as e:
            err, v = e, None
    rec["raised"] = (type(err).__module__ + "." + type(err).__name__) if err is not None else None
    rec["warnings"] = sorted({(w.category.__module__ + "." + w.category.__name__, str(w.message)[:120]) for w in ws})
    if err is None:
        try:
            with open(f"{pk}/{rec['i']}.pkl", "wb") as f:
                pickle.dump(v, f)
            rec["pickled"] = True
        except Exception as pe:
            rec["pickled"] = False; rec["repr"] = repr(v)[:2000]
    calls.append(rec)
    if err is not None:
        raise err
    return v
ns[task["entry_point"]] = wrapped
try:
    exec(compile(task["test"], "test.py", "exec"), ns)
    tc = ns["TestCases"]
except BaseException as e:
    out.update(status="test_load_error", error=type(e).__name__, msg=str(e)[:300]); print(json.dumps(out)); sys.exit(0)
tests = {}
try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None
for t in unittest.TestLoader().loadTestsFromTestCase(tc):
    name = t._testMethodName
    current[0] = name
    random.seed(0); np.random.seed(0)
    r = unittest.TestResult()
    t.run(r)
    tests[name] = "error" if r.errors else "fail" if r.failures else "skip" if r.skipped else "pass"
    if plt is not None:
        plt.close("all")
out.update(status="ok", tests=tests, calls=calls)
print(json.dumps(out))
'''


def solutions(tasks, gen):
    if gen is None:
        return {t["task_id"]: (t["code_prompt"] + t["canonical_solution"], False) for t in tasks}
    g = {r["task_id"]: r for r in map(json.loads, open(gen))}
    return {tid: (r["code"], bool(SCREEN.search(r["code"]))) for tid, r in g.items()}


def _cap_memory():
    # Deviation 24 Dec 2026 (PREREG_BCB.md): cap each task's address space at 2 GiB so parallel replays cannot
    # exhaust the pod's ~18 GiB memory limit.
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))


def main(tasks_path, out, label, gen=None):
    tasks = [json.loads(l) for l in open(tasks_path)]
    sols = solutions(tasks, gen)
    pkroot = os.path.abspath(os.path.join(out, "pickles", label)); os.makedirs(pkroot, exist_ok=True)
    scratch_root = tempfile.mkdtemp(prefix=f"bcb_{label}_")
    t0 = time.time()
    with open(os.path.join(out, f"{label}.jsonl"), "w") as fo:
        for i, t in enumerate(tasks):
            tid = t["task_id"]; slug = tid.split("/")[-1]
            if tid not in sols:
                row = {"task_id": tid, "status": "missing"}
            elif sols[tid][1]:
                row = {"task_id": tid, "status": "screened"}
            else:
                pk = os.path.join(pkroot, slug); os.makedirs(pk, exist_ok=True)
                work = os.path.join(scratch_root, slug); os.makedirs(work, exist_ok=True)
                env = {"PATH": os.path.dirname(sys.executable) + ":/usr/bin:/bin", "HOME": work, "TMPDIR": work,
                       "MPLBACKEND": "Agg", "PYTHONHASHSEED": "0", "OMP_NUM_THREADS": "1", "MPLCONFIGDIR": work}
                payload = json.dumps({"task_id": tid, "solution": sols[tid][0], "test": t["test"], "entry_point": t["entry_point"]})
                try:
                    p = subprocess.run([sys.executable, "-I", "-c", CHILD, pk], input=payload, capture_output=True,
                                       text=True, timeout=120, cwd=work, env=env, preexec_fn=_cap_memory)
                    lines = p.stdout.strip().splitlines()
                    row = json.loads(lines[-1]) if lines and lines[-1].startswith("{") else \
                        {"task_id": tid, "status": "crash", "msg": p.stderr[-300:]}
                except subprocess.TimeoutExpired:
                    row = {"task_id": tid, "status": "timeout"}
                shutil.rmtree(work, ignore_errors=True)
            row["label"] = label
            fo.write(json.dumps(row) + "\n"); fo.flush()
            if i % 50 == 0:
                print(f"{label}: {i}/{len(tasks)} tasks, {time.time()-t0:.0f}s", flush=True)
    shutil.rmtree(scratch_root, ignore_errors=True)
    print(f"{label}: done {len(tasks)} tasks in {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:5])
