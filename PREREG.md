# Project 13 pilot: pre-registration

Same code, new pandas: does correct pandas code give a different answer on pandas 3 without any error?

Written 22 Dec 2026, before any replay output exists. Committed to git before the first run; any later change is listed under "Deviations" with its date.

## Question

If pandas code that runs correctly on pandas 2.x is run unchanged on pandas 3, how often does it return a different answer without raising an error, and through which pandas 3 changes?

## Data

- DS-1000 (xlangai/DS-1000 on Hugging Face, simplified format, `test.jsonl`, SHA-256 `57b93fbde78ba5d0cc622648b1f0770a29c8cede9ad50d6cfc2d6598f8140702`, licence CC BY-SA 4.0).
- Units: the 291 tasks with `metadata.library == "Pandas"`, each with every test case its `code_context` defines.
- Code replayed in this pilot: each task's own `reference_code` (the model-independent arm). The model arm (open coder models and a Claude subsample) is a later stage and is not part of this pilot's decision.

## Environments

Two Python 3.12.8 virtual environments on the Mac, identical except for pandas:

| | Baseline | Target (primary) | Target (secondary) |
|---|---|---|---|
| pandas | 2.3.3 | 3.0.6 | 3.1.2 |
| numpy, scipy, python-dateutil, tzdata, pytz | same pinned versions in all three | | |

Exact versions are written to `results/env_*.txt` by `pip freeze` before the first replay.

## Procedure

1. For each task and test case, build the test input with the task's own `generate_test_case`, with `random` and `numpy.random` seeded to `1000*problem_id + test_case` immediately before, then execute the reference solution in the task's `exec_context`, in a fresh subprocess per task, with a 60 s timeout.
2. Record for each (task, test case, environment): status (ok / exception type / timeout), all warnings raised (category and message), and the object bound to `result`, saved with `pickle`.
3. Determinism check: run the baseline twice. A test case whose two baseline results differ under the task's own `exec_test` is **nondeterministic** and excluded from all rates (reported).
4. Cross-version comparison, run inside the target environment: load the baseline pickle (pandas reads pickles from older versions) and apply the task's own `exec_test(target_result, baseline_result)`, i.e. the benchmark's own comparator and tolerance. If loading or comparing raises, record "incomparable".

## Outcome classes (per test case, baseline ok)

- **same**: target ok and `exec_test` passes.
- **error**: target raises (loud).
- **warning-only**: target ok and same, but raises a pandas warning that the baseline did not (loud).
- **silently different**: target ok, no new pandas warning, and `exec_test` fails.
- **different with warning**: target ok, `exec_test` fails, and a new pandas warning was raised (counted as loud, reported separately).
- **incomparable**: comparison could not be made (reported).

A task is silently different if any of its deterministic test cases is.

Secondary, reported but not in the rule: test cases that are `exec_test`-equal but whose result dtypes differ (e.g. object to `str`), since DS-1000 compares with `check_dtype=False` in most tasks.

## Cause taxonomy (filled in after the outcomes, by reading each silently different case)

Categories fixed now, with "other" allowed: Copy-on-Write / chained assignment; default string dtype; datetime resolution or offsets; groupby / resample defaults; removed or changed keyword defaults; index/dtype inference; other.

## Decision rule (continue to the model arm and a paper)

Continue if, for pandas 3.0.6 vs 2.3.3:
- at least 3% of baseline-ok deterministic pandas tasks are silently different, **and**
- the silently different tasks fall in at least 2 cause categories, **and**
- no single code idiom accounts for more than 80% of them.

Otherwise write a negative memo. If changes are mostly loud (errors or warnings), the honest result is "mostly loud", reported with the counts.

## Uncertainty

95% interval for the silent-drift share by bootstrap over DS-1000 `perturbation_origin_id` groups (tasks derived from the same original problem are not independent), 2,000 draws, seed 0.

## Limits fixed in advance

- Reference solutions were written for pandas 1.5.3 (DS-1000's environment); tasks that already fail on the 2.3.3 baseline are excluded and counted.
- One benchmark only in this pilot.
- Cost: no API spend, no GPU.

## Deviations

- **22 Dec 2026, before the full run (found in a 5-task smoke test of the harness):** pandas 3's default string dtype makes DS-1000's comparator fail on column/index labels even when every value is identical (`assert_frame_equal(check_dtype=False)` still compares the label index dtype). Before comparison, both results are normalised by casting string-dtype columns and index levels to `object`, values unchanged. String-dtype-only changes therefore count in the secondary dtype figure, not as silently different, as this pre-registration already intends. A "pandas warning" is operationalised as any recorded warning whose category is defined in pandas or is FutureWarning, DeprecationWarning or PendingDeprecationWarning; "new" means its (category, message) pair is absent from the baseline run of the same test case.
- **22 Dec 2026, after the first comparison:** the string-dtype normalisation above did not reach inside tuples/lists, so two tasks returning a tuple of DataFrames (188, 189) were flagged although every value and label was identical. The normalisation now recurses into tuples and lists, as the deviation above intended. The comparison was re-run.
- **22 Dec 2026, sensitivity analysis added after seeing results (not part of the rule as written):** five tasks differ only in datetime resolution (`datetime64[ns]` on 2.3.3, `datetime64[us]` on 3.0.6) with identical instants. DS-1000's own comparator fails them, so they count as silently different under the pre-registered rule. A conservative count excluding them is reported alongside; the decision is stated for both.
