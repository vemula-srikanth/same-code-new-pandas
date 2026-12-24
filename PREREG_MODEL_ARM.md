# Project 13, stage 2 (model arm): pre-registration

Does pandas code written by AI coding models, and correct on pandas 2.3.3, give a different answer on pandas 3 without any error or warning?

Written 22 Dec 2026, before any model output exists. Committed to git before the first generation; later changes go under "Deviations" with their date. The pilot (`PREREG.md`, `results/RESULTS.md`) met its rule on the reference solutions: 6.0% of eligible tasks silently different on 3.0.6.

## Data

Same as the pilot: DS-1000 `test.jsonl` (SHA-256 `57b93fbd…0702`), the 291 pandas tasks, every test case, the same seeding (`1000*problem_id + case`).

## Models (open weights, run on the lab A100, bf16, greedy decoding, max 512 new tokens)

| Model | Size |
|---|---|
| Qwen/Qwen2.5-Coder-7B-Instruct | 7B |
| meta-llama/Llama-3.1-8B-Instruct | 8B |
| microsoft/phi-4 | 14B |
| Qwen/Qwen2.5-Coder-14B-Instruct | 14B |
| Qwen/Qwen3-14B (thinking off) | 14B |
| mistralai/Codestral-22B-v0.1 | 22B |
| Qwen/Qwen2.5-Coder-32B-Instruct | 32B |
| deepseek-ai/deepseek-coder-33b-instruct | 33B |

The commit hash of each model is recorded with every output. No API models in this stage (a Claude subsample would need separate approval of spend).

## Prompt and code extraction (fixed now)

- System: "You are an expert Python programmer."
- User: the task's DS-1000 `prompt`, followed by: "Write only the code that goes after BEGIN SOLUTION, so that the variable named in the prompt (usually `result`) holds the answer. Do not repeat the setup code that defines the inputs. Return the code in a single ```python code block."
- Extraction: the first fenced code block (```python or ```); if none, the text before the first `</code>` or `END SOLUTION`. Nothing else is edited.

## Execution

- Replays run on the lab CPU (not the Mac), in three Python 3.11 virtual environments that differ only in pandas: 2.3.3 (baseline), 3.0.6 (primary), 3.1.2 (secondary). numpy 2.2.6, scipy 1.15.3, python-dateutil 2.9.0.post0, pytz 2025.2, tzdata 2025.2. `pip freeze` saved per environment.
- The harness is the pilot's (`code/replay.py` child process, 60 s timeout per task), with the model's code in place of the reference code. Model code runs with a scrubbed environment (no tokens or credentials) in a scratch working folder.
- Safety screen before execution: code containing `os.system`, `subprocess`, `shutil`, `os.remove`, `os.rmdir`, `os.unlink`, `open(`, `requests`, `urllib`, `socket`, `__import__`, `eval(` or `exec(` is not run and is counted as "screened".
- Platform check: the reference solutions are also replayed on the lab; agreement with the Mac pilot's classes is reported.

## Eligibility and outcomes

A (model, task) pair is **eligible** if the model's code, on pandas 2.3.3:
- runs without error on every test case,
- gives the same answer in two baseline runs (deterministic), and
- passes the task's own `exec_test` against the reference solution's 2.3.3 result on every deterministic test case (that is, the model solved the task).

Pairs whose task was excluded in the pilot (reference not ok on 2.3.3, or nondeterministic) are excluded.

Outcome classes per case and per pair are as in the pilot: same / error / warning-only / silently different / different-with-warning / incomparable. The 3.0.6 result is compared with the same model's 2.3.3 result using `exec_test`, after the pilot's string-dtype normalisation (including tuples/lists). Task priority: silent > different-with-warning > error > incomparable > warning-only > same.

## Hypotheses and decision rule

**H1 (primary).** Pooled over models, the share of eligible pairs that are silently different on 3.0.6 is at least 3%, with the 95% interval's lower end above 0. The interval comes from a bootstrap over the DS-1000 `perturbation_origin_id` groups (resample groups; take every eligible pair within them), 2,000 draws, seed 0.

**H2 (descriptive, no threshold).** For each model, the silent share is reported with its interval. The model-vs-reference difference is reported on tasks where both are eligible (paired, same bootstrap).

**H3 (descriptive).** Silent pairs on tasks that were not silent for the reference solution (model-specific idioms) are counted and their causes classified using the pilot's taxonomy.

Sensitivity, reported alongside: the same figures excluding pairs whose only change is datetime resolution (ns to us) with identical instants. Secondary: pandas 3.1.2; benchmark pass rate on 3.0.6 versus 2.3.3 per model.

**Decision.**
- If H1 is met, write the paper: pilot plus model arm.
- If it is not met, report the negative honestly: AI-written pandas code that works on 2.x rarely changes silently on 3.0. The pilot stays a short note.

## Limits fixed in advance

One benchmark, and greedy decoding only. Models trained before pandas 3 existed. Lab Python 3.11, against 3.12 on the Mac in the pilot; the platform check covers this.
- **22 Dec 2026, operational (no analysis change):** the GPU-free threshold for deepseek-coder-33b was lowered from 71 to 66 GiB. Other users' pods hold about 9.4 GiB, so 71 GiB was never free. The similar-sized Qwen2.5-Coder-32B peaked at 62.3 GiB. The run script was restarted. It resumes and skips the 7 completed generations. Out-of-memory would fail loudly and is logged.
- **22 Dec 2026, 3.1.2 arm re-run (setup failure, found before any write-up):** the lab venv `v312` had no pandas installed (an incomplete setup), so every 3.1.2 replay failed with `ModuleNotFoundError` and the first `score_p312.txt` classed all tasks as errors. pandas 3.1.2 was installed with the pinned versions and checked by import. Only the 3.1.2 replays, comparisons and score are re-run, with `code/rerun_p312.sh`. The bad outputs are kept in `replay_bad312/`. The 3.0.6 arm, the baselines and all analysis rules are unchanged.
