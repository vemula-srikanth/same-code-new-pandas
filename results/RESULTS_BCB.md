# Project 13 BigCodeBench arm: results

Pre-registration: `PREREG_BCB.md`, written 22 Dec 2026, with deviations dated 22 and 24 Dec. Run finished 24 Dec 2026 08:37Z. Source files on the lab: `p13_pandas3/score_bcb_p306.txt`, `score_bcb_p312.txt` and `replay_bcb/`.

**Decision (pre-registered rule): H1 and H2 are both met, so the paper reports drift replicated on two benchmarks (full paper).**

## Setup actually run
- **Tasks:** 346 BigCodeBench v0.1.4 tasks pass the library filter.
- **Reference:** the canonical solution.
- **Models:** 8, generated greedily with 1,280 new tokens; every model completed all 346 tasks.
- **Replays:** pandas 2.3.3 twice (b1, b2), then 3.0.6 and 3.1.2 once each.
- **Memory cap:** replays ran under the 24 Dec cap of 2 GiB per task, 6 at a time.
  - Two replay rows per environment mention `MemoryError`, the same count in all four replays (b1, b2, 3.0.6, 3.1.2).
  - These tasks are not eligible, or are unchanged, under the rules, because b1 and b2 already include them.
- **Other non-results:** timeouts were 0/0/4/0 and subprocess crashes 0/2/2/2 (b1/b2/3.0.6/3.1.2), counting rows over the reference and all models.

## Primary target: pandas 3.0.6

### H1: reference solutions (confirmatory; threshold ≥ 3% with lower CI > 0)

| | value |
|---|---|
| Eligible tasks | 295 of 346 (36 fail on baseline, 15 nondeterministic between b1 and b2) |
| Error | 10 |
| **Silently different** | **21 (7.12%, 95% CI 4.41–10.17%)** |
| Different with warning | 0 |
| Warning only | 0 |
| Same | 264 |
| Silently different, excluding resolution-only differences | 10 (3.39%, CI 1.69–5.42%) |
| Benchmark pass (all tests) | 310 on 2.3.3 → 294 on 3.0.6 |

**H1: met.** It is also met after excluding the differences the scorer flagged as resolution-only, where 3.39% is ≥ 3% and the lower CI is > 0. The H4 reading finds that 1 of those 10 is a harness artefact (post hoc: 9, 3.05%).

### H2: models pooled (confirmatory; threshold ≥ 3% with lower CI > 0, bootstrap over tasks)

| Model | Eligible | Silently different | Share | 95% CI | Pass b1 → 3.0.6 |
|---|---|---|---|---|---|
| Codestral-22B | 111 | 8 | 7.21% | 2.70–12.61 | 118 → 113 |
| deepseek-coder-33b | 114 | 5 | 4.39% | 0.88–8.77 | 122 → 117 |
| Llama-3.1-8B | 75 | 6 | 8.00% | 2.67–14.67 | 77 → 76 |
| phi-4 | 115 | 8 | 6.96% | 2.61–12.17 | 122 → 117 |
| Qwen2.5-Coder-14B | 123 | 6 | 4.88% | 1.63–8.94 | 130 → 126 |
| Qwen2.5-Coder-32B | 123 | 7 | 5.69% | 2.44–9.76 | 129 → 128 |
| Qwen2.5-Coder-7B | 102 | 5 | 4.90% | 0.98–9.80 | 106 → 105 |
| Qwen3-14B | 117 | 5 | 4.27% | 0.85–7.69 | 122 → 118 |
| **Pooled** | **880 pairs** | **50** | **5.68%** | **2.79–8.99** | |

- **H2: met.**
- **Excluding resolution-only differences:** 4.55% (CI 2.10–7.37%) as scored, so H2 still holds. The H4 reading shows that the scorer missed 16 unit-only model cases and that 4 model cases are artefacts. Post hoc, real changes are 2.27% (CI 0.45–4.69%), below 3%; see H4.
- **Eligibility:** most model-task pairs are ineligible because the model's code fails BigCodeBench's tests on pandas 2.3.3; 215–268 of 346 per model fail there.

### H3: do the benchmark's tests notice? (descriptive)
- **Reference:** 18 of 21 silently different solutions (85.7%) still pass every test on 3.0.6.
- **Models, pooled:** 48 of 50 (96.0%) still pass every test.

So pandas 3 changes the returned values in these solutions, and BigCodeBench's own unit tests almost never catch it.

### H4: causes (descriptive), read 24 Dec 2026

**Method:**
- **Read every case:** I read the code of all 71 silently different solutions (21 reference, 50 model).
- **Localised diffs:** for every differing call, a read-only script (`code/h4_explain.py`) reports where the value differs.
- **Normalised re-comparison:** `code/h4_verify.py check` compares every case again after normalising two things that are not pandas behaviour: datetime text inside plot data, and venv paths inside repr strings.
- **Minimal reproductions:** each candidate cause was reproduced outside the harness on pandas 2.3.3, 3.0.6 and 3.1.2 (`code/h4_verify.py repro`, `code/h4_repro2.py`).
- **Files:** the labels and counts are in `code/h4_classify.py` and its output `data/bcb_lab/h4_classify_p306.json`.
- **Check:** the script reproduces the scored counts exactly, 21 of 295 and 50 of 880.

| Cause | Kind | Reference | Models | Confirmed by |
|---|---|---|---|---|
| Datetime unit ns → us (or s), values equal; text columns also become the new `str` dtype in some cases (DS-1000 "datetime resolution") | representation only | 11 | 26 | dtype diff; `to_datetime`, `date_range` and datetime lists all give `datetime64[us]` on 3.x |
| `value_counts` orders tied counts differently (**new**): the bar order and tick labels of the plot change | real, plot | 2 | 10 | Task 462's own data, seed 124: ties `a`/`e` (21 each) come out `a, e` on 2.3.3 and `e, a` on 3.0.6, for object dtype too |
| Stacked bar plots put a zero-height segment on top of the stack instead of at 0 (**new**): patch positions and the axis range change | real, plot (invisible segment) | 3 | 6 | `DataFrame({x:[2,0], y:[0,2]}).plot.bar(stacked=True)`: zero segment at y=0 on 2.3.3, at y=2 on 3.x |
| `Series.plot(kind="pie")` no longer sets the y label to the series name (**new**) | real, plot | 1 | 0 | y label `'count'` on 2.3.3, `''` on 3.x |
| `groupby().apply()` drops the grouping column (DS-1000 cause) | real, data | 1 | 2 | Columns `['id','v']` on 2.3.3, `['v']` on 3.x |
| Default `str` dtype: missing text is `NaN` instead of `None`/`<NA>` (DS-1000 "default string dtype") | real, data | 2 | 1 | `DataFrame([["John"],[None]])`: `None` on 2.3.3, `nan` on 3.x |
| Default `str` dtype: `dtype == 'object'` is now False, so the code takes the other branch (DS-1000 "default string dtype") | real, data | 0 | 1 | deepseek-coder, task 875: a missing name is filled with the number 64.3 and the Age column changes |
| Artefact: the solution returns the `pyplot` module, whose repr contains the venv path | artefact | 1 | 1 | Equal once paths are normalised |
| Artefact: output depends on the wall clock (`datetime.now()`); b1 and b2 ran too close together to catch it | artefact | 0 | 1 | Offsets differ by about 1 hour, the gap between the replays |
| Artefact: the order of a Python set of strings differs between replays (not reproduced outside the harness) | artefact | 0 | 2 | The two models change in opposite directions; same order on 2.3.3 and 3.0.6 when run directly |
| **Total** | | **21** | **50** | |

**Readings:**
- **Representation-only cases:** 37 of 71 cases are datetime-unit differences with equal values.
  - **Comparator undercount:** the scorer flagged only 21 of these as resolution-only (11 reference, 10 model). The other 16, all model code, store the datetimes inside plot lines. There the fingerprint compares them as text (`...T00:00:00.000000000` against `.000000`), so the scorer missed that they were unit-only.
  - **Correction:** the pre-registered statement that "40 of 50 model cases are not resolution-only" is therefore wrong. It is 24 of 50, and 20 once artefacts are also removed.
- **Artefacts:** 5 cases (1 reference, 4 model) are harness artefacts, not pandas behaviour.
- **Real changes:** after that, 9 reference and 20 model cases remain. 8 of the 9 and 18 of the 20 are undetected by the tests.
  - **Data-level:** 7 cases (`groupby().apply`, missing text, `dtype == 'object'`).
  - **Plot-level:** 22 cases (tie order, stacked zero segments, pie label).
- **Causes:** there are six real causes in all. Three are DS-1000 causes (datetime resolution counts separately as representation): `groupby().apply`, and the two forms of the default string dtype. Three are new, all in pandas plotting or ordering: `value_counts` tie order, stacked zero segments and the pie label.
- **DS-1000 causes not seen:** the `replace(regex=True)` mutation bug, `stack()` NaN rows and `agg([np.std])` ddof did not occur in BigCodeBench.

**Post hoc shares (not pre-registered; same task-clustered bootstrap, 2,000 draws, seed 0):**

| | Reference (n = 295) | Models pooled (n = 880) |
|---|---|---|
| Silently different, as scored (pre-registered) | 21, 7.12% (4.41–10.17) | 50, 5.68% (2.79–8.99) |
| Excluding the 5 artefacts | 20, 6.78% (4.07–9.83) | 46, 5.23% (2.40–8.44) |
| Real changes only (no artefacts, no representation-only) | 9, 3.05% (1.36–5.08) | 20, 2.27% (0.45–4.69) |

The pre-registered verdicts (H1 and H2 met, so a full paper) are computed as pre-registered and are not changed. But the honest summary is narrower. On BigCodeBench, pandas 3 changes the values or plots of about 3% of reference solutions and 2.3% of passing model solutions. Most of these are plot-level, and the tests miss about 90% of them. Most of the headline share is datetime-unit representation and a few harness artefacts. The paper reports both levels.

## Secondary target: pandas 3.1.2 (sensitivity)

| | value |
|---|---|
| Reference: silently different | 24 of 295 (8.14%, CI 5.08–11.53%); excluding resolution-only 5.76% (CI 3.39–8.47%) |
| Reference: other classes | error 9, different with warning 1, warning only 7 |
| Reference: undetected by tests | 22 of 24 (91.7%) |
| Models pooled: silently different | 57 of 880 pairs (6.48%, CI 3.36–10.25%); excluding resolution-only 5.68% (CI 2.74–9.28%) |
| Models: undetected by tests | 98.2% |
| Per model (silently different / eligible) | Codestral 8/111, deepseek 6/114, Llama 6/75, phi-4 10/115, Qwen-Coder-14B 7/123, -32B 8/123, -7B 6/102, Qwen3-14B 6/117 |

## Comparison with DS-1000 (same direction, larger on BigCodeBench)
| | Reference | Models |
|---|---|---|
| DS-1000 | 6.0% | 3.06% |
| BigCodeBench, pandas 3.0.6 | 7.12% | 5.68% |

As first scored, 40 of 50 model cases looked not resolution-only. The H4 reading corrects this to 24 of 50, of which 4 are harness artefacts (see H4). As on DS-1000, datetime representation is the largest single source.

## Deviations that affect reading
- **24 Dec memory cap and parallelism:** decided before any replay result was seen. It caps every environment identically.
- **Pod restarts:** the replays were rerun from the start after two pod restarts. No partial file was used.
