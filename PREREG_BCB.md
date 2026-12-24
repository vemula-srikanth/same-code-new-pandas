# Project 13 extension: pandas 3 silent drift on a second benchmark (BigCodeBench). Pre-registration

Written 22 Dec 2026, before any BigCodeBench replay or generation. It is committed to git before the first run. Later changes go under "Deviations" with their date.

## Why

The DS-1000 arms (`results/RESULTS.md`, `results/RESULTS_MODEL_ARM.md`) found the following:
- **Reference solutions:** 6.0% of reference solutions are silently different on pandas 3.0.6, from six causes.
- **Model code:** model-written code reached 3.06% (H1 met narrowly), almost all from the datetime-resolution change on two tasks.

Is that a DS-1000 artefact? We replicate on a second, independent benchmark with different task styles: functions with unit tests rather than single-variable snippets. We also ask one new question: when pandas 3 silently changes a result, do the benchmark's own tests notice?

## Data

- **Source:** BigCodeBench v0.1.4. Hugging Face `bigcode/bigcodebench`, revision `b74c0d0bf70d2c0bc459be537895cca163007f1a`, file `data/v0.1.4-00000-of-00001.parquet`, SHA-256 `d9a4965821c9507ebdfb551c288656b2d5fe553234f5183044333ca8a4018267`. It has 1,140 tasks, 426 of which list `pandas` in `libs`.
- **Task set:** tasks whose `libs` include `pandas` and whose other libraries are all one of the following:
  - the Python standard library, except network modules (`socket`, `ssl`, `http`, `urllib`, `ftplib`, `smtplib`, `poplib`, `imaplib`, `telnetlib`, `xmlrpc`, `webbrowser`) and process control (`subprocess`, `multiprocessing`, `signal`);
  - `numpy`, `scipy`, `matplotlib`, `sklearn`, `pytz`, `dateutil`, `regex`.
- **Excluded:** tasks needing network or third-party packages outside this set, including `requests`, `bs4`, `seaborn`, `statsmodels` and `nltk`. Excluding seaborn and statsmodels keeps any drift attributable to code that calls pandas, not to a downstream library's own pandas-3 support.
- **Fixed by script:** `code/bcb_select.py` writes the exact list, and its size is reported.

## Arms

1. **Reference:** BigCodeBench's canonical solution, which is `code_prompt` + `canonical_solution`.
2. **Models:** the same 8 models and settings as the DS-1000 model arm:
   - Qwen2.5-Coder-7B/14B/32B-Instruct, Llama-3.1-8B-Instruct, phi-4, Qwen3-14B (thinking off), Codestral-22B-v0.1, deepseek-coder-33b-instruct;
   - greedy, bf16, system prompt "You are an expert Python programmer.";
   - the user message is the task's `instruct_prompt` unchanged;
   - **max 1,280 new tokens**, BigCodeBench's own budget;
   - code = the first fenced code block, else the raw output.

## Environments

- **Interpreter:** lab CPU, Python 3.11.
- **Three virtual environments**, identical except for pandas: 2.3.3 (baseline), 3.0.6 (primary), 3.1.2 (secondary).
- **Shared pins:** numpy 2.2.6, scipy 1.15.3, python-dateutil 2.9.0.post0, pytz 2025.2, tzdata 2025.2, regex, matplotlib and scikit-learn. The last three are pinned to one version that installs with all three pandas versions, recorded in `pip freeze` per environment.
- **Pandas check:** each environment's pandas version is checked by import before any replay. This guards against the DS-1000 3.1.2 setup failure.

## Replay

- **Isolation:** each solution runs in a fresh subprocess with a scratch working directory, a 120 s timeout, a scrubbed environment (`MPLBACKEND=Agg`, `PYTHONHASHSEED=0`) and HOME set to the scratch directory.
- **Instrumentation:** the solution code is executed, then `task_func` is wrapped so that every call records its return value (pickled), any exception type, and any warnings raised during the call. The task's `unittest` code then runs against the wrapped function, test methods in name order, with `random` and `numpy` seeded to 0 before each method. Per method, pass/fail/error is recorded.
- **Repeats:** baseline 2.3.3 twice (b1, b2), then 3.0.6 and 3.1.2 once each.
- **Safety screen (model code only):** the DS-1000 screen without `open(`, because file I/O is part of many tasks: `os.system|subprocess|shutil|os.remove|os.rmdir|os.unlink|requests|urllib|socket|__import__|\beval\(|\bexec\(`. Screened solutions are ineligible and counted.

## Comparison (target versus b1, in the target environment)

**Deep comparison of every recorded call in order.**
- **pandas objects:** after the pilot's string-dtype normalisation (pandas 3 `str` → object), we compare values (`check_dtype=False`, relative tolerance 1e-6) and dtypes separately.
- **Other values:**
  - numpy arrays: `allclose`, with NaN equal to NaN;
  - floats: `isclose`, relative tolerance 1e-6;
  - containers: recursive comparison;
  - matplotlib Axes and Figures: a fingerprint of titles, axis labels, tick labels, line data, patch geometry and texts;
  - raised exceptions: compared by type;
  - anything else: `==`, falling back to `repr`.
- **Missing values:** None and NaN are treated as different, as in the pilot.
- **Flags:** a difference whose only cause is a datetime unit change (same instants) is flagged as **resolution-only**.

**Eligibility:**
- every test passes on b1;
- b1 and b2 compare equal;
- the code was not screened.

**Classes per eligible solution, by priority:**
1. **error:** a new exception, crash or timeout.
2. **silently different:** a value or dtype difference with no new warning.
3. **different-with-warning:** a difference together with a new warning.
4. **warning-only:** a new warning but no difference.
5. **same:** none of the above.

**Test detection:** for silently different solutions, we record whether any test now fails ("detected") or all still pass ("undetected").

## Hypotheses and analysis

Unless stated otherwise:
- **Intervals:** 95% bootstrap over tasks, 2,000 draws, seed 0. BigCodeBench has no perturbation groups.
- **Version:** pandas 3.0.6 is the primary target.

| Hypothesis | Type | Definition |
|---|---|---|
| **H1** | confirmatory | Reference solutions: the silently different share of eligible tasks is ≥ 3%, with the interval's lower end > 0. |
| **H2** | confirmatory | Models, pooled over the 8: the silently different share of eligible model-task pairs is ≥ 3%, with the interval's lower end > 0. Pairs are clustered by task, so the bootstrap resamples tasks. |
| **H3** | descriptive | Among silently different solutions (reference and models), the share whose benchmark tests still all pass (undetected). |
| **H4** | descriptive | The causes of every silently different solution, by reading the code, mapped to the DS-1000 taxonomy or labelled new. |

**Sensitivity:**
- H1 and H2 excluding resolution-only differences;
- 3.1.2 as a secondary target;
- the benchmark pass rate on 3.0.6 versus 2.3.3.

## Decision

- **H1 or H2 met:** the paper reports drift replicated on two benchmarks (full paper).
- **Neither met:** the paper reports DS-1000 as the main result and BigCodeBench as an honest partial replication (short paper), with H3 and H4 still reported.

Either way, nothing is dropped after seeing outcomes.

## Run order and limits

- **When:** after the Project 15 full study finishes on the GPU (`progress_full.log` shows DONE).
- **Generation:** one model at a time with the same GPU checks (no other GPU job, enough free memory). Each model's cache is deleted after generation.
- **Replays:** CPU.
- **Limits:**
  - Greedy only.
  - BigCodeBench tests vary in strictness.
  - The library filter favours pandas-centric tasks.
  - Models predate pandas 3.

## Deviations

- **22 Dec 2026, smoke test before the run (disclosure).** To test the pipeline, the reference solutions of the first 40 selected tasks (by task order) were replayed twice under pandas 2.3.3 and once under 3.0.6, then compared and scored, in `smoke_bcb/` (not used for any result). The test found two comparator false positives between identical runs, which were fixed before the run:
  1. matplotlib artists other than Axes/Figure (e.g. the `BarContainer` returned by `hist`) compared by identity; they are now compared by a fingerprint of their geometry, text and colours;
  2. objects without value equality (e.g. a fitted scikit-learn `LinearRegression`) compared by identity; they are now compared by their attributes.

  No hypothesis, threshold, eligibility rule or class definition was changed. The smoke slice showed silent differences under 3.0.6, mostly datetime-unit changes. These numbers were seen before the run and are not reported as results.
- **22 Dec 2026, task count.** The pre-registered library filter keeps 346 of the 426 pandas tasks. Tasks dropped by library: seaborn 51, requests 9, statsmodels 6, nltk 4, bs4 3, urllib 3, folium 2, lxml 2, and one each for holidays, geopy, texttable, textblob, natsort, subprocess, xlwt, pyquery and docx.
- **22 Dec 2026, environments.** The three venvs (`venvs/bcb233`, `bcb306`, `bcb312`) pin numpy 2.2.6, scipy 1.15.3, matplotlib 3.11.2, scikit-learn 1.9.1, regex 2026.12.19, pytz 2025.2, python-dateutil 2.9.0.post0 and tzdata 2025.2. They differ only in pandas (checked by `pip freeze` diff), recorded in `env_bcb*.txt`.
- **24 Dec 2026, replay memory cap and parallelism (before any replay result was seen).** The lab notebook pod restarted twice during the replay phase, at 05:27Z and about 06:00Z. Each time it was about 20 minutes in, with all 24 parallel replays at roughly task 115–138 of 346. The pod has an 18 GiB memory limit. The restart counters were reset, so out-of-memory is the suspected cause, not a confirmed one. Running the four reference solutions at those positions alone used under 100 MB each.
  - Changes: each replayed task now runs with a 2 GiB address-space limit (`RLIMIT_AS`, set in `replay_bcb.py`), and replays run 6 at a time instead of 24 (`run_bcb.sh`). The cap is identical in all three environments. A solution that exceeds it raises `MemoryError` and is classed like any other exception under the existing rules.
  - Test: numpy, pandas, matplotlib, scipy and scikit-learn import and allocate under 1.5 GiB in both bcb233 and bcb312.
  - Partial replay files were deleted and all replays were rerun from the start. No hypothesis, threshold, eligibility rule or class definition was changed. The number of tasks ending in `MemoryError` is reported.
