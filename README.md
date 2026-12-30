# Same Code, New pandas

**How Often pandas 3 Silently Changes the Results of Benchmark and Model-Written Code**

[![Paper](https://img.shields.io/badge/Paper-IJRTI%202026-blue)](https://ijrti.org/viewpaperforall.php?paper=IJRTI2612B52)
[![PDF](https://img.shields.io/badge/PDF-download-red)](https://ijrti.org/papers/IJRTI2612B52.pdf)
[![Pre-registered](https://img.shields.io/badge/study-pre--registered-brightgreen)](PREREG.md)
[![Code: MIT](https://img.shields.io/badge/code-MIT-yellow)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-lightgrey)](https://creativecommons.org/licenses/by/4.0/)

This repository holds the code, pre-registrations, data and results for the paper below. It is a pre-registered study of **silent behaviour changes in pandas 3**: code that still runs and raises no warning, but returns a different result.

## Paper

| | |
|---|---|
| **Title** | Same Code, New pandas: How Often pandas 3 Silently Changes the Results of Benchmark and Model-Written Code |
| **Author** | V Srikanth |
| **Journal** | International Journal for Research Trends and Innovation (IJRTI), ISSN 2456-3315 |
| **Issue** | Volume 11, Issue 12, December 2026, pages k879–k884 |
| **Paper ID** | IJRTI2612B52 |
| **Access** | Open access, CC BY 4.0 |
| **Links** | [Paper page](https://ijrti.org/viewpaperforall.php?paper=IJRTI2612B52) · [PDF](https://ijrti.org/papers/IJRTI2612B52.pdf) |

### Abstract

pandas 3.0 changed several defaults:
- Datetimes are inferred at microsecond resolution.
- Text columns get a new string dtype.
- Copy-on-Write is always on.
- Some long-deprecated behaviours were changed rather than removed.

Most breaking changes fail loudly. We measure the ones that do not.

**Method.** We replay three kinds of solution in environments that differ only in the pandas version (2.3.3 versus 3.0.6 and 3.1.2):
- the reference solutions of DS-1000;
- the reference solutions of BigCodeBench;
- the passing solutions of eight open code models on both benchmarks.

**Main results** (pandas 3.0.6):
- Silently different reference solutions: 6.0% on DS-1000 (16 of 266) and 7.1% on BigCodeBench (21 of 295).
- Silently different model code: 3.1% of DS-1000 model–task pairs (24 of 784) and 5.7% of BigCodeBench pairs (50 of 880).
- BigCodeBench's own unit tests miss 86% of the silent changes in reference solutions and 96% of those in model code.
- The largest single source is representation: datetimes that keep the same instants at a new unit.

**Causes of the changes in values or plots:**
- `groupby().apply()` dropping the grouping column;
- the new string dtype;
- a changed tie order in `value_counts`;
- two plotting changes.

**Recommendation.** Version pinning, dtype-aware comparators and tests that check values would catch most of these changes.

## Headline numbers (pandas 3.0.6)

| Code | Silently different | 95% CI |
|---|---|---|
| DS-1000 reference | 16 / 266 (6.0%) | 2.3–10.8 |
| DS-1000 models, pooled | 24 / 784 (3.06%) | 0.23–8.32 |
| BigCodeBench reference | 21 / 295 (7.12%) | 4.41–10.17 |
| BigCodeBench models, pooled | 50 / 880 (5.68%) | 2.79–8.99 |

The cause of every case is in `results/RESULTS_BCB.md` (H4) and `code/h4_classify.py`.

## Study design

| Arm | Benchmark | Pre-registration | Results |
|---|---|---|---|
| Reference solutions (pilot) | DS-1000, 291 pandas problems | [`PREREG.md`](PREREG.md) | [`results/RESULTS.md`](results/RESULTS.md) |
| Model-written code | DS-1000 | [`PREREG_MODEL_ARM.md`](PREREG_MODEL_ARM.md) | [`results/RESULTS_MODEL_ARM.md`](results/RESULTS_MODEL_ARM.md) |
| Reference and model code, with unit tests | BigCodeBench v0.1.4, 346 tasks | [`PREREG_BCB.md`](PREREG_BCB.md) | [`results/RESULTS_BCB.md`](results/RESULTS_BCB.md) (H1–H4) |

Each pre-registration was committed before the runs it governs. Deviations are recorded, with dates, in the same files.

## Repository layout

```
code/                 harness
  DS-1000             replay.py, compare.py, score.py, generate.py, replay_models.py, score_models.py
  BigCodeBench        bcb_select.py, generate_bcb.py, replay_bcb.py, compare_bcb.py, score_bcb.py
  cause analysis      h4_*.py
  GPU run scripts     *.sh (paths written as ~/work)
results/              DS-1000 replays (base1, base2, p306, p312), comparisons, scores, pip freeze of each environment
data/bcb_lab/         BigCodeBench arm
  data_bcb/           the selected tasks
  gen_bcb/            every model generation
  replay_bcb/         per-call replay records and comparisons (pickled return values not included)
  score_bcb_*.txt     scores
  h4_*                cause-analysis outputs
```

For the GPU run scripts, set `OTHER_JOBS_PATTERN` to the processes the GPU pre-flight check should wait for.

## Reproducing

**Replay needs no GPU.** Create three Python 3.11 virtual environments that differ only in pandas (2.3.3, 3.0.6, 3.1.2). The exact pins are in `results/env_*.txt` and `data/bcb_lab/env_bcb*.txt`. Then run:

```bash
bash code/run_bcb.sh            # BigCodeBench arm: see the script header for the stages
python code/score_bcb.py data/bcb_lab/replay_bcb p306 labels.csv
python code/h4_classify.py data/bcb_lab
```

Replays use `PYTHONHASHSEED=0` and `MPLBACKEND=Agg`. Model generation used one GPU.

## Citation

If you use this code or data, please cite the paper:

```bibtex
@article{srikanth2026samecode,
  author  = {Srikanth, V},
  title   = {Same Code, New pandas: How Often pandas 3 Silently Changes the Results of Benchmark and Model-Written Code},
  journal = {International Journal for Research Trends and Innovation},
  volume  = {11},
  number  = {12},
  pages   = {k879--k884},
  year    = {2026},
  issn    = {2456-3315},
  url     = {https://ijrti.org/viewpaperforall.php?paper=IJRTI2612B52}
}
```

## Licences

- **Code:** MIT ([`LICENSE`](LICENSE)).
- **Data and results created for this study:** CC BY 4.0.
- **Third-party material:**
  - DS-1000 problems: CC BY-SA 4.0.
  - BigCodeBench tasks in `data/bcb_lab/data_bcb/`: Apache 2.0.
  - Model outputs: subject to the terms of the model that produced them.
- **Path rewriting:** machine-specific paths in logs and records were rewritten to `/home/user/work`. No values were changed.
