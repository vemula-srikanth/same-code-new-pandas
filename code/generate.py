"""Model arm: generate pandas solutions for the 291 DS-1000 pandas tasks with one model (lab GPU). Resumable.

Usage: python generate.py --model Qwen/Qwen2.5-Coder-7B-Instruct --data ds1000_test.jsonl --out gen/<name>.jsonl [--limit N]
Greedy, bf16, max 512 new tokens, one task at a time. Writes raw output and the extracted code.
"""
import argparse, json, re, time
from pathlib import Path

SYSTEM = "You are an expert Python programmer."
INSTR = ("Write only the code that goes after BEGIN SOLUTION, so that the variable named in the prompt "
         "(usually `result`) holds the answer. Do not repeat the setup code that defines the inputs. "
         "Return the code in a single ```python code block.")


def extract(text):
    m = re.search(r"```(?:python|py)?[^\n]*\n(.*?)```", text, re.S)
    if m:
        return m.group(1), "fenced"
    cut = len(text)
    for mark in ("</code>", "END SOLUTION"):
        i = text.find(mark)
        if i != -1:
            cut = min(cut, i)
    return text[:cut], "unfenced"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tasks = [t for t in map(json.loads, open(a.data)) if t["metadata"]["library"] == "Pandas"][: a.limit]
    done = set()
    if a.out.exists():
        done = {r["problem_id"] for r in map(json.loads, a.out.read_text().splitlines())}
    todo = [t for t in tasks if t["metadata"]["problem_id"] not in done]
    print(f"{len(done)} done, {len(todo)} to do", flush=True)
    if not todo:
        print("DONE", flush=True); return
    tok = AutoTokenizer.from_pretrained(a.model)
    model = AutoModelForCausalLM.from_pretrained(a.model, torch_dtype=torch.bfloat16, device_map="cuda",
                                                 low_cpu_mem_usage=True).eval()
    sha = getattr(model.config, "_commit_hash", None)
    print(f"loaded {a.model} @ {sha}", flush=True)

    def encode(user):
        kw = dict(add_generation_prompt=True, return_tensors="pt", return_dict=True, enable_thinking=False)
        msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
        try:
            return tok.apply_chat_template(msgs, **kw), "system_role"
        except Exception:
            return tok.apply_chat_template([{"role": "user", "content": SYSTEM + "\n\n" + user}], **kw), "system_merged"

    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "a") as f:
        for i, t in enumerate(todo):
            t0 = time.time()
            enc, mode = encode(t["prompt"].rstrip() + "\n\n" + INSTR)
            enc = enc.to("cuda")
            n_in = enc["input_ids"].shape[1]
            with torch.no_grad():
                out = model.generate(**enc, max_new_tokens=512, do_sample=False, pad_token_id=tok.eos_token_id)
            text = tok.decode(out[0, n_in:], skip_special_tokens=True)
            code, how = extract(text)
            f.write(json.dumps({"problem_id": t["metadata"]["problem_id"], "model": a.model, "revision": sha,
                                "template": mode, "raw_output": text, "code": code, "extraction": how,
                                "new_tokens": int(out.shape[1] - n_in), "seconds": round(time.time() - t0, 2)}) + "\n")
            f.flush()
            if i % 25 == 0:
                print(f"{i + 1}/{len(todo)} peak_GiB={torch.cuda.max_memory_allocated() / 2**30:.1f}", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
