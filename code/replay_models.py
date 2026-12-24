"""Model arm: replay model-written code with the pilot's harness (replay.CHILD) in the current environment.

Usage: python -I replay_models.py DATA.jsonl GEN.jsonl OUT_DIR LABEL
GEN.jsonl rows need problem_id and code. Code failing the pre-registered safety screen is not run ("screened").
Writes OUT_DIR/LABEL.jsonl and OUT_DIR/pickles/LABEL/<pid>_<case>.pkl (same format as replay.py).
Child processes get a scrubbed environment (PATH only, HOME and cwd = a scratch folder).
"""
import json, os, re, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from replay import CHILD

SCREEN = re.compile(r"os\.system|subprocess|shutil|os\.remove|os\.rmdir|os\.unlink|\bopen\(|requests|urllib|socket|"
                    r"__import__|\beval\(|\bexec\(")


def main(data, gen, out, label):
    tasks = [t for t in map(json.loads, open(data)) if t["metadata"]["library"] == "Pandas"]
    codes = {r["problem_id"]: r["code"] for r in map(json.loads, open(gen))}
    pk = os.path.abspath(os.path.join(out, "pickles", label)); os.makedirs(pk, exist_ok=True)
    scratch = tempfile.mkdtemp(prefix="p13_")
    env = {"PATH": "/usr/bin:/bin", "HOME": scratch, "TMPDIR": scratch, "PYTHONHASHSEED": "0"}
    t0 = time.time()
    with open(os.path.join(out, f"{label}.jsonl"), "w") as fo:
        for i, t in enumerate(tasks):
            pid = t["metadata"]["problem_id"]
            code = codes.get(pid)
            if code is None:
                rows = [{"problem_id": pid, "case": 0, "status": "no_code"}]
            elif SCREEN.search(code):
                rows = [{"problem_id": pid, "case": 0, "status": "screened"}]
            else:
                t = dict(t); t["reference_code"] = code
                try:
                    p = subprocess.run([sys.executable, "-I", "-c", CHILD, pk], input=json.dumps(t), capture_output=True,
                                       text=True, timeout=60, cwd=scratch, env=env)
                    rows = json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 and p.stdout.strip() else \
                        [{"problem_id": pid, "case": 0, "status": "crash", "msg": p.stderr[-300:]}]
                except subprocess.TimeoutExpired:
                    rows = [{"problem_id": pid, "case": 0, "status": "timeout"}]
            for r in rows:
                r["label"] = label; fo.write(json.dumps(r) + "\n")
    print(f"{label}: done {len(tasks)} tasks in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:5])
