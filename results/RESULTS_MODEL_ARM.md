# Project 13, model arm: results

The run is on the lab, 22 Dec 2026.
- **Pre-registration:** `PREREG_MODEL_ARM.md`, committed before any generation, including its dated deviations.
- **Models:** 8, greedy decoding, bf16, 512 new tokens.
- **Replays:** lab CPU, Python 3.11, in virtual environments that differ only in pandas.

## Decision

**H1 is met, narrowly, and the result depends almost entirely on one change: datetime resolution.**
- **Pooled over models on pandas 3.0.6:** 24 of 784 eligible model-task pairs are silently different. That is **3.06%, 95% CI 0.23–8.32%**. The rule needs ≥3% with the lower end above 0.
- **Sensitivity (pre-registered):** excluding pairs whose only change is datetime resolution (ns → µs, same instants), the share is **0.38% (3 of 784), CI 0–1.07%**.

Per the pre-registered rule, the paper goes ahead (pilot plus model arm). It must report the effect honestly:
- Model-written pandas code does hit the pandas 3 silent changes.
- On DS-1000, the changes it hits are overwhelmingly the datetime resolution change. Two DS-1000 tasks (91, 92) produce silent differences for all 8 models.

## Platform check

The reference solutions replayed on the lab give the pilot's result exactly:
- **The same 16 silently different tasks:** 34, 35, 67, 85, 86, 87, 91, 92, 94, 160, 161, 166, 167, 194, 268, 278.
- **23 loud errors** on 3.0.6.
- **Eligible tasks:** 265 on the lab against 266 on the Mac. One task's eligibility differs between Python 3.11 and 3.12.

The Mac pilot and the lab agree.

## Per model (pandas 3.0.6)

| Model | Eligible tasks | Silent | Share (95% CI) | Excl. resolution-only | Pass rate on 3.0.6 among eligible | Silent tasks |
|---|---|---|---|---|---|---|
| Qwen2.5-Coder-7B | 101 | 5 | 4.95% (0–11.65) | 1.98% | 0.911 | 91, 92, 105, 106, 278 |
| Llama-3.1-8B | 61 | 2 | 3.28% (0–11.11) | 0 | 0.885 | 91, 92 |
| phi-4 | 79 | 2 | 2.53% (0–8.45) | 0 | 0.886 | 91, 92 |
| Qwen2.5-Coder-14B | 125 | 4 | 3.20% (0–8.90) | 0 | 0.880 | 91, 92, 94, 278 |
| Qwen3-14B | 112 | 2 | 1.79% (0–6.00) | 0 | 0.920 | 91, 92 |
| Codestral-22B | 100 | 2 | 2.00% (0–6.61) | 0 | 0.910 | 91, 92 |
| Qwen2.5-Coder-32B | 129 | 5 | 3.88% (0.70–8.53) | 0.78% | 0.876 | 91, 92, 268, 278, 281 |
| deepseek-coder-33B | 77 | 2 | 2.60% (0–8.57) | 0 | 0.896 | 91, 92 |
| **Pooled** | **784 pairs** | **24** | **3.06% (0.23–8.32)** | **0.38% (0–1.07)** | | |

**Eligibility:** a task is eligible when the model's code runs on pandas 2.3.3, is deterministic, and is correct against the reference. That covers 61–129 of 291 tasks per model. Most exclusions are code that is wrong (93–109 tasks) or crashes (32–86 tasks) on 2.3.3 already. One Qwen2.5-Coder-14B solution was removed by the safety screen.

**Paired comparison with the reference solutions (H2):** on tasks where both are eligible, the model-minus-reference difference in silent share is between −2.4 and 0 points for every model. Model code is no more exposed than the reference code. It is slightly less exposed, because models were rarely eligible on the reference's other silent tasks.

## Model-specific silent tasks (H3)

These 3 pairs are silent for a model but not for the reference solution. Causes were classified by reading the code:

| Model, task | What the code does | Cause (pilot taxonomy) |
|---|---|---|
| Qwen2.5-Coder-7B, 105 | Builds name columns from tuples that contain `None` | **String dtype:** the missing value in a pandas 3 `str` column is `NaN`, not `None` |
| Qwen2.5-Coder-7B, 106 | Same idiom, via `apply(lambda x: pd.Series(...))` | **String dtype** (as above) |
| Qwen2.5-Coder-32B, 281 | `corr[mask].stack().drop_duplicates()` | **`stack()` keeps NaN** in pandas 3, so the masked cells survive |

**Other silent tasks:** all the other silent pairs are on tasks that are also silent for the reference, with the same pilot causes. Datetime resolution covers 91, 92, 94, 268 and 278.

**No new causes:** model code hit 3 of the pilot's 6 causes and introduced none.

**Never reached:** the source-mutating `replace(regex=True)` bug (tasks 85–87, fixed upstream in pandas PR #64752) was never reached by model code. No model was eligible on those tasks.

## pandas 3.1.2 (secondary)

This is the re-run after the environment fix (see the deviation dated 22 Dec 2026). The first, invalid run is kept in `replay_bad312/`.

**Reference on the lab:** 13 silently different tasks, as in the pilot's 3.1.2 result. The `replace(regex=True)` tasks 85–87 are no longer silent, consistent with the upstream fix.

**Pooled over models:** 22 of 784 pairs, **2.81% (CI 0.12–7.90%)**. Excluding resolution-only changes it is **0.13% (CI 0–0.44%)**.

| Model | Silent | Share | Silent tasks |
|---|---|---|---|
| Qwen2.5-Coder-7B | 3 | 2.97% | 91, 92, 278 |
| Llama-3.1-8B | 2 | 3.28% | 91, 92 |
| phi-4 | 2 | 2.53% | 91, 92 |
| Qwen2.5-Coder-14B | 4 | 3.20% | 91, 92, 94, 278 |
| Qwen3-14B | 2 | 1.79% | 91, 92 |
| Codestral-22B | 2 | 2.00% | 91, 92 |
| Qwen2.5-Coder-32B | 5 | 3.88% | 91, 92, 268, 278, 281 |
| deepseek-coder-33B | 2 | 2.60% | 91, 92 |

**Compared with 3.0.6:** the only change is that Qwen2.5-Coder-7B's tasks 105 and 106 (string-dtype missing value) are no longer silent on 3.1.2. The datetime-resolution tasks and the `stack()` case remain. H1 is defined on 3.0.6 only. On 3.1.2 the pooled share is just below 3%; that is reported, not tested.

## Reading

- **Does model code hit the silent changes?** Yes. Every one of 8 models from 4 families produced code that runs without error on pandas 3 but returns a different answer.
- **Where it comes from:** almost all of it is the datetime resolution change, which leaves instants identical and changes only the dtype unit. Code comparing values or doing arithmetic on them is unaffected. Code that checks dtypes, serialises them, or does integer conversions is affected.
- **Beyond resolution:** the rate is well under 1% and the interval includes 0.
- **The paper should lead with this:**
  - the reference-solution result from the pilot, which shows the larger set of causes;
  - the model arm as evidence that model-written code reaches the resolution, string-dtype and `stack()` changes;
  - no claim of a large model-specific risk.

## Limitations

- **One benchmark,** and greedy decoding only.
- **Low eligibility,** because model code is often wrong already on 2.3.3. The silent share is therefore conditioned on correct code.
- **Task concentration:** a few tasks (91, 92) dominate. The bootstrap over origin groups accounts for this clustering, which is why the interval is wide.
