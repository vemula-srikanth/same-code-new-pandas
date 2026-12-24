# Project 13 pilot results: pandas 3 silent drift (DS-1000 reference solutions)

22 Dec 2026. Pre-registration: `../PREREG.md` (deviations listed there). Run on the Mac CPU; no GPU, no API spend.

## Decision: CONTINUE (rule met, also under the conservative count)

| | pandas 3.0.6 (primary) | pandas 3.1.2 (secondary) |
|---|---|---|
| Eligible tasks (baseline ok on 2.3.3, deterministic) | 266 of 291 | 266 |
| Same answer | 227 | 218 |
| Loud: error | 23 | 23 |
| Loud: new warning only | 0 | 12 |
| **Silently different (pre-registered)** | **16 (6.0%; 95% CI 2.3–10.8)** | 13 (4.9%; 1.8–8.8) |
| Conservative: excluding resolution-only changes | 11 (4.1%; 1.1–8.1) | 8 (3.0%; 0.7–5.9) |

Rule: at least 3% silently different, in at least 2 cause categories, no idiom above 80%. Met: 6.0% (4.1% conservative), six causes, largest cause 5 of 16 (31%).

Intervals: bootstrap over the 93 `perturbation_origin_id` groups, 2,000 draws, seed 0. Baseline determinism: 450 of 450 baseline test cases gave identical results in two runs.

## The 16 silently different tasks (pandas 3.0.6), read one by one

| Cause | Tasks | What happens |
|---|---|---|
| Datetime resolution inference | 91, 92, 94, 268, 278 | `pd.to_datetime` / date index now `datetime64[us]`, was `[ns]`; same instants, DS-1000 comparator fails (excluded in the conservative count) |
| `Series.replace(..., regex=True)` on a string column modifies the source column | 85, 86, 87 | Only on 3.0.6, gone on 3.1.2; a minimal reproduction (3 lines) confirms it. Violates Copy-on-Write; looks like a pandas bug |
| Default string dtype | 34, 35 | `x.dtype == 'object'` is now False for text columns, so `agg` sums strings: "green" becomes "greengreengreen" |
| `stack()` keeps missing values | 67, 194 | The new `stack` implementation no longer drops NaN rows: 4 rows become 6, 6 become 9 |
| `groupby().apply()` excludes grouping columns | 160, 161 | The `cokey` column disappears from the result |
| `agg([np.std])` maps to population SD | 166, 167 | Same code now returns ddof=0 SDs (e.g. 6.08 becomes 4.97) |

## Loud failures (pandas 3.0.6), for context

23 tasks (37 test cases) fail with an error, mostly while building the test input with removed APIs: `KeyError` from positional `Series[0]` (8 cases), `replace(method=...)` removed (6), assigning floats into int columns now raises (8), `read_csv(delim_whitespace=...)` removed (4), strings into `str` columns (5), `'T'` frequency alias removed (4), `applymap` removed (1).

## Caveats

- One benchmark; the reference solutions were written for pandas 1.5.3, and 25 tasks already fail on 2.3.3 (excluded).
- Three tasks in a cause often come from the same original problem (perturbations); the interval accounts for this, but the effective number of independent problems is about 10.
- The five resolution-only cases are arguably dtype changes rather than different answers; hence the conservative count.

## Next (as pre-registered)

Model arm: open coder models plus a small Claude Haiku subsample write the pandas solutions, and the same replay is applied to passing solutions. Needs lab GPU time and API approval. The `replace` issue is already known and fixed upstream: pandas PR #64752 ("BUG: Fix _replace_regex mutating StringArray in-place for non-inplace replace"), merged 1 Apr 2026, milestone 3.1; no backport to 3.0.x was found. Trigger, confirmed locally: column with the pandas-3 default string dtype + `replace(..., regex=True)` + a non-string replacement value. No new report needed; cite the PR in the paper.
