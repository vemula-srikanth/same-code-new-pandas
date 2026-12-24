# Same Code, New pandas

Code, data and results for a pre-registered study of **silent behaviour changes in pandas 3**: code that still runs, raises no warning, and returns a different result.

We replay benchmark reference solutions and passing solutions from eight open code models in environments that differ only in pandas: 2.3.3 (baseline), 3.0.6 (primary) and 3.1.2 (secondary). We then compare every result.

| Arm | Benchmark | Pre-registration | Results |
|---|---|---|---|
| Reference solutions (pilot) | DS-1000, 291 pandas problems | `PREREG.md` | `results/RESULTS.md` |
| Model-written code | DS-1000 | `PREREG_MODEL_ARM.md` | `results/RESULTS_MODEL_ARM.md` |
| Reference and model code, with unit tests | BigCodeBench v0.1.4, 346 tasks | `PREREG_BCB.md` | `results/RESULTS_BCB.md` (H1–H4) |

Each pre-registration was committed before the runs it governs. Deviations are recorded, with dates, in the same files.

## Headline numbers (pandas 3.0.6)

| | Silently different | 95% CI |
|---|---|---|
| DS-1000 reference | 16 / 266 (6.0%) | 2.3–10.8 |
| DS-1000 models, pooled | 24 / 784 (3.06%) | 0.23–8.32 |
| BigCodeBench reference | 21 / 295 (7.12%) | 4.41–10.17 |
| BigCodeBench models, pooled | 50 / 880 (5.68%) | 2.79–8.99 |

BigCodeBench's own tests miss most of these: 86% of the reference cases and 96% of the model cases. The cause of every case is in `results/RESULTS_BCB.md` (H4) and `code/h4_classify.py`.

## Layout

- `code/`: the harness.
  - **DS-1000:** `replay.py`, `compare.py`, `score.py`, `generate.py`, `replay_models.py`, `score_models.py`.
  - **BigCodeBench:** `bcb_select.py`, `generate_bcb.py`, `replay_bcb.py`, `compare_bcb.py`, `score_bcb.py`.
  - **Cause analysis:** `h4_*.py`.
  - **Lab run scripts:** `*.sh`. Paths are written as `~/work`; set `OTHER_JOBS_PATTERN` to the processes the GPU pre-flight check should wait for.
- `results/`: DS-1000 replays (`base1`, `base2`, `p306`, `p312`), comparisons, scores, and the `pip freeze` of each environment.
- `data/bcb_lab/`: BigCodeBench arm.
  - `data_bcb/tasks.jsonl`: the selected tasks.
  - `gen_bcb/`: every model generation.
  - `replay_bcb/`: per-call replay records and comparisons; pickled return values are not included.
  - `score_bcb_p306.txt`, `score_bcb_p312.txt`: scores.
  - `h4_*`: cause-analysis outputs.

## Reproducing (CPU)

Create three virtual environments with Python 3.11 that differ only in pandas (2.3.3, 3.0.6, 3.1.2). The exact pins are in `results/env_*.txt` and `data/bcb_lab/env_bcb*.txt`. Then run:

```bash
# BigCodeBench arm: replay each environment, compare against the first baseline, score
bash code/run_bcb.sh            # see the header of the script for the stages
python code/score_bcb.py data/bcb_lab/replay_bcb p306 labels.csv
python code/h4_classify.py data/bcb_lab
```

Replays use `PYTHONHASHSEED=0` and `MPLBACKEND=Agg`.

## Licences

- **Code:** MIT (`LICENSE`).
- **Data and results created for this study:** CC BY 4.0.
- **Third-party material:**
  - DS-1000 problems: CC BY-SA 4.0.
  - BigCodeBench tasks in `data/bcb_lab/data_bcb/`: Apache 2.0.
  - Model outputs: subject to the terms of the model that produced them.
- **Path rewriting:** machine-specific paths in logs and records were rewritten to `/home/user/work`. No values were changed.
