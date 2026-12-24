"""Select the BigCodeBench pandas task set (PREREG_BCB.md). Usage: python bcb_select.py PARQUET OUT.jsonl"""
import ast, json, sys
import pandas as pd

NETWORK_OR_PROC = {"socket", "ssl", "http", "urllib", "ftplib", "smtplib", "poplib", "imaplib", "telnetlib", "xmlrpc",
                   "webbrowser", "subprocess", "multiprocessing", "signal"}
THIRD_PARTY_OK = {"pandas", "numpy", "scipy", "matplotlib", "sklearn", "pytz", "dateutil", "regex"}
STDLIB = set(sys.stdlib_module_names) - NETWORK_OR_PROC


def main(parquet, out):
    d = pd.read_parquet(parquet)
    kept, dropped = [], {}
    for _, r in d.iterrows():
        libs = r["libs"]
        libs = ast.literal_eval(libs) if isinstance(libs, str) else list(libs)
        if "pandas" not in libs:
            continue
        bad = [l for l in libs if l not in THIRD_PARTY_OK and l not in STDLIB]
        if bad:
            for b in bad:
                dropped[b] = dropped.get(b, 0) + 1
            continue
        kept.append({k: (r[k] if k != "libs" else libs) for k in
                     ["task_id", "complete_prompt", "instruct_prompt", "canonical_solution", "code_prompt", "test", "entry_point", "libs"]})
    with open(out, "w") as f:
        for t in kept:
            f.write(json.dumps(t) + "\n")
    print(f"pandas tasks kept: {len(kept)}; dropped by library: {sum(1 for _ in dropped)} libs, "
          f"{json.dumps(dict(sorted(dropped.items(), key=lambda x: -x[1])))}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
